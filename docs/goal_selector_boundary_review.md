# GoalSelector Design Review — Freeze Boundary (Checkpoint Owner A)

> 角色：Checkpoint Owner / Freeze Boundary Reviewer。
> 范围：只读审查，不写代码，不 commit。
> 审阅对象：
> - `docs/goal_selector_kg_consumer_design.md`（GoalSelector Design · KG Consumer Boundary Design，agent d 产出，IN PROGRESS → 等待 review）
> - `backend/src/goal_engine/contracts.py`（Goal Contract Freeze `745806b`，未改动）
> - `docs/phase1.3.3_post_freeze_boundary_report.md`（Step 3：Field consumption TBD）
> - `docs/misconception_confidence_contract.md`（Misconception Boundary 1.3.1-F）
> - `backend/tests/test_phase13_freeze.py`（Foundation Freeze B-side 只读边界）
> - `backend/data/unified_kg.schema.v3.1.json`（KG Protocol v3.1，已 RATIFIED 3.1.0）
>
> 严格禁止（已遵守）：❌ 修改 schema　❌ 修改 Runtime　❌ 实现 GoalSelector　❌ commit。

---

## Verdict

**PASS** ✅（设计文档与冻结契约面均合规；含 2 项条件，均非契约违规）

---

## 1. Review Scope & Method

本审查评估 GoalSelector Design 是否违反三道冻结边界。被审查的 "GoalSelector Design" 是已存在的 `docs/goal_selector_kg_consumer_design.md`（agent d 作为 KG Consumer Boundary Architect 产出，协议设计、未实现）。该设计锚定在**已 ratify 的 KG Protocol v3.1（3.1.0）** 与**已冻结的 `contracts.py`** 之上。

审查方法：将设计文档的每一项边界主张逐条对照三道冻结边界 + 用户指定的三项确认点，并交叉核对 `contracts.py` 实际代码事实。

> 注：本会话早段的一轮 glob 未命中该设计文档（并行进程在搜索之后才产出）。本审查以**当前工作树实际存在的设计文档**为准。

---

## 2. Freeze Boundary Checks

### 2.1 Foundation Freeze（tag `phase1.3-foundation-freeze` @ `6ce8283`）
- **B-side 只读边界**（`test_phase13_freeze.py::test_bside_readonly_boundary`）：`KnowledgeGraph` 仅含读方法，无 `save`/`write`/`update`/`persist`/`add_node`/`set_node`。
- 设计文档 §2 明确 `KGReadable` 无写回方法，GoalSelector 只产出 `GoalState`、不反向污染认知层（contracts.py 冻结边界 #5）。✅
- Epistemic discount（AI 边 conf=0.6）在消费侧经 `get_generated_edges()` 落地（设计 §4）。✅
- **结论：PASS**

### 2.2 Phase 1.3.1-F Misconception Boundary
- canonical = Formula B（`student_model.Misconception`，`confidence = 1 - 0.5**frequency`），持久化，经 `Runtime.summarize()` 暴露为 `StudentState.misconceptions`。
- 设计文档 §1 Q2 / §5 明确：GoalSelector **不读 KG 的 `Bug`/`causes`/`related_bugs`**，misconception 信号经 `StudentState.misconceptions`（Runtime 序列化学生态）流入；`_misconception_alignment` 只查 `StudentState.misconceptions[].tp_ids`，不触 KG。完全符合 Misconception Boundary（只消费 Formula B，禁 `DetectedMisconception`）。✅
- **结论：PASS**

### 2.3 Goal Contract Freeze（`745806b`）
- 设计文档锚定 `contracts.py` 的 `StudentState` + `KGReadable` → `GoalDecision` 契约面，未修改 `contracts.py`。✅
- `contracts.py` 顶层 import 仅 stdlib；无 `core.runtime` / `student_model` / `knowledge_graph` / `Orchestrator` / UI 导入。设计文档仅引用、未改。✅
- `GoalDecision` 冻结 11 字段 + `ConfidenceBreakdown` 未被扩写。✅
- **结论：PASS**

