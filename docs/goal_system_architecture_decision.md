# Goal System Architecture Decision（Goal 决策子系统架构收敛设计）

> **角色**：Goal System Architect（只读设计，不实现）
> **日期**：2026-08-11
> **阶段**：Goal System Architecture Consolidation（Architecture Freeze 基础之上）
> **目标**：完成 Goal Decision 子系统的架构收敛设计（ownership / 内部结构 / 契约边界 / 迁移 / M1–M4 / 阶段边界 / 测试 / ADR）
> **严守边界**：❌ 不实现 ❌ 不创建模块 ❌ 不修改 `contracts.py` ❌ 不修改 Runtime ❌ 不修改 KG schema ❌ 不 commit
> **依据文档**：`goal_selector_kg_consumer_design.md` · `goal_selector_design_review.md` · `goal_selector_implementation_plan.md` · `goal_selector_phase0_arch_review.md` · `goal_selector_contract_consolidation_plan.md` · 冻结 `contracts.py`（Goal Contract `745806b`）

---

## 0. 设计原则（冻结）

1. **唯一 Goal Decision owner = `goal_engine`**：目标决策（该学什么 TP）单一归属，禁止其他子系统越权决定。
2. **冻结层最小**：`contracts.py` 只承载「结构 + 策略 + 已声明的参考评分模型」，不承载可替换的装配逻辑。
3. **单一真相源**：`reference_select` 与 `CognitiveGoalSelector` 经 `common.py` 共享同一套参考实现，消除双份真相（解决 Phase 0 arch review §1.4）。
4. **rollback 永远可回退**：`reference_select` 退化为 flag 后的 fallback，禁直接删除。
5. **契约扩展受控**：任何对 `contracts.py` 的改动均属「冻结契约扩展」，须冻结 owner 批准，且不得改变已冻结的输出 schema 与策略语义。
6. **`KG ⊃ GoalSelector` 不等式**：GoalSelector KG 面严格 TP-only；Misconception 经 `StudentState` 流入。

---

## 1. Goal Decision Ownership

### 1.1 唯一 Goal Decision owner

**冻结：`goal_engine` 是唯一的 Goal Decision owner。**

| 子系统 | 是否可决定学习目标 | 角色 |
|---|---|---|
| `goal_engine` | ✅ **唯一决策方** | candidate generation + scoring + target TP selection + `GoalDecision` 输出 |
| `Runtime` / `Orchestrator` | ❌ | 生产 `StudentState`、编排诊断、调用 `GoalSelector`，但**不自行决定目标** |
| `learning_policy` | ❌ | 在给定目标上决定**怎么教**（strategy/mode/duration），不决定**学哪个 TP** |
| `diagnosis_engine` | ❌ | 根因诊断，不直接选择目标 |
| `transfer_engine` | ❌ | 提供实时迁移信号（`state.transfer`），不直接输出目标 |

### 1.2 `goal_engine` 职责（冻结）

**负责**：
- **candidate generation** —— 候选 TP 枚举（`candidate_pool`）
- **candidate scoring** —— 5 维 `ScoreBreakdown` 加权聚合
- **target TP selection** —— 选出单一 `target_skill`（tp_id）
- **GoalDecision output** —— 装配 11 字段 `GoalDecision`（含 `knowledge_path` / `reason` / `confidence_detail` / `weights_used` / `intervention_plan=None`）

**禁止**（越界即违反 `KG ⊃ GoalSelector` 与冻结契约）：
- `Runtime` 自行决定学习目标
- `learning_policy` 决定目标（它只决定教学策略）
- `diagnosis_engine` 直接选择目标
- `transfer_engine` 直接输出目标（仅提供信号）
- misconception detection / KG mutation / exercise generation / UI presentation

---

## 2. Goal Engine Internal Architecture

### 2.1 冻结的未来内部结构

