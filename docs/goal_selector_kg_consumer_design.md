# GoalSelector KG 消费边界设计（KG Consumer Boundary Design）

> 角色：agent d —— **KG Consumer Boundary Architect**
> 阶段：GoalSelector Design（协议设计，不实现）
> 前置：已 ratify 的 **KG Protocol v3.1**（version 3.1.0）
> 边界（已遵守）：❌ 未改 v3.1 schema　❌ 未新增 node/edge　❌ 未做 mapping　❌ 未迁移数据　❌ 未写 GoalSelector code

---

## 0. Gate 状态（延续 v3.1 ratification 后）

| Gate | 状态 |
|---|---|
| KG Evidence Review | PASS |
| Semantic Reconciliation (D-1) | PASS ✅ |
| v3 Draft | REJECTED（已退役） |
| v3.1 Ratified | **3.1.0（RATIFIED）** |
| Word-TP Mapping Pilot | PILOT DONE（10 条示例，未批量迁移） |
| GoalSelector Design | **IN PROGRESS（本设计）** → 等待 review |

> 关系不等式（来自 v3.1 §3，本设计不再重复论证，仅据其落地消费边界）：**`KG ⊃ GoalSelector`**。统一图谱单一存储，按 consumer 裁剪读取。

---

## 1. 四问回答（基于 v3.1 + 冻结 Goal Contract 的事实）

### Q1 — GoalSelector 是否只消费 TP？

**是。GoalSelector 的最小 KG 读取面 = `{TP}` 节点。**

依据 `contracts.py` 的 `KGReadable(Protocol)`，GoalSelector 对 KG 的全部只读方法均为 **以 `tp_id` 为参数** 的 TP 层读取：

```python
class KGReadable(Protocol):
    def get_prerequisites(self, tp_id: str) -> List[str]: ...
    def get_transfer_targets(self, tp_id: str) -> List[dict]: ...
    def get_exam_weight(self, tp_id: str) -> Dict[str, float]: ...
    def get_unlocks(self, tp_id: str) -> List[str]: ...
    def get_generated_edges(self) -> List[dict]: ...
```

- 所有带参方法（`get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_unlocks`）的输入都是 `tp_id`，返回的是 TP 之间的拓扑/权重信息。
- `get_generated_edges()` 虽无参，但返回结构是 `{"tp", "requires", "confidence"}` 的 AI 生成 **TP→TP prerequisite 边** 溯源表（见 §4），仍属 TP 层。
- GoalSelector **不调用** 任何以 `word_id` / `bug_id` / `cluster_id` 为参的读取。v3.1 的 `Word` / `Cluster` / `ConfusionPair` / `Bug` / `Collocation` / `Context` 节点及 `family` / `confusionWith` / `triggers` / `causes` / `related_bugs` / `collocatesWith` 边，**不在 GoalSelector 的 KG 读取面内**。

### Q2 — GoalSelector 是否需要读取 Bug？

**否。GoalSelector 不直接读 KG 的 `Bug` 节点，也不读 `causes` / `related_bugs` 边。**

- `Bug` 节点 + `causes`(Bug→TP) + `related_bugs`(Bug→Bug) + `triggers`(Word→TP) 服务于 **Diagnostic Coach / Explanation Generator / Knowledge Reasoning**（v3.1 §2、§3 明确）。
- GoalSelector 的「错误」信号来自 **`StudentState.misconceptions`**，而该字段是 **Runtime 序列化后的学生态 dict**，不是 KG 节点：
  - `StudentState.from_profile()` 从 `Runtime.summarize()` 取出 `misconceptions`（每条含 `bug_id` / `name` / `confidence` / `tp_ids`）。
  - `score_candidate()` 中的 `_misconception_alignment(state, tp)` 只检查 `state.misconceptions[].tp_ids` 是否命中候选 `tp`，取最高 `confidence`。**全程不触及 KG 的 Bug/causes。**
- 因此 Bug 经「`bug_library`(canonical) → `Misconception`(student state，按 bug_id 累积) → `Runtime.summarize()` → `StudentState.misconceptions`」这条 **Runtime 通道**流入 GoalSelector，而非经 KG 通道。这正是 v3.1 §1.2「两者都引用 `bug_id`，但自身不是 KG 实体」在消费侧的落地。

