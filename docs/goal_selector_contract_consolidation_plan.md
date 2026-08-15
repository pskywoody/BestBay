# GoalSelector Contract Consolidation Plan（契约收敛计划）

> 角色：Goal Engine Architect（B）
> 阶段：GoalSelector Contract Consolidation（**只设计，不实现**）
> 基于：
> - `docs/goal_selector_phase0_arch_review.md`（架构收敛评审）
> - `backend/src/goal_engine/contracts.py`（冻结契约层 + `reference_select`）
> - `CognitiveGoalSelector` 原型（`selector.py` / `strategy.py` / `scoring.py`）
> 严守边界：❌ 不写代码 ❌ 不修改 `contracts.py` / `Runtime` / `Student Model` / `KG schema` / `SRS` / `frontend` ❌ 不接 Exercise generation ❌ 不 commit
> 结论：**CONSOLIDATION_DESIGN_READY**（设计就绪；进入实现前需冻结 owner 批准契约扩展范围）

---

## 0. 设计原则

1. **冻结层最小**：`contracts.py` 只保留「结构 + 策略 + 已声明的参考评分模型」，不承载可替换的装配逻辑。
2. **单一真相源**：`reference_select` 与 `CognitiveGoalSelector` 共享同一套参考实现，消除 §1.4 指出的双份真相。
3. **rollback 永远可回退**：`reference_select` 退化为 flag 后的 fallback，禁直接删除。
4. **契约扩展受控**：任何对 `contracts.py` 的改动均属「冻结契约扩展」，须冻结 owner 批准，且不得改变已冻结的输出 schema 与策略语义。

---

## 1. Shared Logic Ownership（共享逻辑归属）

| 逻辑 | 最终归属 | 理由 |
|---|---|---|
| `candidate_pool`（候选枚举） | **A. contracts.py**（保留，公共） | 它是「输入状态 → 候选集」的结构性映射，属契约表面；且已是 `contracts.py` 声明的公共参考模型。禁止移出（见 §3 禁止项）。 |
| `score_candidate`（5 维评分） | **A. contracts.py**（保留，公共） | `contracts.py` 显式定位为「参考评分模型」；评分数学即契约参考实现。禁止移出。 |
| horizon decision（`_decide_horizon_and_type`） | **B. goal_engine/common.py**（新，非冻结共享层） | 确定性映射（mastery/transfer → goal_type/horizon），消费冻结常量；两实现必须一致，应单源。移出 contracts.py 使冻结层更薄。 |
| `knowledge_path`（`_knowledge_path`） | **B. goal_engine/common.py** | 定义契约输出字段 `knowledge_path` 的构造（纯 KG 拓扑）；两实现须产出相同链，单源。 |
| prerequisite chain（`_collect_prereq_chain`） | **B. goal_engine/common.py**（并入 `build_knowledge_path`） | `knowledge_path` 的内部，同上。 |
| reason generation（`_top_reasons` / `_sig_attr`） | **B. goal_engine/common.py** | 定义契约输出字段 `reason`（top-2 贡献信号）；纯函数 `(ScoreBreakdown, weights)`，5 维名→属性映射为结构事实；两实现须一致，单源。 |
| confidence calculation | **策略冻结于 A，公式实现于 B** | **折扣策略**（AI 生成边按其 meta confidence 折扣、专家边=1.0）为冻结契约，声明在 `contracts.py`；**具体公式**（`min` over requires、根因代理 0.6/0.5）为可替换参考实现，置于 `common.py` 的 `compute_confidence_breakdown`。 |

**归属选择器内部（C. selector internal，不共享）：**
- `rank_candidates`：特定排序编排（枚举 + 评分 + `(weighted_sum, is_root, blame)` 排序元组）—— `CognitiveGoalSelector` 的特有编排，非共享。
- `select` 循环（`CognitiveGoalSelector.select` / `select_goal`）：顶层编排，selector 特有。
- `build_goal_decision` 装配：把各字段组装进 `GoalDecision` 的**编排**留在 `strategy.py`，但其每个子计算（horizon/path/reason/confidence）**委托 `common.py`**。

**依赖方向（避免循环 import）：**
- `common.py` 仅 `from goal_engine.contracts import` **数据类与常量**（`ConfidenceBreakdown` / `ScoreBreakdown` / `DEFAULT_WEIGHTS` / `*_MASTERY` / `*_FLOOR` / `*_NORM`），且只在函数体内引用 → 不触发名字级循环。
- `contracts.score_candidate` / `reference_select` 从 `common` 导入共享 helper。`common` 不导入 `score_candidate` → 无环。
- （Phase 1 实现时验证：若仍有环，改为 `common.py` 内 `from goal_engine import contracts` 模块级导入、函数内访问 `contracts.DEFAULT_WEIGHTS`。）

---

## 2. reference_select Migration Strategy（迁移策略）

目标形态：`reference_select` 同时承担 **compatibility adapter + fallback + deprecated API** 三态，按阶段演化，**永不立即删除**。

