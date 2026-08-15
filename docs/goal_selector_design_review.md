# GoalSelector KG Consumer Design Review

> 评审角色：Contract Reviewer（B，冻结守门人 / 契约边界审计员）
> 评审类型：**只读设计评审**（read-only design review）
> 输入：
> 1. `docs/goal_selector_kg_consumer_design.md`（agent d，GoalSelector Design IN PROGRESS）
> 2. `backend/data/unified_kg.schema.v3.1.json`（RATIFIED 3.1.0）
> 3. `backend/src/goal_engine/contracts.py`（冻结契约层）
> 4. `backend/src/core/runtime.py`、`student_model/misconception.py`、`core/misconception.py`、`knowledge_graph/graph.py`（仅核对）
> 严守边界：❌ 未修改任何输入文件 ❌ 未修改 schema ❌ 未修改 contracts.py ❌ 未实现 GoalSelector ❌ 未 commit
> 结论：**PASS_WITH_NOTES**

---

## 0. 总览

| 审查项 | 结论 | 说明 |
|---|---|---|
| R1. TP-only Boundary | **PASS** | KG 消费面严格 = TP 层；无 Bug/Word/Cluster/Context 泄漏 |
| R2. Bug 与 Misconception 边界 | **PASS** | Bug=KG canonical ontology；Misconception=runtime state；selector 不依赖 bug_library |
| R3. 不提前冻结实现细节 | **PASS_WITH_NOTES** | 5 维 / knowledge_confidence 字段属契约；具体权重值与折扣公式属参考实现 |
| R4. KGReadable 完整性 | **PASS_WITH_NOTES** | 5 方法均声明+实现；`get_unlocks` 语义与实现/数据不符（stored field vs 反向投影） |

**总体结论：PASS_WITH_NOTES** —— 设计在最高风险的两条边界（R1 封闭性、R2 Bug/Misconception 分离）上正确且与代码事实一致；R3/R4 仅需在进入实现前澄清若干契约 vs 实现的边界，不构成设计阻塞。

---

## R1. TP-only Boundary —— PASS

**核对目标**：GoalSelector 的 KG 面是否严格落在 `{TP}` 节点 + `prerequisite`/`transfer`/`exam_weight`/`generated_edges`，Runtime 面是否严格为 `mastery`/`weakness_ranking`/`root_cause_tp`/`misconceptions`/`transfer`；是否存在 Bug/Word/Cluster/Context 泄漏。

**证据**：
- `contracts.py:56-63` `KGReadable(Protocol)` 声明 5 个只读方法：`get_prerequisites(tp_id)`、`get_transfer_targets(tp_id)`、`get_exam_weight(tp_id)`、`get_unlocks(tp_id)`、`get_generated_edges()`。前 4 个以 `tp_id` 为参，`get_generated_edges()` 无参但返回 `{"tp","requires","confidence"}`（TP→TP 边溯源）。**无任何以 `word_id`/`bug_id`/`cluster_id` 为参的读取**。
- `contracts.py` 实际调用点（reference_select / score_candidate / candidate_pool / `_*` 辅助）：仅 `get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_generated_edges`。全部 TP 层。
- `contracts.py:89-103` `StudentState.from_profile()` 仅取 `root_cause_tp` / `weakness_ranking` / `misconceptions` / `transfer`，并携带 `mastery`。无 KG 节点读取。
- `contracts.py:285-292` `_misconception_alignment()` 仅遍历 `state.misconceptions[].tp_ids` 与 `.confidence`，**不解析 Bug 语义**。
- `candidate_pool()`（346-363）候选来源 = `weakness_ranking[].tp_id` + `misconceptions[].tp_ids` + 其未达标 `get_prerequisites` 前置——**全为 TP id**。

**结论：PASS。** 设计文档 §1 Q1 / §4 / §6 的「TP-only + StudentState 通道」断言与代码事实一致；未发现任何 Bug/Word/Cluster/Context 泄漏。

---

## R2. Bug 与 Misconception 边界 —— PASS

**核对目标**：设计中「Bug = canonical KG ontology；Misconception = student runtime state」是否与当前代码事实一致；是否存在 selector 直接依赖 `bug_library` 的风险。