```
goal_engine/

    contracts.py        ← 冻结契约层（不归属"实现"，见 §4）
        StudentState / GoalDecision / ConfidenceBreakdown /
        ScoreBreakdown / KGReadable Protocol / score_candidate /
        candidate_pool / DEFAULT_WEIGHTS / reference_select(参考实现)

    common.py           ← 共享计算层（NEW，非冻结；Phase 1 提升）
        build_ai_conf_map / decide_goal_type_and_horizon /
        build_knowledge_path(+collect_prereq_chain) /
        top_reasons / compute_confidence_breakdown

    selector.py         ← orchestration owner（流程控制）
        CognitiveGoalSelector.select(state, kg) → Optional[GoalDecision]

    strategy.py         ← ranking strategy（策略选择）
        rank_candidates / build_goal_decision(委托 common)

    scoring.py          ← scoring adapter（信号计算适配）
        对 contracts.score_candidate / candidate_pool 的只读适配
```

### 2.2 模块职责边界（冻结）

| 模块 | 职责 | 不负责 |
|---|---|---|
| `common.py` | **共享算法**：纯函数、单真相源；被 `reference_select` 与 `CognitiveGoalSelector` 共用 | 流程编排、KG 读取决策 |
| `selector.py` | **流程控制**：`select()` 编排（构造 ai_map → rank → 取 top-1 → build）→ 顶层入口 | 评分数学、装配子计算 |
| `strategy.py` | **策略选择**：`rank_candidates` 排序 + `build_goal_decision` 装配（子计算委托 `common`） | 重复实现共享算法 |
| `scoring.py` | **信号计算适配**：封装 `contracts.score_candidate` / `candidate_pool` 只读复用 + 接入 `transfer_engine` | 重写评分数学 |

### 2.3 禁止：重复实现（冻结）

以下逻辑**只允许存在一份**，归属 `common.py`（或 `contracts.py` 的公共 API），禁止在 `selector/strategy/scoring` 中重复：

- ❌ **prerequisite traversal** —— `_collect_prereq_chain` / `build_knowledge_path` 唯一实现于 `common.py`
- ❌ **knowledge path** —— 同上，单源
- ❌ **confidence calculation** —— `compute_confidence_breakdown` 唯一实现于 `common.py`（折扣策略冻结、公式可替换）
- ❌ **reason generation** —— `top_reasons`（`ScoreBreakdown` + weights → top-2 标签）唯一实现于 `common.py`

> 依据：Phase 0 arch review §1.4 已确认 `strategy.py` 与 `contracts.reference_select` 重复实现了上述 5 项；Phase 1 收敛即把副本上提为 `common.py` 单源，而非双份。

---

## 3. Contract Boundary（契约边界）

### 3.1 冻结的接口形状

```
Input  :  StudentState  (Runtime.summarize() → from_profile 构造, canonical 学生态)
       +  KGReadable    (TP-only 只读接口, 由 KnowledgeGraph 实现)

Output :  GoalDecision  (11 字段冻结 schema)
```

### 3.2 禁止新增消费（冻结）

**GoalSelector 的 KG 消费面严格 = {TP} 节点 + 5 个 TP 参数只读方法。禁止新增：**

- ❌ **Bug node consumption** —— Misconception 经 `StudentState.misconceptions.tp_ids` 流入，不读 KG `Bug` 节点（v3.1 已移出 KG）
- ❌ **Word node consumption** —— 属 serving layer（Vocabulary Trainer），不在 selection surface
- ❌ **Cluster node consumption** —— 属 serving layer，不在 selection surface
- ❌ 任何 `word_id` / `bug_id` / `cluster_id` 为参的读取；任何 `causes` / `related_bugs` / `family` / `confusionWith` / `triggers` / `collocatesWith` 边读取

### 3.3 保持 `KG ⊃ GoalSelector`

统一图谱单一存储，按 consumer 裁剪读取。GoalSelector 只读 TP 层，不等于图谱只存 TP。`get_generated_edges()` 作为 epistemic discount 唯一溯源（AI 边 conf 折减）保留于 surface。

---

## 4. contracts.py Ownership

### 4.1 `contracts.py` 继续拥有（冻结）

- `StudentState`（容器；`from_profile()` 从 `Runtime.summarize()` dict 构造）
- `GoalDecision`（11 字段输出 schema）
- `ConfidenceBreakdown`（knowledge / diagnosis / action 三概念）
- `ScoreBreakdown`（5 维 + weighted_sum / coverage / action_confidence）
- `KGReadable` contract（Protocol 接口）