### 阶段 0（现态）→ 阶段 1（P1：去重）
- `reference_select` 重构为**委托 `common.py`** 的薄包装：内部调用 `common.build_ai_conf_map` / `decide_goal_type_and_horizon` / `build_knowledge_path` / `top_reasons` / `compute_confidence_breakdown` + `contracts.score_candidate` / `candidate_pool`。
- **签名严格不变**：`reference_select(state, kg, *, weights=None, expected_impact_gain=0.15) -> Optional[GoalDecision]`。
- 行为零变化 → 与 `CognitiveGoalSelector` 经 `common.py` 共享同一逻辑，C2 parity 天然成立。

### 阶段 2（P2：Runtime 集成 + feature flag）
- 引入 **feature flag** `GOAL_SELECTOR_IMPL`：`"reference"`（默认）| `"cognitive"`。
- Runtime/Orchestrator 据 flag 选择实现：
  - `reference` → `reference_select` 为**活动实现**，`CognitiveGoalSelector` 为影子。
  - `cognitive` → `CognitiveGoalSelector` 为活动实现，`reference_select` 降为**fallback**。
- 真实 student profile 上验证 parity，soak 观察。

### 阶段 3（P3：退休）
- soak 期间 flag=`cognitive` 且零 parity 违规后，给 `reference_select` 加 `@deprecated`（保留实现、发 `DeprecationWarning`，签名仍兼容）。
- 一个 release 后删除 `reference_select`。`CognitiveGoalSelector` 成为 canonical。

**三态定义：**
- **compatibility adapter**：阶段 1 起，`reference_select` 即是对外兼容入口（签名不变，旧调用方/旧测试零改动）。
- **fallback implementation**：阶段 2 起，flag=`reference` 时为活动实现；flag=`cognitive` 时为待命 fallback。
- **deprecated API**：阶段 3 起，`@deprecated` 标记，保留供紧急回退，直至删除。

---

## 3. contracts.py Change Boundary（契约改动边界）

### 可进入「冻结契约扩展」（须冻结 owner 批准）
- **M1**：从 `KGReadable` Protocol 移除 `get_unlocks`（契约改动，批准后可做）；`knowledge_graph/graph.py` 的实现方法**保留不动**（不要求修改 KG loader，仅从契约必需接口中移除）。
- **折扣策略声明**：将折扣策略（AI 边按 meta confidence 折扣、专家边=1.0）以显式、可机检形式声明于 `contracts.py`（如常量/文档），`EXAM_WEIGHT_NORM` / `TRANSFER_WEIGHT_NORM` 已存在，补充策略说明。
- **内部重构**：`reference_select` / `score_candidate` 改为委托 `common.py`（**签名与行为不变**，不属结构性改动）。
- **M2/M3/M4 文档 ratification**：在 design contract 文档明确 `DEFAULT_WEIGHTS` 非冻结、折扣策略冻结/公式参考、transfer fallback 为不变量（主要为文档，非代码结构改动）。

### 禁止移动 / 禁止改动（Do Not）
- ❌ 将 `score_candidate` / `candidate_pool` 移出 `contracts.py`（它们是契约声明的参考评分模型，移出即破坏冻结表面与既有测试）。
- ❌ 改动 `GoalDecision` / `ConfidenceBreakdown` / `ScoreBreakdown` 字段 schema（冻结输出契约）。
- ❌ 改变冻结常量的**语义**（`REMEDIATION_MAX_MASTERY` 等所编码的 mastery→goal_type 映射为冻结策略；值本身若需调，须显式 ratification，不可静默改）。
- ❌ 改动 `KGReadable` 方法签名（除批准的 M1 移除 `get_unlocks` 外）。
- ❌ 在 `contracts.py` 引入 Runtime / SRS / frontend 耦合。
- ❌ 将 `CognitiveGoalSelector` 本身纳入 `contracts.py`（它是生产实现，归属 `selector.py`）。
- ❌ 在冻结层引入可变全局配置/状态。
- ❌ 触碰 `Runtime` / `Student Model` / `KG schema` / `SRS` / `frontend`（既有边界）。

---

## 4. M1–M4 Final Resolution Proposal（最终建议）

### M1 — `get_unlocks` 去留
- **最终建议：从 `KGReadable` Protocol 移除。**
- 理由：两实现（`reference_select` 与 `CognitiveGoalSelector`）均未调用；设计叙事（反向投影 / v3.1 删 unlock 边）与代码（stored field，20/40 节点）矛盾；移除使消费面收缩为最小 TP-only，消解语义不一致，无功能损失。
- 处理：Protocol 移除（契约扩展，批准）；`graph.py` 实现保留不动；`knowledge_graph.json` 中 `unlocks` stored field 可随 v3.1 数据清理（非 schema 改动，低优先级）。
- 风险：低。unlock 语义归属 Diagnostic Coach / Knowledge Reasoning 服务层，非 GoalSelector 职责；若未来需要，以清晰命名的新方法重新加入。