### Q3 — prerequisite / transfer / exam_weight 的消费方式？

均经 `KGReadable` 以 `tp_id` 为参数读取，在 `score_candidate()` 的 5 维信号中各自映射到一维：

| KG 读方法 | 映射信号（ScoreBreakdown 字段） | 消费逻辑（contracts.py 事实） | AI 边折扣 |
|---|---|---|---|
| `get_prerequisites(tp)` | `prereq_readiness` (`s_pr`, w=0.20) | `1 - max(mastery of unmet requires)`；越「可立即攻克」越高；无前置阻塞→1.0 | 若 `tp→p` 命中 AI 生成 prerequisite 边，`readiness *= min(ai_confs)`（epistemic discount） |
| `get_transfer_targets(tp)` | `transfer_potential` (`s_tr`, w=0.15) | 优先用 `state.transfer[tp]`（实时迁移引擎）；否则回退 KG 静态 `transfer` 边 `weight` | 回退路径对 AI 边 `*= confidence` |
| `get_exam_weight(tp)` | `exam_weight` (`s_ew`, w=0.20) | 各题型权重之和 / `EXAM_WEIGHT_NORM`(2.0) 归一化 | 不适用（exam_usage 为专家边） |
| `get_unlocks(tp)` | （拓扑投影，间接用） | 与 `prerequisite` 反向同源，不另存（v3.1 删 `unlock` 边）；`get_unlocks` 为只读投影 | — |
| `get_generated_edges()` | （溯源表，供上述折扣） | 构建 `{(tp, requires): confidence}` 表，供 `prereq` / `transfer` 信号折扣 | 仅 AI 边入表（conf=0.6），专家边默认 1.0 |

> 三信号 + `root_cause_signal`(w=0.35, 来自 StudentState.weakness_ranking) + `misconception_alignment`(w=0.10, 来自 StudentState.misconceptions) 共同构成 5 维 `ScoreBreakdown`，权重和 = 1.0（`DEFAULT_WEIGHTS`）。

### Q4 — 哪些 KG 节点属于 serving layer（不进入 selector）？

**Serving layer（服务于 Diagnostic Coach / Vocabulary Trainer / Explanation Generator）的节点与边：**

| 层 | 节点 | 边 | 主消费者 |
|---|---|---|---|
| **Selection layer（GoalSelector 读取面）** | `TP`（仅此一个） | `prerequisite` / `transfer` / `exam_weight`(字段) / `generated_edges`(读投影) | GoalSelector |
| **Serving layer（不进 selector）** | `Word` / `Cluster` / `ConfusionPair` / `Bug` / `Collocation` / `Context` | `family` / `confusionWith` / `triggers` / `causes` / `related_bugs` / `collocatesWith` | Diagnostic Coach / Vocabulary Trainer / Explanation Generator / Knowledge Reasoning |

**关键原则**：serving layer 的节点并非「无用」，而是「由其它消费者消费」。统一图谱的价值在于 **单一存储 + 按 consumer 裁剪读取**（v3.1 §3 末尾）。GoalSelector 只读 TP 层，不等于图谱只存 TP——这是 `KG ⊃ GoalSelector` 不等式的设计意图。

---

## 2. KG Consumer Surface 精确定义

GoalSelector 对 KG 的**完整、且唯一**消费面（闭合集，不开放任何其它读取）：

```
KG Consumer Surface (GoalSelector) =
  ┌─ Node:  { TP }
  └─ Read methods (via KGReadable):
       1. get_prerequisites(tp_id)   -> List[tp_id]
       2. get_transfer_targets(tp_id)-> List[{"tp","weight"}]
       3. get_exam_weight(tp_id)     -> Dict[exam_type, float]
       4. get_unlocks(tp_id)         -> List[tp_id]   (prerequisite 反向投影)
       5. get_generated_edges()      -> List[{"tp","requires","confidence"}]  (AI 边溯源)
```

- **闭合性**：上述 5 方法即 GoalSelector 对 KG 的全部知识入口；新增任何 `word` / `bug` 类读取都越界，需回到 v3.1 重新评审。
- **只读性**：`KGReadable` 中无任何写回方法；GoalSelector 只产出 `GoalState`（见 §3），不反向污染认知层（contracts.py 冻结边界 #5）。

---

## 3. 数据边界（StudentState + KGReadable → GoalSelector → GoalDecision）