### 2.4 GoalSelector Design 文档审查（`docs/goal_selector_kg_consumer_design.md`）
逐条核对设计主张：
- **KG Consumer Surface 闭合集 = {TP} 节点 + 5 个 `KGReadable` 读方法**（均 `tp_id` 参数）→ 与 v3.1 授权边界一致（GoalSelector 只读 TP 层）。✅
- **不读 `Word`/`Cluster`/`ConfusionPair`/`Bug`/`Collocation`/`Context` 节点**，不读 `family`/`confusionWith`/`triggers`/`causes`/`related_bugs`/`collocatesWith` 边 → 属 serving layer，由其它 consumer 消费（设计 §4/§6）。✅
- **数据流**：`Runtime.summarize()` → `StudentState`（外部 `from_profile()` 构造后传入）；Unified KG (v3.1) → `KGReadable`（只读）。两输入正交，GoalSelector 不 import/call Runtime。✅
- **Epistemic discount 消费侧落地**：`_build_ai_conf_map` 仅 AI 边入表（conf=0.6），专家边默认 1.0；作用于 `prereq_readiness` / `transfer_potential`。✅
- **未改 schema / 未写 GoalSelector 实现代码 / 未迁移数据**（设计 §7 纪律声明）。✅
- **结论：PASS** —— 设计文档本身不违反任何冻结边界。

---

## 3. Confirmation Points（用户指定三项确认）

| # | 确认项 | 结果 | 证据 |
|---|---|---|---|
| 1 | `StudentState` + `KGReadable` 作为候选输入协议符合冻结方向 | ✅ | 设计文档 §3 数据流图与冻结契约面完全一致；post-freeze Step 3 的候选协议被落地为设计 |
| 2 | 不提前锁死 `StudentState` 内部字段消费 | ✅ | 冻结阶段（post-freeze Step 3）正确保留 "Field consumption: TBD during Selector Design"；**进入 Selector Design 阶段后由本设计文档适当指定**（mastery→prereq、weakness_ranking→root_cause、misconceptions→misconception_alignment、transfer→transfer_potential），这正是设计阶段的职责，非越界预锁 |
| 3 | 不引入 Runtime / SRS / UI 依赖 | ✅ | 设计文档仅引用 `contracts.py`；`StudentState` 由外部构造传入，GoalSelector 不 import Runtime；无 SRS/UI 依赖 |

---

## 4. Allowed Surface（GoalSelector Design 可消费）

- **输入契约（已冻结）**：`StudentState`（容器）+ `KGReadable`（只读接口）→ 输出 `GoalDecision`（冻结 schema）。
- **`StudentState` 字段**（canonical，经 `Runtime.summarize()`）：`misconceptions`（`confidence=1-0.5**frequency`，按 `tp_ids` 匹配）、`mastery`、`root_cause_tp`、`weakness_ranking`、`transfer`。
- **`KGReadable` 读方法（闭合集）**：`get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_unlocks` / `get_generated_edges`（均以 `tp_id` 参数）。
- **KG 元素**：`TP` 节点 + `prerequisite` / `transfer` 边（只读）。
- **Misconception 数据**：经 `StudentState.misconceptions`（学生态实例）；**不**经 KG 节点（v3.1 已将 Misconception 移出 KG）。
- **Epistemic discount**：经 `get_generated_edges` 对 AI 生成边（conf=0.6）折减。
- **输出**：`GoalDecision{target_skill, knowledge_path, reason, confidence_detail(3-way), horizon, goal_type, expected_impact, score_breakdown, weights_used, intervention_plan=None}`。

---

## 5. Forbidden Surface（GoalSelector Design 禁止）

