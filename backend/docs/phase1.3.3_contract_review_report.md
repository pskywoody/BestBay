# Phase 1.3.3 Goal Engine — Contract Review Report

> **Gate 类型**：Contract Review Gate（契约审查闸门）
> **审查对象**：`src/goal_engine/contracts.py` + `docs/phase1.3.3_goal_engine_contract.md`
> **审查范围**：仅契约层（schema / interface / scoring model 定义），**不触碰任何实现**
> **冻结保持**：未接 Runtime / Orchestrator / UI；未做 GoalState 持久化；未修改 KG schema
> **日期**：2026-08-11

---

## 0. 总判定

```
┌──────────────────────────────────────────────────────────────┐
│  VERDICT:  NEED REVISION（需修订，非硬阻塞）                    │
│  ───────────────────────────────────────────────────────────  │
│  • 核心 schema 可用，方向正确（前额叶而非 scheduler）            │
│  • 但 2 个架构问题（Q2 / Q3）会在 1.3.4 Orchestrator 消费时     │
│    造成「无法解释」风险，必须在进入生产实现前修订               │
│  • Q1 为信息缺口补充（minor）                                  │
│  • 是否允许进入 GoalSelector 生产实现：❌ 暂不允许              │
│    → 先应用契约修订（仍属 contract design，合规），再 re-gate  │
└──────────────────────────────────────────────────────────────┘
```

**依据**：本会话上一轮已确认「Foundation 的价值在于先冻结认知边界，最该做的是一次 contract review 而非快速进入功能堆叠」。故本次以审查为唯一交付，不写引擎。

---

## 1. 问题一：GoalDecision 表达能力审查

**目标**：确认 schema 是否足以表达 —— ① 为什么选这个 goal；② 为什么现在选；③ 依据是什么；④ 预期影响是什么。

### 1.1 现状映射

| 用户想表达的意图 | 当前承载字段 | 评估 |
|---|---|---|
| 为什么是这个 goal | `reason[]`（top-2 信号标签）+ `score_breakdown`（5 维信号） | ⚠️ 部分 |
| 为什么现在选 | `horizon` / `goal_type`（由 mastery 推导的*类别*） | ❌ 弱 |
| 依据是什么 | `score_breakdown` + 隐含的 `DEFAULT_WEIGHTS` | ⚠️ 部分 |
| 预期影响是什么 | `expected_impact`（= `weighted_sum × 0.15`） | ⚠️ 代理值，未校准 |

### 1.2 发现的信息缺口（GAP）

- **GAP-1.1 `reason` 只有标签无量级**：`reason` 当前是 `["root_cause","prereq"]` 这类纯字符串，Orchestrator / UI 渲染「为什么」时拿不到贡献度。需让 reason 可携带 `weight × value`，或直接依赖 `score_breakdown`（见下）。
- **GAP-1.2 `score_breakdown` 为 `Optional`**：契约上允许 `None`，意味着「为什么」可能缺失。应改为**必填**，使每个 `GoalDecision` 自解释。
- **GAP-1.3 「依据」不自描述**：排序所用的权重 `DEFAULT_WEIGHTS` 未写入决策，Orchestrator 无法复现「为何这样排」。建议携带 `weights_used` 或 `config_id`。
- **GAP-1.4 「为什么现在」只有类别没有理由**：`horizon`/`goal_type` 只说明*时机类别*（short/mid/long），没说明*此刻 vs 稍后*的取舍理由。`prereq_readiness`（在 score_breakdown 内）隐含「现在可攻克」，但未被提升为一等字段。建议补 `now_rationale: str`（一句话）或显式 `urgency: float`。
- **GAP-1.5 `expected_impact` 是未校准代理**：`weighted_sum × 0.15` 并非真实掌握度增量估计。契约阶段可接受，但应**命名/标注为代理值**，并预留校准钩子（后续接 transfer_engine 实际迁移收益时替换）。

### 1.3 结论
> 表达力**基本够用但有缺口**，不影响当前 contract 落库，但需在修订中补齐（GAP-1.1~1.5）。建议作为 NEED REVISION 的 minor 项一并处理。

---

## 2. 问题二：Confidence 语义拆分审查 ⚠️（关键）