**证据（与代码事实逐项对齐）**：
- **Bug（KG canonical）**：`unified_kg.schema.v3.1.json:37` `kind` 枚举含 `bug`；`:103-115` `BugPayload`（`bug_id`/`name`/`category`→`bug_library.error_type`/`tp_ids`/`symptoms`/`teaching_hint`/`related_bugs`）。来源 = `bug_library.json`（design §5）。✅ canonical KG ontology。
- **Misconception（runtime state）**：`student_model/misconception.py:20-29` `Misconception`（`bug_id`/`name`/`frequency`/`confidence`/`tp_ids`），由 `MisconceptionMemory.record()`（:41-57）按 `bug_id` 累积，经 `Runtime.summarize()` 暴露。✅ runtime state。
- **DetectedMisconception（瞬时态）**：`core/misconception.py:55-69`，模块 docstring（:6-11）明确「瞬时检测产物，Goal Engine 不得直接消费」；`Misconception = DetectedMisconception` 别名（:123）仅为向后兼容。`tests/test_misconception_confidence_contract.py` T5 锁定 `goal_engine.contracts` 与 `core.runtime` 不 import `DetectedMisconception`。✅ 已排除。
- **Runtime.summarize()**（`core/runtime.py:25-55`）：`misconceptions` 来自 `m.misconception_memory.by_bug`（canonical），暴露 `bug_id`/`name`/`frequency`/`confidence`/`tp_ids`。与 design §3.2 一致。✅
- **StudentState.from_profile()**（`contracts.py:97-103`）：`misconceptions=list(profile.get("misconceptions",[]))`，逐字段照搬。✅
- **selector 是否直接依赖 bug_library**：grep 确认 `contracts.py` 仅 import `__future__`/`dataclasses`/`typing`，**无 `bug_library` 读取**；`_misconception_alignment` 只读 `tp_ids`/`confidence`，不触及 Bug 语义。`bug_library` 的真实消费者是 `student_model/misconception.py:_resolve_bug`（:77-96，runtime state 惰性补 name）与 `core/misconception.py:MisconceptionDetector._resolve_name`（瞬时态），**均不在 GoalSelector 路径上**。

**结论：PASS。** Bug 经「`bug_library` → `Misconception`(student state) → `Runtime.summarize()` → `StudentState.misconceptions`」的 Runtime 通道流入 selector，而非 KG 通道，与 v3.1 §1.2 及 design §5 完全吻合；selector 无 `bug_library` 直接依赖风险。

---

## R3. 不提前冻结实现细节 —— PASS_WITH_NOTES

**核对目标**：文档出现的「5 维 score / 权重 / ai confidence discount / knowledge_confidence」中，哪些属 design contract，哪些属 implementation detail；过早已冻结者标记。

**分类判定**：

| 条目 | 性质 | 判定 |
|---|---|---|
| 5 维 `ScoreBreakdown` 结构（root_cause/prereq/exam/transfer/misconception） | **契约** | 安全冻结：GoalDecision.score_breakdown 是冻结输出 schema 的一部分 |
| `ConfidenceBreakdown` 三概念（knowledge/diagnosis/action），含 `knowledge_confidence` 字段 | **契约** | 安全冻结：字段定义属输出契约 |
| Epistemic discount **策略**（AI 生成边按其 confidence 折扣、专家边=1.0） | **契约（策略）** | 安全冻结：影响 knowledge_confidence / prereq_readiness 语义，是消费侧诚实读 KG 的核心政策 |
| `weights_used` 自描述机制 | **契约** | 安全冻结：GoalDecision 必填字段，保证权重可审计 |
| `DEFAULT_WEIGHTS` 具体值（0.35/0.20/0.20/0.15/0.10） | **实现细节 / 可调超参** | ⚠️ **过早固化风险** |
| `knowledge_confidence` 具体计算（min over requires 的 ai_map） | **参考实现** | ⚠️ **过早固化风险** |
| discount 具体乘式（`readiness *= min(ai_confs)`） | **参考实现** | ⚠️ 建议标注 |
| discount 因子 `0.6` | **数据事实**（来自 `knowledge_graph_meta.json`） | ⚠️ 应源自 meta，不应作为契约常量呈现 |

**问题说明（仅意见，未改文档）**：
1. `DEFAULT_WEIGHTS` 在 `contracts.py:31-38` 已注明「参考默认权重（可调）」，但 design §1 Q3 表格与正文将其作为「5 维信号权重和=1.0」的既定事实陈述，读感接近 canonical。文档应**显式声明**：这 5 个具体值是可调参考默认，**非冻结契约**；生产实现可用不同权重，但必须经 `weights_used` 自描述。
2. `reference_select()` 中的 `knowledge_confidence` 计算（`contracts.py:464-468`）与折扣乘式是**参考实现**，生产实现可替换为校准值。文档应区隔「字段契约」与「当前参考计算」。
3. 折扣因子 `0.6`（AI 边 conf）是 `knowledge_graph_meta.json` 的数据事实，文档应明确其来源，避免被误读为硬编码契约常量。

**结论：PASS_WITH_NOTES。** 结构层（5 维 / 三概念 / 折扣策略 / weights_used）属契约，可冻结；具体权重值与参考计算式属实现细节，需在文档中明确「可调 / 可替换」。

---

## R4. KGReadable 完整性 —— PASS_WITH_NOTES

**核对目标**：当前 `KGReadable` 是否真支持 `get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_unlocks` / `get_generated_edges`；`get_generated_edges` 是否应属 GoalSelector surface；争议点提出。

**证据**：
- **声明**：`contracts.py:56-63` Protocol 声明全部 5 方法。
- **实现**：`knowledge_graph/graph.py` 全部实现——`get_prerequisites`(:28)、`get_exam_weight`(:80)、`get_transfer_targets`(:86)、`get_unlocks`(:92)、`get_generated_edges`(:98)。✅ 接口 + 实现均存在。
- **数据填充实测**（本仓 `knowledge_graph.json` + `knowledge_graph_meta.json`）：40 个 TP 节点；`exam_usage` 40/40、`transfer_targets` 20/40、`unlocks` **20/40**、meta `generated_edges` 12 条。说明 5 个方法在真实图谱上均可返回非空（transfer/unlocks 覆盖 20/40，其余回退到 `state.transfer`）。✅ 支持真实存在。