- ❌ **Runtime / Orchestrator 耦合**：不得 import `core.runtime` / `Orchestrator`；`StudentState` 由外部 `from_profile()` 构造后传入。
- ❌ **SRS / 学生会话态**：不得直接读 SRS / SM-2 内存态（超出 `StudentState` 形状）。
- ❌ **UI / frontend**：不得引入 Dart / UI 依赖。
- ❌ **KG schema 写回**：`KGReadable` 只读；不得 `save`/`write`/`persist`/`add_node`（Foundation Freeze 边界 #5）。
- ❌ **KG 节点越层**：不得直接读 `Word` / `Cluster` / `ConfusionPair` / `Collocation` / `Context` / `Bug` 节点（属 serving / 解释层；GoalSelector 只读 TP 层 via `KGReadable`）。
- ❌ **KG 边越界**：不得读 `triggers`（Word→TP serving 桥）、`causes` / `related_bugs`（Bug 解释层）、`confusionWith` / `family` / `collocatesWith`（诊断层）、`unlock` / `observedAs`（非存储）。
- ❌ **Misconception KG 节点**：v3.1 已将其移出 KG；不得读 Misconception KG 节点（用 `StudentState.misconceptions`）。
- ❌ **DetectedMisconception**（`core`，瞬时）：Goal Engine 永不消费（Misconception Boundary）。
- ❌ 修改 freeze 配置 / 生产默认；❌ commit。

---

## 6. Review Findings

- **F1 — 冻结契约面全面合规**：`StudentState + KGReadable → GoalDecision` 与三道冻结边界（Foundation / Misconception / Goal Contract）均一致。✅
- **F2 — 候选输入协议符合冻结方向，无字段预锁**：冻结阶段保留 "TBD"，设计阶段适当指定消费映射——正确分工。✅
- **F3 — 无 Runtime / SRS / UI 依赖**：`contracts.py` stdlib-only；设计文档仅引用、未改。✅
- **F4 — ⚠️ 文档不一致（非契约违规，待 reconciled）**：D decision record（`docs/unified_kg_protocol_decision_record.md` D3）将 GoalSelector 的 KG 消费列为 `{TP, Misconception}` 节点；**本设计文档已采用 v3.1 授权边界 `{TP}` only**（Misconception 移出 KG，错误数据经 `StudentState`）**。本审查确认设计文档的边界是正确/权威的，D3 表述已过时。应在 KG ratify / D 产物定稿时对齐（D3 不改设计，只改正自身表述）。
- **F5 — ⚠️ 条件（非违规）**：设计文档引用 `reference_select` / `score_candidate` / `DEFAULT_WEIGHTS` 作为具体消费映射与参考算法，并明确标注生产实现将"替换 `reference_select`、接实时 `transfer_engine` + `GoalState` 持久化"。设计指定消费映射属设计阶段职责，不违规；但生产实现算法可能调整，产出时须以本边界复审。
- **F6 — Gate 说明**：设计文档本身已通过边界审查（PASS）。实际生产 GoalSelector **实现**（替换 `reference_select`）仍 TBD，属下一阶段（需显式 re-gate 授权）。
- **F7 — 设计文档合规**：`docs/goal_selector_kg_consumer_design.md` 的 KG Consumer Surface 闭合集、数据流、epistemic discount 落地、纪律声明，均与 v3.1 (RATIFIED) 及冻结 `contracts.py` 一致，无越界。✅

---

## 7. 条件与下一步

- **C1**：生产 GoalSelector **实现**（替换 `reference_select`，接 `transfer_engine` + `GoalState` 持久化）产出后，重跑本边界审查（具体实现算法尚未冻结）。设计文档已 PASS，实现阶段需单独 re-gate。
- **C2**：KG ratify / D 产物定稿时，将过时 D3（`{TP, Misconception}`）与 v3.1 授权边界（`{TP}` only）对齐（见 F4）。
- **C3**：保持 [LOCKED GAP] 纪律——未获显式 re-gate 前，不得跨越进入 GoalSelector Runtime 实现（Phase 1.3.3-B）。

---

## 8. Prohibitions Honored

❌ 未修改 schema　❌ 未修改 Runtime　❌ 未实现 GoalSelector　❌ 未 commit

---

*本审查由 Checkpoint Owner A 产出，未 commit。Verdict = PASS（设计文档 + 冻结契约面均合规；含 D3 文档对齐条件）。*