### 3.1 数据流图

```
┌─────────────────────────────┐         ┌──────────────────────────────┐
│  Runtime (core.runtime)     │         │  Unified KG (v3.1, RATIFIED) │
│  summarize()                │         │  - TP nodes (40)             │
│  ├─ weakness_ranking        │         │  - prerequisite / transfer   │
│  ├─ root_cause_tp           │         │  - exam_usage                │
│  └─ misconceptions (by_bug) │         │  - generated_edges (AI conf) │
└──────────────┬──────────────┘         └───────────────┬──────────────┘
               │ StudentState.from_profile()             │ KGReadable (read-only)
               ▼                                          ▼
      ┌─────────────────┐                      ┌──────────────────────┐
      │  StudentState   │                      │   KGReadable (TP 层) │
      │  mastery        │                      │   get_prerequisites  │
      │  root_cause_tp  │                      │   get_transfer_targets
      │  weakness_rank  │                      │   get_exam_weight    │
      │  misconceptions │                      │   get_unlocks        │
      │  transfer       │                      │   get_generated_edges│
      └────────┬────────┘                      └──────────┬───────────┘
               │                                          │
               └──────────────┬───────────────────────────┘
                              ▼
                    ┌─────────────────────┐
                    │   GoalSelector       │  select(state, kg) -> Optional[GoalDecision]
                    │   (Protocol, 只读)   │
                    │   - candidate_pool   │
                    │   - score_candidate  │
                    │     (5 维信号)       │
                    │   - reference_select │
                    └──────────┬───────────┘
                               ▼
                    ┌─────────────────────┐
                    │   GoalDecision       │  （前额叶决策，非「下一题」）
                    │   target_skill      │
                    │   knowledge_path    │
                    │   reason[top-2]     │
                    │   confidence        │
                    │   confidence_detail │  (knowledge/diagnosis/action)
                    │   horizon           │
                    │   goal_type         │
                    │   expected_impact   │
                    │   score_breakdown   │
                    │   weights_used      │
                    │   intervention_plan │ (1.3.3 不填充)
                    └─────────────────────┘
```

### 3.2 边界契约要点

**输入侧（只读，两个独立源）：**

| 输入 | 来源 | 是否来自 KG | GoalSelector 使用 |
|---|---|---|---|
| `StudentState` | Runtime.summarize()（经 from_profile 构造） | ❌ 来自 Runtime/student-model | mastery / root_cause_tp / weakness_ranking / misconceptions / transfer |
| `KGReadable` | Unified KG（v3.1） | ✅ TP 层只读 | 5 个 KGReadable 方法 |

- 两个输入**正交**：StudentState 承载「学生态」（动态、逐人累积），KGReadable 承载「规范知识」（静态、canonical）。GoalSelector 不把两者混淆，也不会因读 StudentState 而污染 KG。
- `misconceptions` 虽「引用 `bug_id`」，但 GoalSelector 只消费其 `tp_ids` 投影（§1 Q2），不解析 Bug 语义。

**输出侧（单一契约）：**

- `GoalDecision.target_skill` = 一个 `tp_id`（selection layer 的产物，必落在 TP 层）。
- `knowledge_path` = 经 `get_prerequisites` 递归收集的 TP 依赖链（**仅认知拓扑**，不含教学法顺序；顺序属 `intervention_plan`，1.3.3 不填充）。
- `confidence_detail` 三概念中，**`knowledge_confidence` 直接反映 KG 边可信度**（命中 AI 生成 prerequisite 边越多、折扣越大，此值越低 → 标记待人工校验）；`diagnosis_confidence` 反映 Runtime 诊断可信度；`action_confidence` = 原单一 confidence（`coverage × strength`）。

---

## 4. Epistemic Discount 在消费侧的处理（明确落地）

v3.1 / `knowledge_graph_meta.json` 约定：AI 生成边 `confidence = 0.6`，专家边 `1.0`。该折扣**只在 GoalSelector 消费端生效**，不写入 KG 节点：

- `_build_ai_conf_map(kg)` 从 `get_generated_edges()` 构建 `{(tp, requires): confidence}` 溯源表，**仅 AI 边入表**，专家边不出现（默认 1.0）。
- 折扣作用点：
  - `_prereq_readiness`：候选 `tp` 的某 `requires` 边若是 AI 边，则 `readiness *= min(ai_confs)`。
  - `_transfer_potential`：回退路径下，KG 静态 `transfer` 边的 `weight *= confidence`。
