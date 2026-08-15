# GoalSelector Phase 0 Architecture Review（架构收敛评审）

> 评审角色：Goal Engine Architect（B）
> 评审类型：**只读架构收敛评审**（architecture consolidation review）
> 范围：GoalSelector Phase 0 Prototype（`goal_engine/selector.py` / `strategy.py` / `scoring.py`）+ 冻结契约层（`contracts.py`）+ 冻结设计评审 MUST-CONFIRM（M1–M4）
> 严守边界：❌ 未修改 `contracts.py` ❌ 未修改 `Runtime` ❌ 未修改 `Student Model` ❌ 未修改 `KG schema` ❌ 未修改 `SRS` ❌ 未修改 `frontend` ❌ 未接 `Exercise generation` ❌ 未 commit ❌ 未写新代码
> 结论：**CONSOLIDATION_PASS_WITH_ACTIONS**（架构可保留，需 Phase 1 闭合 4 项行动）

---

## 0. 评审对象与冻结基线

| 项 | 状态 |
|---|---|
| Goal Contract Freeze | ✅ `745806b feat(goal-engine): freeze decision contract`（HEAD 未动） |
| GoalSelector KG Consumer Design | ✅ |
| Design Review | ✅ `PASS_WITH_NOTES`（R1/R2 PASS，R3/R4 WITH_NOTES） |
| Phase 0 Prototype | ✅ 已生成，未 commit（3 模块 + 3 测试文件，9 新增测试全过；全 suite 61 passed / 0 failed，排除预存 `test_expert_loop.py` 沙箱 safe-delete 环境错误） |

新增/审查文件：
- `backend/src/goal_engine/selector.py`（编排层 select 循环）
- `backend/src/goal_engine/strategy.py`（排序 + GoalDecision 装配）
- `backend/src/goal_engine/scoring.py`（对 `contracts.py` 公共 API 的只读适配 + 2 个新纯函数）
- 冻结基线：`backend/src/goal_engine/contracts.py`（未读取其私有函数，仅消费公共 API + 冻结常量）

---

## 1. Phase 0 Prototype Review

### 1.1 三个模块边界是否合理？

**结论：边界合理，职责分层清晰。但存在「实现级重复」（非意图级重叠），需在 Phase 1 收敛。**

| 模块 | 职责 | 评价 |
|---|---|---|
| `selector.py` | 顶层 `select()` 编排：构造 `ai_map` → `rank_candidates` → 取 top-1 → `build_goal_decision`；注入 `weights` / `expected_impact_gain` | ✅ 纯编排，无评分/装配逻辑，边界干净 |
| `strategy.py` | 候选排序（`rank_candidates`）+ 决策装配（`build_goal_decision`：horizon/type、reason、knowledge_path、confidence_detail） | ✅ 选择逻辑与决策构造集中于此，符合「前额叶」语义 |
| `scoring.py` | 对 `contracts.score_candidate` / `candidate_pool` 的只读适配 + 新增 `build_ai_conf_map` / `knowledge_confidence` | ✅ 评分数学全部委托冻结公共 API，零重造 |

分层链路 `selector → strategy → scoring → contracts` 单向、无环，符合设计评审的模块边界预期。

### 1.2 是否违反 Goal Contract freeze？

**结论：未违反。**

- 冻结常量（`DEFAULT_WEIGHTS`、`REMEDIATION_MAX_MASTERY=0.6`、`REINFORCEMENT_MAX_MASTERY=0.8`、`ADVANCEMENT_TRANSFER_FLOOR=0.3`）均为**消费**（import 后使用），**未重定义**（未遮蔽、未覆盖）。
- 评分数学全部委托 `contracts.score_candidate` / `candidate_pool` 公共 API；`strategy.build_goal_decision` 装配出的 `GoalDecision` 字段与 `reference_select` 完全一致（由契约测试 C2 锁定）。
- `scoring.py` 的 `__all__` 重导出 `DEFAULT_WEIGHTS` 属于再导出（re-export），非重新定义。

### 1.3 是否违反 KG Consumer Boundary？

**结论：未违反（TP-only 表面保持干净）。**