### 4.2 允许（需冻结 owner approval 的受控扩展）

- **小范围 contract evolution**：在保持输出 schema 与策略语义不变前提下的内部重构（如 `reference_select` 改为委托 `common.py`、M1 移除 `get_unlocks`），须经冻结 owner 批准。
- 折扣策略（AI 边按其 meta confidence 折扣、专家边=1.0）以显式可机检形式声明。

### 4.3 禁止（冻结）

- ❌ **移入业务逻辑** —— `score_candidate` / `candidate_pool` 是契约声明的参考评分模型，**禁止移出** `contracts.py`
- ❌ **成为 utility module** —— `contracts.py` 不是工具箱；共享纯函数归属 `common.py`
- ❌ **放入 selector implementation** —— `CognitiveGoalSelector` 属生产实现，归属 `selector.py`，**不得纳入 `contracts.py`**
- ❌ 改动 `GoalDecision` / `ConfidenceBreakdown` / `ScoreBreakdown` 字段 schema
- ❌ 改变冻结常量语义（`REMEDIATION_MAX_MASTERY` 等编码的 mastery→goal_type 映射为冻结策略）
- ❌ 引入 Runtime / SRS / frontend 耦合、可变全局配置/状态

---

## 5. reference_select Migration Architecture（迁移架构）

### 5.1 三阶段迁移（禁止直接删除）

```
Phase 1 (Contract Alignment, 不接 Runtime):
    reference_select  ──重构为──▶  compatibility adapter (委托 common.py)
    (签名严格不变, 行为零变化)           + CognitiveGoalSelector (同享 common)
    → 两者经 common 单源, C2 parity 天然成立

Phase 2 (Runtime Integration, feature flag):
    GOAL_SELECTOR_IMPL = "reference"(默认) | "cognitive"
    reference → activity impl ; cognitive → CognitiveGoalSelector 为活动, reference 为 fallback
    flag=OFF → 立即回退到 reference_select

Phase 3 (Retirement):
    soak 期间 flag=cognitive 且零 parity 违规 → reference_select 加 @deprecated
    一个 release 周期后 → 删除
```

### 5.2 三态定义

| 阶段 | `reference_select` 形态 |
|---|---|
| Phase 1 起 | **compatibility adapter**（签名不变，旧调用方/测试零改动） |
| Phase 2 起 | flag=`reference` 时为活动实现；flag=`cognitive` 时为**fallback** |
| Phase 3 起 | **deprecated API**（`@deprecated`，保留紧急回退，直至删除） |

### 5.3 禁止

- ❌ **直接删除 `reference_select`**（须经 Phase 3 deprecation，保留回退能力）
- ❌ 修改 `GoalDecision` / `KGReadable` / `ConfidenceBreakdown` 定义
- ❌ 改 `StudentState.from_profile()` 契约

---

## 6. M1–M4 Resolution（最终冻结结论）

### M1 — `get_unlocks` 是否消费

- **事实**：`get_unlocks` 声明于 `KGReadable` Protocol（`contracts.py:62`），实现为读取 stored field `node.get("unlocks")`（`graph.py:92`），覆盖 20/40 节点；**全仓零调用点**（仅 Protocol 声明 + `graph.py` 实现，无消费方）。
- **决定**：**从 GoalSelector 的 `KGReadable` surface 移除 `get_unlocks`**（不消费）。Phase 0 原型已正确地不调用它，边界已干净；正式移除属 Phase 1 受控契约扩展（须经冻结 owner 批准）；`graph.py` 实现方法保留不动。
- **理由**：最小、可审计、可冻结的表面；消除"反向投影"叙事与 stored-field 代码/数据的语义矛盾；无功能损失。
- **风险**：低。unlock 语义归属 Diagnostic Coach / Knowledge Reasoning 服务层，非 GoalSelector 职责。

### M2 — weights 归属