**争议 / 备注**：

1. **`get_unlocks` 语义与实现/数据不符（需澄清）**。
   - design §3.2 / Q3 表述：`get_unlocks` =「prerequisite 反向投影…v3.1 删 `unlock` 边…`get_unlocks` 为只读投影」。
   - 实际 `graph.py:92-96`：`return node.get("unlocks", [])` —— 读取**存储字段**，非反向投影计算。
   - 实际数据：`unlocks` 仍以 stored field 存在于 **20/40** 节点（与「v3.1 删 unlock 边 / 不另存」的叙事矛盾）。
   - 结论：当前 `get_unlocks` = 存储字段读取，并非设计所述「反向投影」；设计叙事与代码/数据不一致。功能上可用，但**语义契约必须无歧义**，进入实现前须裁决（见下「必须确认事项」）。

2. **`get_unlocks` 在参考模型中未被调用**。
   - `reference_select` / `score_candidate` / `candidate_pool` 均未调用 `get_unlocks`（`contracts.py` 全文 grep 仅 Protocol 声明处出现）。即它是一个**声明但未使用的 surface 方法**。对「最小、可审计、可冻结」的消费面目标而言，要么在参考/生产实现中实际使用，要么从 GoalSelector 的 `KGReadable` surface 中移除。

3. **`get_generated_edges` 是否应属 surface：属于，无争议**。
   - 它是 epistemic discount 的唯一溯源来源（`_build_ai_conf_map`，`contracts.py:214-228`），折扣策略（R3 已判定为契约）依赖它。设计将其纳入 surface 正确，应保留。

**结论：PASS_WITH_NOTES。** 5 方法均声明+实现+数据可达；`get_generated_edges` 留于 surface 正确。需澄清 `get_unlocks` 的真实语义（stored field vs 反向投影）及其在 surface 中的去留。

---

## 总体结论

**PASS_WITH_NOTES。**

设计在两条最高风险边界上正确：
- **R1 封闭性**：GoalSelector KG 面严格 TP-only，Runtime 面严格 5 字段，无 Bug/Word/Cluster/Context 泄漏。
- **R2 分离**：Bug（KG canonical）与 Misconception（runtime state）边界与代码事实一致，selector 不依赖 `bug_library`。

R3/R4 的不一致均为**契约 vs 实现的边界澄清**，不阻塞设计本身：
- R3：权重具体值、discount 具体公式属参考实现，应明确「可调/可替换」；
- R4：`get_unlocks` 语义（stored field 而非反向投影）与设计叙事冲突，且参考模型未使用。

---

## 进入 implementation 前必须确认事项（MUST-CONFIRM）

1. **`get_unlocks` 去留与语义**：
   - 选项 A：从 GoalSelector 的 `KGReadable` surface 中**移除** `get_unlocks`（推荐——参考模型未使用，保持最小面）；
   - 选项 B：保留，但将实现改为**真正的 prerequisite 反向投影**（由 `get_prerequisites` 计算），并修正设计文档「只读投影 / v3.1 删 unlock 边」的叙事，使代码/数据/文档一致；
   - 选项 C：保留为 stored-field 读取，但文档须改为「读取节点 `unlocks` 存储字段」，不再称「反向投影」。
   - 同时决定 `knowledge_graph.json` 中 `unlocks` 字段（现 20/40 节点）是否随 v3.1 清理。

2. **权重契约化边界**：在设计文档显式声明 `DEFAULT_WEIGHTS`（0.35/0.20/0.20/0.15/0.10）为**可调参考默认、非冻结契约**；生产实现可替换，但必须经 `GoalDecision.weights_used` 自描述。仅「5 维结构 + weights_used 机制」为契约。

3. **参考实现 vs 契约的标注**：将 `reference_select` 中的 `knowledge_confidence` 计算与折扣乘式明确标注为**参考实现**（生产可替换）；仅「AI 边按其 confidence 折扣、专家边=1.0」的**折扣策略**为契约。折扣因子 `0.6` 须源自 `knowledge_graph_meta.json`，不以契约常量呈现。

4. **数据覆盖认知**：确认 `transfer_targets`（20/40）、`unlocks`（20/40）的部分覆盖对 selector 行为可接受——其余节点经 `state.transfer`（实时迁移引擎）回退，须在实现中保留该回退路径（当前 `contracts.py:272-275` 已实现，须保持）。

---

## 停止点

本设计为**只读评审**，已完成。未修改任何输入文件、未修改 schema / contracts.py、未实现 GoalSelector、未 commit。等待下一步授权（如：采纳 MUST-CONFIRM 澄清 → 进入 GoalSelector Implementation；或先修订 design doc 后再 ratify）。B 回到 standby。