- 实际调用的 `KGReadable` 方法仅：`get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_generated_edges`（全部 TP 键 / TP→TP 边）。
- **`get_unlocks` 未被原型调用** —— 主动规避了设计评审 R4 发现的语义矛盾（stored field vs 反向投影）。这是 M1 的正确临时处理。
- 无任何 `word_id` / `bug_id` / `cluster_id` / `context` 读取（由 C3 边界测试锁定）。

### 1.4 是否存在职责重复？

**结论：存在「实现级重复」，但属 Phase 0 故意解耦，须在 Phase 1 收敛。**

`strategy.py` 与 `contracts.py` 的 `reference_select` 各自**重新实现**了下列私有辅助逻辑（两份源码）：

| 重复项 | `contracts.py`（reference） | `strategy.py`（prototype） |
|---|---|---|
| horizon/type 推导 | `_decide_horizon_and_type`（:366） | `_decide_horizon_and_type`（strategy:35） |
| top-2 reason | `_top_reasons` + `_sig_attr`（:378） | `_top_reasons` + `_SIG_ATTR`（strategy:55） |
| 前置链收集 | `_collect_prereq_chain` / `_knowledge_path`（:398） | `_collect_prereq_chain` / `_knowledge_path`（strategy:65） |
| AI 边溯源表 | `_build_ai_conf_map`（:214） | `build_ai_conf_map`（scoring:29） |
| knowledge_confidence | 内联 `min(...ai_map.get...)`（:464） | `knowledge_confidence`（scoring:66） |

**性质**：意图层不重复（模块职责清晰），但**决策装配逻辑有双份真相（two sources of truth）**，漂移风险存在。当前由契约测试 **C2（parity）** 作为唯一护栏 —— 一旦 `reference_select` 或 `strategy` 任一改动而另一未同步，C2 仅在固定 fixture 上捕获，可能漏掉边界输入。

**文档卫生**：`selector.py`/`strategy.py`/`scoring.py` 的模块 docstring 标注为 `Phase 1.3.3-B`，与用户语境 `Phase 0 Prototype` 命名不一致，建议统一为 `Phase 0`（低优先级，规划阶段清理）。

---

## 2. Contract Alignment Review

输入：`StudentState` + `KGReadable`；输出：`GoalDecision`。逐项核对冻结契约（`contracts.py:178-195`）：

| 输出字段 | 原型来源 | 是否对齐 | 备注 |
|---|---|---|---|
| `target_skill` | `rank_candidates` top-1 `tp` | ✅ | 与 `reference_select` 同排序键 `(weighted_sum, is_root, blame)` |
| `score_breakdown` | `score_candidate` → `ScoreBreakdown` | ✅ | 5 维 + `weighted_sum`/`coverage`/`action_confidence` 完整 |
| `confidence_detail` | `ConfidenceBreakdown(knowledge, diagnosis, action)` | ✅ | 三概念齐全；`knowledge_confidence` = `min(ai_map.get((t,p),1.0))`，与 reference 内联式一致 |
| `intervention_plan` | `None` | ✅ | 契约允许 `Optional[InterventionPlan]=None`；1.3.3 不填充，正确 |
| `knowledge_path` | `_knowledge_path`（前置链 + target） | ✅ | 纯认知依赖拓扑，与 `reference_select` 同实现 |
| `reason` | `_top_reasons`（top-2 贡献信号） | ✅ | 可解释性标签 |
| `confidence` | `= action_confidence` | ✅ | 向后兼容标量 |
| `horizon` / `goal_type` | `_decide_horizon_and_type` | ✅ | 阈值用冻结常量 |
| `expected_impact` | `round(weighted_sum * 0.15, 4)` | ✅ | 与 reference 一致（未校准，钩子留后续） |
| `weights_used` | `dict(DEFAULT_WEIGHTS)` | ✅ | 自描述机制生效，可审计 |

**结论：完全符合冻结 contract。** 输入表面（TP-only + `StudentState` 5 字段）与输出表面（11 字段 `GoalDecision`）零偏差。契约测试 C1（字段形状）+ C2（与 `reference_select` parity）共同证明。

---