- **事实**：`DEFAULT_WEIGHTS = {root_cause:0.35, prereq:0.20, exam:0.20, transfer:0.15, misconception:0.10}`（`contracts.py:32-38`），已注「参考默认权重（可调）」。
- **决定**：**`DEFAULT_WEIGHTS` 为非冻结、可调的参考默认；契约仅冻结「5 维结构 + `weights_used` 自描述机制」**。生产可传自定义 `weights`，但每次 `GoalDecision` 必须填充 `weights_used`（已强制）。
- **理由**：权重是调参超参，非结构契约；冻结会阻碍生产校准。
- **风险**：跨环境权重不一致 → 缓解：默认 `DEFAULT_WEIGHTS` + 必填 `weights_used` 可审计。

### M3 — confidence 语义

- **事实**：`ConfidenceBreakdown{knowledge_confidence, diagnosis_confidence, action_confidence}`（`contracts.py:148-161`）；折扣策略（AI 边按其 meta confidence 折扣、专家边=1.0）已落地于 `_build_ai_conf_map` / `_transfer_potential`；具体公式（`min` over requires、根因代理 0.6/0.5）属参考实现，在 `reference_select` 与 `strategy.py` 各一份。折扣因子 `0.6` 是 `knowledge_graph_meta.json` 的**数据事实**。
- **决定**：**折扣策略 = 冻结契约（声明于 `contracts.py`）；具体计算 = 可替换参考实现，归属 `common.py` 的 `compute_confidence_breakdown`，由 GoalSelector 策略层拥有、可被校准模型替换**。两实现均调用同一 `common` helper → 单源。
- **理由**：策略（诚实消费 KG）须冻结；公式须可替换以支撑生产校准。
- **风险**：生产替换公式若未同步两路径会分歧 → 缓解：共享 helper + C2 parity。

### M4 — transfer fallback

- **事实**：`_transfer_potential`（`contracts.py:265-282`）优先 `state.transfer`（实时 `transfer_engine` 信号），缺失时回退 `kg.get_transfer_targets`（20/40 覆盖）；已实现并须保持。
- **决定**：**保留为 frozen behavioral invariant（不变量）**：`state.transfer` 优先，KG `transfer_targets` 兜底。
- **理由**：20/40 KG 覆盖不足以单独支撑；实时 `transfer_engine` 是主信号。
- **风险**：两者皆缺时 transfer 信号偏弱 → 可接受，已用加权回退（无数据 signal=0）。

---

## 7. Phase Boundary（阶段边界）

### Phase 1 — Goal Engine Consolidation

- **允许**：
  - `common.py` 提取共享纯函数（build_ai_conf_map / decide_goal_type_and_horizon / build_knowledge_path / top_reasons / compute_confidence_breakdown）
  - 删除 `strategy.py` / `scoring.py` 中的重复副本（单源化）
  - `reference_select` 重构为委托 `common.py` 的 compatibility adapter
  - M1–M4 文档 ratification + 受控契约扩展（移除 `get_unlocks`、折扣策略声明）
- **禁止**：
  - ❌ Runtime integration（不接 Orchestrator）
  - ❌ API changes（签名/输出 schema 不变）
  - ❌ KG schema changes

### Phase 2 — Runtime Integration

- **前置**：
  - Phase 1 green（全 suite 绿、AST 禁止导入护栏通过）
  - parity tests green（C2 强化覆盖边界）
  - **Architecture approval**（本决策 + 冻结 owner 批准契约扩展范围）
- **允许**：`Runtime → GoalSelector`（经 feature flag `GOAL_SELECTOR_IMPL`，默认 `reference`）；真实 profile 验证 parity + soak

### Phase 3 — reference_select Retirement

- 前置：Phase 2 soak 期间 flag=`cognitive` 且零 parity 违规
- 允许：`@deprecated` → 一个 release 后删除；`CognitiveGoalSelector` 成为 canonical

---

## 8. Testing Ownership（测试责任）