### M2 — weights 是否可调
- **最终建议：`DEFAULT_WEIGHTS` 为非冻结、可调的参考默认；契约仅冻结「5 维结构 + `weights_used` 自描述机制」。**
- 理由：权重是调参超参，非结构契约；冻结会阻碍生产校准。
- 处理：design contract 文档显式声明（其 `contracts.py:31` 已注「可调」，ratify 进契约文档）；生产可传自定义 `weights`，每次 `GoalDecision` 必填 `weights_used`（已强制）。
- 风险：跨环境权重不一致 → 缓解：默认 `DEFAULT_WEIGHTS` + 必填 `weights_used` 可审计。

### M3 — confidence 公式归属
- **最终建议：折扣策略冻结于 `contracts.py`；具体公式为可替换参考实现，归属 `common.py` 的 `compute_confidence_breakdown`，由 GoalSelector strategy 层拥有、可被校准模型替换。**
- 理由：策略（AI 边折扣、专家边=1.0）是诚实消费 KG 的核心政策，须冻结；公式（min over requires、根因代理 0.6/0.5）是参考默认，应可替换。折扣因子 `0.6` 是 `knowledge_graph_meta.json` 的**数据事实**，不以契约常量呈现。
- 处理：两实现均调用同一 `common.compute_confidence_breakdown` → 单源。
- 风险：生产替换公式若未同步两路径会分歧 → 缓解：共享 helper + C2 parity。

### M4 — transfer fallback
- **最终建议：保留为不变量（frozen behavioral invariant）。**
- 理由：`state.transfer`（实时迁移引擎）优先；缺失时回退 `kg.get_transfer_targets`（20/40 覆盖）。20/40 覆盖不足以单独支撑，实时信号为主。
- 处理：无代码改动；写入 design contract 作为不变量（contracts:272-275 已实现，须保持）。
- 风险：两者皆缺时 transfer 信号偏弱 → 可接受，已用加权回退处理（无数据时 signal=0）。

---

## 5. Phase 1 Implementation Order（仅步骤，不实现）

1. **冻结 owner 批准**：ratify 契约扩展范围（M1 移除 `get_unlocks`；M2/M3/M4 文档 ratification；折扣策略声明）。
2. **新建 `goal_engine/common.py`**：提升下列共享参考 helper（语义严格对齐当前 `reference_select`）：`build_ai_conf_map`、`decide_goal_type_and_horizon`、`build_knowledge_path`/`collect_prereq_chain`、`top_reasons`、`compute_confidence_breakdown`。注意循环 import（见 §1）。
3. **重构 `reference_select`**：委托 `common.py` helper；**签名/行为零变化**；扩展契约测试断言行为一致。
4. **重构 `CognitiveGoalSelector`**（`selector.py` / `strategy.py` / `scoring.py`）：消费 `common.py` helper；**删除** `strategy.py` / `scoring.py` 中的重复私有副本。
5. **M1 执行**：从 `KGReadable` Protocol 移除 `get_unlocks`（contracts.py，批准）；`graph.py` 实现不动；可选清理 `knowledge_graph.json` 的 `unlocks` stored field。
6. **强化 C2 parity 测试**：扩展 fixture（无候选 / 全 AI 边 / transfer fallback / misconception 命中 / 自定义 weights）锁定两实现对 `common.py` 的一致性。
7. **M2/M3/M4 ratification**：更新 design contract 文档（`goal_selector_kg_consumer_design.md` 或 consolidation 附录），明确 weights 非冻结、折扣策略冻结/公式参考、transfer fallback 不变量。
8. **验证**：全 suite 绿（基线 61 passed + 新增）、AST 禁止导入护栏通过、除批准扩展外冻结文件语义未变 → 进入 Phase 2 评审。

> Phase 2（Runtime 集成，feature flag 默认 `reference`）与 Phase 3（soak 后 `reference_select` deprecate→remove）见 §2，本计划不展开实现。

---

## 最终回答：是否可以进入 Runtime integration？

**❌ 暂不可进入 Runtime integration。**

Runtime integration 属 **Phase 2**，前置条件是 **Phase 1 契约收敛完成且全绿**：
- 共享逻辑经 `common.py` 去重（消除 §1.4 双份真相）；
- M1–M4 已闭合（M1 经契约扩展正式移除 `get_unlocks`；M2/M3/M4 文档 ratification）；
- C2 parity 测试已强化覆盖边界；
- 冻结 owner 已批准契约扩展范围。

当前仅完成**设计**（本计划 + 前置架构评审），尚未实现 Phase 1。故 **Runtime integration 不在本阶段授权范围**，须待 Phase 1 绿灯后，方可在 feature flag 下接入 Runtime。这与此前架构评审结论一致（Phase 2 = Runtime integration）。

---

## Boundaries Honored（本计划严守）

- ❌ 未写代码 / 未修改 `contracts.py` / `Runtime` / `Student Model` / `KG schema` / `SRS` / `frontend`
- ❌ 未接 Exercise generation / 未 commit
- ✅ 仅产出本文档（设计，不实现）

**B = STANDBY / AWAITING PHASE 1 AUTHORIZATION（含冻结 owner 对契约扩展范围的批准）。**