**目标**：确认单一 `confidence` 是否混用了不同概念。

### 2.1 现状

```python
# ScoreBreakdown / GoalDecision 中的 confidence
confidence = clamp(coverage * min(1.0, weighted_sum))
# coverage = 5 个信号中 > 阈值 的比例
# strength = weighted_sum
```

这是一个**单一混合数**，把三种语义压成了一个标量。

### 2.2 混合了哪几类 confidence

| 概念 | 含义 | 当前是否被混进 `confidence` | 失败模式 |
|---|---|---|---|
| **knowledge confidence**（知识可信度） | 所用 KG 边是否可信（专家边 vs AI 生成边） | 已通过 epistemic discount *提前打折*信号值，但**未作为独立量暴露** | Orchestrator 无法知道「这次决策多依赖 AI 补全边」 |
| **diagnosis confidence**（诊断可信度） | 根因/误区判定是否靠谱（misconception.confidence、blame 一致性） | 仅作为 `misconception_alignment` 信号的一个输入，**未独立暴露** | 误诊时仍可能给出高 confidence |
| **action confidence**（行动可信度） | 这个 goal 是否值得现在执行 | = 当前 `confidence` 本身 | —— |

### 2.3 风险（用户已点出）

> 若三者混在一起，后续 Orchestrator 会**无法解释**：
> - 「诊断不确定」应 → 先采集更多数据，而非直接干预；
> - 「知识边不可信」应 → 标记待人工校验；
> - 「行动置信低但诊断稳」应 → 仍可执行但加监控。
>
> 单一 `confidence` 让这三种不同行为驱动混为一谈。

### 2.4 修订建议（契约层，可落地）

新增 `ConfidenceBreakdown` 并挂到 `GoalDecision`：

```python
@dataclass
class ConfidenceBreakdown:
    diagnosis: float   # 诊断可信度：root_cause/weakness_ranking 与 misconception 判定的可靠度
    knowledge: float   # 知识可信度：所用 KG 边中专家边占比 / (1 - epistemic discount 暴露度)
    action: float      # 行动可信度：原 confidence = clamp(coverage * strength)

@dataclass
class GoalDecision:
    ...
    confidence: float                 # 保留为便捷标量 = action（向后兼容）
    confidence_detail: ConfidenceBreakdown   # 新增：三概念拆分，供 Orchestrator 解释
```

- `diagnosis`：可由 `min(misconception.confidence)` / blame 集中度（top1 blame / sum blame）推导。
- `knowledge`：可由「本次决策命中 AI 生成边的数量与折扣幅度」推导（已可从 `get_generated_edges()` 获得，无需改 KG）。
- `action`：即现有 `confidence`。
- 同步将 `ScoreBreakdown.confidence` 重命名为 `ScoreBreakdown.action_confidence`，消除与 `GoalDecision.confidence` 的重复/歧义。

---

## 3. 问题三：Repair Path 定义审查 ⚠️（关键）

**目标**：确认 `repair_path` 到底表示 A（KG prerequisite path）还是 B（教学修复路径）。

### 3.1 现状（代码事实）

```python
def _repair_path(kg, tp):
    return _collect_prereq_chain(kg, tp) + [tp]

def _collect_prereq_chain(kg, tp):
    # 仅用 kg.get_prerequisites 递归收集前置，深度优先
```

→ **`repair_path` = 纯 KG 前置依赖链（Option A），不含任何教学法/干预内容（Option B 完全缺失）**。

### 3.2 问题

- **命名误导**：`repair` 暗示「修复路径/教学干预序列」，实际只是知识依赖拓扑。Orchestrator 若误把它当「上课顺序」会出错。
- **两类信息若将来混写会灾难**：知识依赖（不可违背的先决条件）与教学干预（可灵活编排的练习序列）是**正交**关切。混在同一个 list 里无法区分「必须先掌握」vs「建议先练」。

### 3.3 修订建议（契约层拆分，不实现填充）

```python
@dataclass
class GoalDecision:
    ...
    knowledge_path: List[str]          # 重命名自 repair_path：KG 前置链（认知依赖，不可违背）
    intervention_plan: Optional[...]   # 新增：教学干预序列（教学法层，当前契约仅定义、不填充）
```