| Owner | 负责测试 |
|---|---|
| **Goal Engine**（`goal_engine/*` + `tests/test_goal_selector_*`） | selector contract tests（11 字段 schema + parity C2）；KGReadable boundary tests（无 Word/Bug/Cluster 读取、无写回、不 import `DetectedMisconception`）；C2 parity（固定 fixture 等价 + 边界 fixture） |
| **Runtime**（`core/*` + `tests/test_engine_api.py` 等） | integration tests（`Runtime → GoalSelector` 经 flag 的端到端；soak 验证） |
| **KG**（`knowledge_graph/*` + `tests/test_knowledge_graph.py`） | schema / data validation（`unified_kg.schema.v3.1.json` 结构；`graph.py` 实现与 Protocol 一致） |

> 约束：Goal Engine 测试不得 import Runtime / SRS / frontend；边界测试以 AST 校验禁止 `core.misconception.DetectedMisconception` 进入 selector。

---

## 9. ADR（Goal 决策子系统架构决策记录）

### ADR-GOAL-001 · Goal Decision Ownership
- **Decision**：`goal_engine` 是唯一的 Goal Decision owner；负责 candidate generation / scoring / target TP selection / `GoalDecision` 输出。`Runtime` / `learning_policy` / `diagnosis_engine` / `transfer_engine` 均不得决定学习目标。
- **Reason**：避免目标决策碎片化（此前存在 `decide_policy` / `LearningPolicySelector` / `CognitiveGoalSelector` 三套未对齐逻辑）；单一 owner 收敛目标选择真相源。
- **Risk**：`learning_policy.decide_policy` 当前仍承担"下一步"决策（生产在途），Phase 2 须将其降级为 adapter 或移除，避免与 GoalSelector 双源。
- **Status**：PROPOSED（待冻结；与系统级 ADR-003 协同）

### ADR-GOAL-002 · Selector Boundary
- **Decision**：GoalSelector KG 面严格 TP-only（`KGReadable` 5 方法，`get_unlocks` 移除）；Misconception 仅经 `StudentState.misconceptions.tp_ids` 流入；禁止读 Word/Cluster/Bug 节点与相关边；输出 `GoalDecision` 不写回 KG。保持 `KG ⊃ GoalSelector`。
- **Reason**：v3.1 Inequality + Misconception Boundary（Formula B）+ Goal Contract Freeze；边界复审 = PASS。
- **Risk**：D3 decision record 表述过时（`{TP, Misconception}`），需对齐为 `{TP}` only。
- **Status**：RATIFIED（设计 PASS；`get_unlocks` 移除属 Phase 1 受控扩展）

### ADR-GOAL-003 · reference_select Migration
- **Decision**：`reference_select` 经三阶段（P1 adapter → P2 feature-flag fallback → P3 deprecate/remove）迁移为 `CognitiveGoalSelector`；**禁止直接删除**；全程保留 rollback。
- **Reason**：保留 rollback 能力；消除双份真相（共享 `common.py`）；渐进可控，不经一次性替换。
- **Risk**：过早退休丢失对照基线 → 缓解：Phase 3 才删，且须 soak 零 parity 违规。
- **Status**：PROPOSED

### ADR-GOAL-004 · Goal Engine Internal Architecture
- **Decision**：未来内部结构 = `selector.py`(orchestration) + `strategy.py`(ranking) + `scoring.py`(scoring adapter) + `common.py`(shared calculation utilities)。`common.py` 持有所有共享纯函数单源；禁止在 `selector/strategy/scoring` 重复 prerequisite traversal / knowledge path / confidence / reason。
- **Reason**：根绝 Phase 0 §1.4 双份真相漂移；`common.py` 非冻结共享层，`contracts.py` 保持最小冻结面。
- **Risk**：`common.py` 与 `contracts.py` 循环 import → 缓解：仅在函数体内 `from goal_engine.contracts import` 数据类/常量。
- **Status**：PROPOSED（Phase 1 落地）

---

## 10. 验收与状态

- 代码改动：**NO**（未创建 `common.py`、未改任何文件）
- 模块创建：**NO**
- `contracts.py` / Runtime / KG schema 改动：**NO**
- commit：**NO**
- 进入 **standby**。下一步可授权：Phase 1（含冻结 owner 对 M1 契约扩展 + `common.py` 提升的批准）。

*Goal System Architecture Consolidation — design only. Artifact: `docs/goal_system_architecture_decision.md`.*