## 3. reference_select Migration Decision

### 当前形态

```
reference_select  ──┐
                    ├─ 并行（dual-track），parity-equivalent
CognitiveGoalSelector ──┘   （C2 契约测试锁定等价性）
```

`reference_select`（在 `contracts.py`）与 `CognitiveGoalSelector`（在 `selector.py`）逻辑等价、各自独立维护。

### 三个选项

| 选项 | 描述 | 优点 | 缺点 |
|---|---|---|---|
| **A. 继续双轨** | 两者长期并行，互不依赖 | 最安全、零迁移风险 | 双份真相、维护负担、漂移风险累积；永远无法退休 `reference_select` |
| **B. adapter migration（推荐）** | `CognitiveGoalSelector` 成为主实现；`reference_select` 退化为**带 feature flag 的 fallback adapter**；共享装配逻辑上提为 `contracts.py` 冻结公共 API | 单一真相源 + 保留 rollback + 消除重复 | 需一次受控契约扩展（Phase 1 上提共享 helper） |
| **C. 直接替换** | 用 `CognitiveGoalSelector` 直接覆盖 `reference_select`，立即删除旧实现 | 最快消除重复 | 无 rollback；未预见输入上 parity 破裂即无退路，风险最高 |

### 推荐方案：**Option B（adapter migration）**

理由：
1. **保留 rollback**：`reference_select` 作为 flag 后的 fallback 保留至 Phase 3，任何 parity 破裂可即时回退。满足用户「必须保留 rollback」。
2. **消除重复（解决 §1.4）**：Phase 1 将共享装配逻辑（见 §6）上提为 `contracts.py` 公共 API，使 `reference_select` 与 `CognitiveGoalSelector` 调用同一真相源，C2 护栏从「固定 fixture 等价」升级为「结构共享」。
3. **渐进可控**：Phase 2 才接 Runtime（经 feature flag 默认=`reference`），Phase 3 经 soak 后退休 `reference_select`，绝不一次性替换。

---

## 4. M1–M4 Resolution Proposal

针对设计评审 MUST-CONFIRM 未决项，给出每项 **Current state / Decision proposal / Reason / Risk**。

### M1 — `get_unlocks` 去留

- **Current state**：`get_unlocks` 声明于 `KGReadable` Protocol（contracts:62），实现为读取 stored field `node.get("unlocks")`（`graph.py:92`），覆盖 20/40 节点；`reference_select` 与 Phase 0 原型**均未调用**；设计叙事（反向投影 / v3.1 删 unlock 边）与代码/数据矛盾。
- **Decision proposal**：**从 GoalSelector 的 `KGReadable` surface 移除 `get_unlocks`**（设计评审推荐 Option A）。它未被任一实现使用，移除使消费面收缩为最小 TP-only 集合，并消解语义矛盾。随 v3.1 清理 `knowledge_graph.json` 中的 `unlocks` stored field（或在表面移除而保留数据，二选一）。
  - ⚠️ 移除 Protocol 方法 = 修改 `contracts.py`（冻结中）。故**执行须作为 Phase 1 受控契约扩展的一部分**，经冻结 owner 批准；Phase 0 现态下原型已正确地不调用它（边界已干净），仅待正式移除。
- **Reason**：最小、可审计、可冻结的表面；消除语义不一致；无功能损失（unused）。
- **Risk**：若未来某消费方需要 unlock 语义，需重新加入 —— **低**，因 unlock 语义归属 Diagnostic Coach / Knowledge Reasoning 服务层，非 GoalSelector 职责。

### M2 — weights 是否允许调整

- **Current state**：`DEFAULT_WEIGHTS`（0.35/0.20/0.20/0.15/0.10）在 `contracts.py:31` 已注「参考默认权重（可调）」；设计评审 R3 判定为**实现细节 / 非冻结契约**。
- **Decision proposal**：**保留 `DEFAULT_WEIGHTS` 为可调（非契约）**；契约仅冻结「5 维结构 + `weights_used` 自描述机制」。生产可传自定义 `weights`，但每次 `GoalDecision` 必须填充 `weights_used`（已强制）。在设计文档显式声明「具体权重值非冻结」。
- **Reason**：权重是调参超参，非结构契约；冻结会阻碍生产校准。
- **Risk**：跨环境权重不一致 —— 缓解：默认 `DEFAULT_WEIGHTS` + 每次必填 `weights_used`（已强制，可审计）。