- `knowledge_path`：当前 `_collect_prereq_chain` 逻辑直接复用，仅改名。
- `intervention_plan`：本阶段**只定义字段、置 `None`**；其真正填充属于后续 pedagogical 模块（不在 1.3.3 / 1.3.4 范围）。契约须显式声明「intervention_plan 由独立模块填充，Goal Engine 不负责」。
- 顺序说明：`knowledge_path` 的 DFS 顺序是*参考级*拓扑序；最终面向学生的练习顺序由 `intervention_plan` 决定，二者职责分离。

---

## 4. 综合 Schema 修改建议（落地清单）

| # | 字段 / 类型 | 动作 | 目的 | 关联问题 |
|---|---|---|---|---|
| S1 | `GoalDecision.repair_path` → `knowledge_path` | 重命名 | 消除「修复/教学」误导 | Q3 |
| S2 | `GoalDecision.intervention_plan: Optional` | 新增（仅定义，置 None） | 拆分教学法层 | Q3 |
| S3 | `ConfidenceBreakdown{diagnosis,knowledge,action}` | 新增类型 | 三概念拆分 | Q2 |
| S4 | `GoalDecision.confidence_detail: ConfidenceBreakdown` | 新增字段 | 供 Orchestrator 解释 | Q2 |
| S5 | `GoalDecision.confidence` | 保留，语义重定义为 `= action` | 向后兼容 | Q2 |
| S6 | `ScoreBreakdown.confidence` → `action_confidence` | 重命名 | 消除歧义 | Q2 |
| S7 | `GoalDecision.score_breakdown` | `Optional` → **必填** | 每个决策自解释 | Q1 |
| S8 | `GoalDecision.weights_used: Dict[str,float]` 或 `config_id` | 新增 | 「依据」自描述 | Q1 |
| S9 | `GoalDecision.now_rationale: str` / `urgency: float` | 新增（可选） | 显式表达「为什么现在」 | Q1 |
| S10 | `expected_impact` 标注为代理值 + 校准钩子占位 | 文档标注 | 避免误当真实估计 | Q1 |

> 以上 10 项均为 **contract design 范围的字段/类型调整**，不涉及引擎实现、不触碰 KG schema、不接 Runtime/Orchestrator/UI，完全符合本 Gate 的冻结约束。

---

## 5. 是否允许进入 GoalSelector 生产实现

```
DECISION:  ❌ 暂不允许
```

**理由**：
1. Q2 / Q3 是结构性语义缺口，若先写生产 `select()` 再把 `confidence` / `repair_path` 拆开，会造成「先写后返工」与契约漂移。
2. 用户已明确：「最该做的是一次 contract review，而不是快速进入功能堆叠」。
3. 修订（S1~S10）本身是契约层改动，成本低、风险小，应在进入实现前完成。

**允许的前置动作（合规）**：
- ✅ 应用 S1~S10 契约修订（仍属 contract design，冻结边界内）；
- ✅ 应用后**重新跑本 Contract Review Gate** 直至 PASS；
- ❌ 写真实 scoring engine / 接 Orchestrator / 接 UI / 增加 agent loop / 改 KG schema（一律禁止）。

---

## 6. 本 Gate 禁止事项（延续冻结，强制执行）

- ❌ 写真实 scoring engine（保留 `reference_select` 作演示即可）
- ❌ 接 Orchestrator（1.3.4 范围）
- ❌ 接 UI
- ❌ 增加 agent loop
- ❌ 修改 KG schema（confidence 拆分复用既有 `get_generated_edges()` / `misconception.confidence`，无需改 KG）
- ❌ 实现 `intervention_plan` 的填充逻辑（仅定义字段）

---

## 7. 建议的下一步（待用户授权）

1. 用户确认本 Report 的 NEED REVISION 判定与 S1~S10 修订清单；
2. 我执行契约修订（`contracts.py` 字段/类型调整，**不写实现**），同步更新 `phase1.3.3_goal_engine_contract.md`；
3. re-gate：重跑 Contract Review（或加一个轻量 pytest 断言新字段存在）直至 PASS；
4. PASS 后，再讨论是否进入 GoalSelector 生产实现（届时仍保持对 kg 只读、只写 GoalState 的边界）。