- **设计含义**：GoalSelector 对 KG 的「读」是诚实的——它读到了 AI 边，但立刻按折扣压低其影响，避免把 AI 补全边误当专家事实（contracts.py 模块 docstring 第 19-20 行）。这要求 `get_generated_edges()` 必须返回 `confidence` 字段供溯源；v3.1 schema 中 `prerequisite` / `transfer` 边需保留 `created_by` / `confidence` 元数据（mapping 阶段由 `knowledge_graph_meta.json` 桥接，本设计不展开）。

---

## 5. Bug / causes 为何不进 GoalSelector surface（定位澄清）

| 资产 | KG 中形态（v3.1） | 谁消费 | GoalSelector 如何间接受益 |
|---|---|---|---|
| `Bug` 节点 | canonical error ontology（bug_library） | Diagnostic Coach / Explanation Generator | 不读；其效应已通过 `StudentState.misconceptions`（Runtime 序列化）流入 |
| `causes` (Bug→TP) | 知识解释边 | Diagnostic Coach / Explanation Generator | 不读；KG 侧的根因归因已在 `Runtime.root_cause_tp` 中实例化后流入 StudentState |
| `related_bugs` (Bug→Bug) | 知识推理边 | Knowledge Reasoning | 不读；属 KG 推理层，与 selection 解耦 |

**结论**：GoalSelector 的「错误感知」完全经 Runtime 通道（StudentState），满足 v3.1 §3「GoalSelector = consumer subset，只读 TP 层」。把 Bug 拉进 selector 会破坏 `KG ⊃ GoalSelector` 不等式，并使 selection layer 与 diagnosis layer 职责耦合——这是 v3 draft 的核心错误之一，本设计明确规避。

---

## 6. Serving layer vs Selection layer 分区总结

```
Unified KG (v3.1, 7 nodes / 8 edges)
├── Selection layer (GoalSelector surface)   ← 只读 TP 层
│     node: TP
│     edges/methods: prerequisite, transfer, exam_weight, get_unlocks, generated_edges
│
└── Serving layer (其它 consumers)            ← 不进 selector
      nodes: Word, Cluster, ConfusionPair, Bug, Collocation, Context
      edges: family, confusionWith, triggers, causes, related_bugs, collocatesWith
      consumers: Diagnostic Coach, Vocabulary Trainer,
                 Explanation Generator, Knowledge Reasoning
```

- **分区是「按 consumer 裁剪读取」而非「拆库」**：单一 Unified KG 存储，GoalSelector 通过 `KGReadable` 只暴露 TP 层；其它消费者通过各自的 reader 暴露完整规范知识。
- 这保留了统一图谱的全部价值（跨层推理、单一真相源），同时把 GoalSelector 的输入面收敛到最小、可审计、可冻结的集合。

---

## 7. 纪律声明（本设计未越界）

- ❌ 未修改 `unified_kg.schema.v3.1.json`（v3.1 ratified）或任何 v2/v3 draft schema
- ❌ 未新增任何 node / edge 到 KG Protocol
- ❌ 未做 Word-TP mapping、未迁移 `knowledge_graph.json` / `word_clusters_extended.json` / `bug_library.json` 任何数据
- ❌ 未修改 `contracts.py`、Runtime、Goal Engine、SRS 任何 `.py` 源码
- ❌ 未写任何 GoalSelector 实现代码（仅协议/边界设计，`reference_select` 作为参考模型被引用以锚定契约）
- ✅ 仅新增本设计文档 `docs/goal_selector_kg_consumer_design.md`

---

## 8. 下一步（等待 review 授权）

1. **Review 本设计** → 确认 GoalSelector 消费面（TP-only + StudentState 通道）与 v3.1 Boundary 一致。
2. 后续若进入 **GoalSelector 实现阶段**，再据本边界 + 冻结 `contracts.py` 落地 `select()`，并接入实时 `transfer_engine` 与 GoalState 持久化（替换 `reference_select`）。
3. 仍遵守全套纪律：不反向污染 KG、不把 Bug 拉入 selection layer、AI 边消费必须走 epistemic discount。