### M3 — confidence 计算 ownership

- **Current state**：`knowledge_confidence`（requires 上 `min(ai_map)`）+ `diagnosis_confidence`（misconception 命中 / 根因代理 0.6/0.5）在 `reference_select` 与 `strategy.build_goal_decision` 中各实现一份；**折扣策略**（AI 边按其 meta confidence 折扣、专家边=1.0）为冻结契约，但**具体公式**为参考实现。
- **Decision proposal**：**折扣策略 = 冻结契约；具体计算 = 参考实现，归 GoalSelector strategy 模块所有、可被校准值替换**。Phase 1 将 `compute_confidence_breakdown(state, kg, target, breakdown, ai_map)` 上提为 `contracts.py` 冻结公共 API，使两实现共用。契约定义 3 字段 + 折扣策略；strategy 拥有当前参考计算，直至被校准模型替换。折扣因子 `0.6` 须源自 `knowledge_graph_meta.json`（数据事实），不以契约常量呈现。
- **Reason**：confidence 语义单一真相源；策略冻结、计算可调。
- **Risk**：生产替换公式时若未同步两路径会分歧 —— 缓解：共享 helper + C2 parity。

### M4 — transfer fallback

- **Current state**：`_transfer_potential` 优先用 `state.transfer`（实时迁移引擎），缺失时回退 `kg.get_transfer_targets`（20/40 覆盖）；设计评审 R4/M4 确认该回退须保留（contracts:272-275 已实现）。
- **Decision proposal**：**保留 transfer fallback 路径不变**（state.transfer 优先，KG transfer_targets 兜底）。正确且必要，无需改动，**作为不变量写入设计文档**。
- **Reason**：20/40 KG 覆盖不足以单独支撑；实时 `transfer_engine` 是主信号。
- **Risk**：`state.transfer` 缺失且 KG 覆盖低时 transfer 信号偏弱 —— 可接受，已由加权回退处理（无数据时 signal=0）。

---

## 5. Production Readiness Checklist

进入 Phase 1 前必须满足：

- [x] **contract stable** —— Goal Contract Freeze  intact；原型仅消费公共 API + 冻结常量，未触碰冻结结构/策略
- [x] **module ownership clear** —— `selector`（编排）/ `strategy`（排序+装配）/ `scoring`（访问+数学）分层明确；§1.4 重复项已识别待 Phase 1 收敛
- [x] **test boundary clear** —— C1 字段形状 / C2 parity / C3 TP-only 边界+无 `get_unlocks` / C4 禁止导入（AST 校验）；S1-S3 评分；K1-K2 epistemic discount；全 suite 61 passed
- [x] **rollback path exists** —— `reference_select` 并行保留；Phase 2 feature-flag 切换；Phase 3 才退休；**禁止直接删除**
- [x] **no frozen file modification** —— `contracts.py` / `Runtime` / `Student Model` / `KG schema` / `SRS` / `frontend` 均未改；Phase 0 为纯增量

> 全部 ✅。**Phase 1 可在 M1–M4 闭合（至少 M1 经契约扩展正式移除、M2/M3 文档明确、M4 已满足）后进入。**

---

## 6. Phase 1 Implementation Plan Update（仅规划，不实现）

> 本任务仅规划，不写代码、不 commit。下列 Phase 1–3 取代/细化早期 4-phase 草图（原型已完成的阶段即本评审的隐含 Phase 0）。

### Phase 1 — Contract Alignment（不接 Runtime）
1. **闭合 M1–M4**：
   - M1：经冻结 owner 批准，将 `get_unlocks` 从 `KGReadable` surface 移除（受控契约扩展）；清理/保留 `unlocks` stored field 随 v3.1。
   - M2：设计文档显式声明 `DEFAULT_WEIGHTS` 非冻结、可调；仅 5 维结构 + `weights_used` 为契约。
   - M3：设计文档显式标注折扣策略为契约、具体公式为参考实现；折扣因子 `0.6` 源自 meta。
   - M4：将 transfer fallback 写入设计文档作为不变量。
2. **消除 §1.4 重复（单一真相源）**：将共享装配逻辑上提为 `contracts.py` 冻结公共 API：
   - `assemble_goal_decision(state, kg, target, breakdown, *, weights, ai_map, expected_impact_gain)` → `GoalDecision`
   - `compute_confidence_breakdown(state, kg, target, breakdown, ai_map)` → `ConfidenceBreakdown`
   - `build_ai_conf_map(kg)`（已由 `scoring.py` 实现，提升为公共 API）
   - 使 `reference_select` 与 `CognitiveGoalSelector` 均调用上述 helper，**删除 strategy/scoring 中的副本**。
3. **强化 C2 parity 测试**：扩展 fixture 覆盖边界（无候选 / 全 AI 边 / transfer fallback / misconception 命中 / 自定义 weights）。
4. 契约扩展须经冻结 owner 批准（受控扩展，非破坏）。

### Phase 2 — Runtime Integration（Phase 0 禁止项，现可引入）
1. 经 **feature flag**（`GOAL_SELECTOR_IMPL: reference | cognitive`，默认 `reference`）将 `CognitiveGoalSelector` 接入 `Runtime.summarize()` → `StudentState` → `select()` 路径。
2. 真实 student profile 上验证 parity；soak 测试。
3. `reference_select` 全程保留为 rollback。

### Phase 3 — reference_select Retirement
1. Phase 2 soak 期间 flag=`cognitive` 且零 parity 违规后，标记 `reference_select` 为 `@deprecated`。
2. 一个 release 后移除 `reference_select`。
3. `CognitiveGoalSelector` 成为 canonical GoalSelector；ownership = `goal_engine/selector.py`（模块），契约冻结于 `contracts.py`。

---

## 验收（Acceptance）

**1. Phase 0 prototype 是否可以保留？**
✅ **可以保留。** 它是纯增量（未改任何冻结文件）、通过 parity（C2）与边界测试（C3/C4）、遵守 KG Consumer Boundary（不调用 `get_unlocks`）、与 `reference_select` 等价。作为 Phase 1 基础保留。唯一前提是 Phase 1 收敛 §1.4 重复，避免长期漂移。

**2. 下一步是否允许进入 Phase 1？**
✅ **允许，条件闭合 M1–M4。** Readiness Checklist 全绿；建议 Phase 1 启动一次**受控契约扩展**（批准将共享 helper 上提 `contracts.py` 公共 API）以根治重复。M1 正式移除 `get_unlocks` 亦需此扩展批准。

**3. reference_select 什么时候退休？**
⏸ **不在 Phase 0/1 退休。** 退休在 **Phase 3**，且仅在 **Phase 2 Runtime 集成 + feature-flag soak 零 parity 违规**之后。Phase 1–2 全程保留 `reference_select` 作为 rollback，**禁止直接删除**。

**4. GoalSelector 最终 ownership 属于哪里？**
- **生产实现模块**：`backend/src/goal_engine/selector.py`（`CognitiveGoalSelector`）。
- **冻结契约（接口 + 数据结构 + 折扣策略）**：`backend/src/goal_engine/contracts.py`。
- **共享计算 helper**（Phase 1 上提）：应归属 `contracts.py` 冻结公共 API，使参考实现与生产实现共用单一真相源。
- **调用方 ownership**（谁触发 `select()`）：属于 Runtime / Orchestrator 层（Phase 2 集成），不属 GoalSelector 自身。

---

## Scope & Boundaries Honored（本评审严守）

- ❌ 未修改 `contracts.py` / `Runtime` / `Student Model` / `KG schema` / `SRS` / `frontend`
- ❌ 未接 Exercise generation
- ❌ 未写新代码 / 未 commit
- ✅ 仅产出本文档（架构收敛评审）

**B = STANDBY / AWAITING PHASE 1 AUTHORIZATION（含 M1–M4 闭合 + 受控契约扩展批准）。**
