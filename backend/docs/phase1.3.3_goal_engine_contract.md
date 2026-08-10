# Phase 1.3.3 Goal Engine — Contract Design

> 本文件只定义契约（schema / interface / scoring model），**不实现运行时引擎、不接 UI**。
> 实现在 Phase 1.3.3 后续步骤，集成（Runtime / Orchestrator）在 Phase 1.3.4。
> 所有下游输入均来自已冻结契约（见 `tests/test_phase13_freeze.py`）。
>
> **修订状态**：已根据 Phase 1.3.3 Contract Review Gate（`NEED REVISION`）完成契约修订——
> 引入 `ConfidenceBreakdown` 三概念拆分、`repair_path` 更名为 `knowledge_path` 并新增
> `intervention_plan`、`score_breakdown` 与 `confidence_detail` 改为必填、新增 `weights_used`。
> 修订只动契约层（`contracts.py` + 本文档），未写引擎、未接 Runtime/Orchestrator/UI、未改 KG schema。

## 1. 目标定位

把系统从「学生哪里错？」（诊断）升级为「下一步最值得优化什么？」（决策）。
Goal Engine 是 Cognitive OS 的**前额叶（prefrontal cortex）**，不是 scheduler。

- ❌ 不要输出「下一题是什么」
- ✅ 输出 `GoalDecision { target_skill, knowledge_path, reason[], confidence_detail, score_breakdown, weights_used, ... }`

## 2. 输入（来自已冻结契约）

- **CognitiveProfile**（`Runtime.summarize()`，Freeze Gate #3）：
  - `mastery: dict[tp_id -> float]`
  - `root_cause_tp: str | None`（weakness_ranking[0]）
  - `weakness_ranking: list[{tp_id, blame}]`
  - `misconceptions: list[{bug_id, name, confidence, tp_ids}]`
- **Knowledge Graph**（下游只读，Freeze Gate #5）：
  - `requires` / `get_prerequisites(tp)`
  - `transfer_targets: list[{tp, weight}]`
  - `exam_usage: dict[section -> weight]`
  - `get_generated_edges()` → AI 生成边（`confidence=0.6`）；专家边权重 1.0，AI 边权重 ×confidence
- **可选**：`transfer_engine` 输出 `transfer: dict[tp_id -> float]`（迁移潜力）

## 3. GoalDecision schema（输出契约）

```python
GoalDecision {
  target_skill:        str                  # 下一步要优化的 tp_id
  knowledge_path:      list[str]            # KG 前置依赖链（含 target，最底层前置在前）；认知依赖，不可违背
  reason:              list[str]            # 可解释性标签 top-2: root_cause | prerequisite | exam_weight | transfer | misconception
  confidence:          float                # 便捷标量 = confidence_detail.action_confidence（向后兼容）
  confidence_detail:   ConfidenceBreakdown  # 必填：knowledge/diagnosis/action 三概念拆分（见 §3.1）
  horizon:             "short_term" | "mid_term" | "long_term"
  goal_type:           "remediation" | "reinforcement" | "advancement"
  expected_impact:     float                # 估算掌握度收益*代理值*（未校准；校准钩子留待后续）
  score_breakdown:     ScoreBreakdown       # 必填：5 维信号明细，使决策自解释
  weights_used:        dict[str,float]      # 排序所用权重（依据自描述；"为什么这样排"）
  intervention_plan:   InterventionPlan | None  # 教学法干预序列；1.3.3 仅定义、不填充（≠ knowledge_path）
}
```

### 3.1 ConfidenceBreakdown（三概念拆分，关键）

单一 `confidence` 会把三类正交语义压成一个标量，导致 1.3.4 Orchestrator 无法解释。
拆分为相互独立、可分别驱动行为的三个量：

```python
ConfidenceBreakdown {
  knowledge_confidence:  float   # 知识可信度：所用 KG 边中专家边占比 / (1 - epistemic discount 暴露度)
                                #   AI 生成边越多、折扣越大 → 越低 → Orchestrator 应标记待人工校验
  diagnosis_confidence: float   # 诊断可信度：root_cause/weakness_ranking 与 misconception 判定可靠度
                                #   误诊风险高 → 越低 → 应先采集更多数据，而非直接干预
  action_confidence:    float   # 行动可信度：本次 selection 的证据覆盖×强度 = 原单一 confidence
}
```

> `knowledge_confidence` 直接复用既有 `get_generated_edges()` 的 provenance，**无需修改 KG schema**。

### 3.2 knowledge_path ≠ intervention_plan

- `knowledge_path`：**认知依赖拓扑**（哪些前置必须先掌握）——由 `get_prerequisites` 递归得到，不可违背。
- `intervention_plan`：**教学法干预序列**（练习/上课的编排顺序）——正交关切，当前 Phase 1.3.3 仅定义契约、置 `None`，
  真实填充由后续 pedagogical 模块负责。Goal Engine 只产出 `knowledge_path`，不负责编排练习顺序。

## 4. GoalSelector interface（契约）

```python
class GoalSelector(Protocol):
    def select(self, state: StudentState, kg: KnowledgeGraph) -> GoalDecision: ...
```

- 对 `kg` 与 `LearningMemory` **只读**（Freeze Gate #5）。
- 只写 `GoalState`，不反向污染认知层。

## 5. Goal scoring model（参考公式）

对每个候选目标技能 T（来自 weakness_ranking 及其未达标前置 + misconception 关联技能）：

```
score(T) =
    w_rc * root_cause_signal(T)        # blame[T] 归一化；T 是根因或在其路径上则高
  + w_pr * prereq_readiness(T)         # 1 - max(mastery of unmet requires)；越「可立即攻克」越高
  + w_ew * exam_weight(T)              # exam_usage 权重之和（题型相关度）
  + w_tr * transfer_potential(T)       # 从 T 可达的最大 transfer_target 权重（AI 边打折）
  + w_mc * misconception_alignment(T)  # T 的 tp_ids 命中高置信 misconception 则高
```

参考默认权重（可调）：`w_rc=0.35, w_pr=0.20, w_ew=0.20, w_tr=0.15, w_mc=0.10`。

**Epistemic discount（关键）**：任何源自 AI 生成边（`knowledge_graph_meta.json`）的信号，乘以其 `confidence`（0.6）；专家边用权重 1.0。这样 Goal Engine 不会把 AI 补全边误当专家事实。

`confidence = clamp(coverage * strength)`（即 `ConfidenceBreakdown.action_confidence`）：
- `coverage` = 5 个信号中非零（>0.05）的比例
- `strength` = `min(1.0, score)`

> 注意：`confidence` 现在只是三概念拆分中的 **action** 分量。诊断可信度（`diagnosis_confidence`）
> 来自 misconception 判定，知识可信度（`knowledge_confidence`）来自 KG 边 provenance（epistemic discount），
> 三者由 `confidence_detail` 一并给出，供 Orchestrator 分别决策。

`horizon`：target mastery < 0.6 → `remediation`；0.6–0.8 → `reinforcement`；> 0.8 且 transfer 潜力高 → `advancement`。
`reason` 取贡献权重最高的前 2 个信号标签。
`knowledge_path` 由 `kg.get_prerequisites` 递归展开（深度优先、基础前置在前），**仅表达认知依赖**，不含教学顺序。

## 6. 可解释性

每个 `GoalDecision` 携带：
- `reason[]` —— top-2 贡献信号标签（人读摘要）
- `score_breakdown`（必填）—— 5 维信号明细（机器可解释）
- `confidence_detail`（必填）—— knowledge/diagnosis/action 三概念可信度
- `weights_used` —— 排序所用权重（"依据是什么"）

便于 UI / Orchestrator 分别展示「为什么选这个目标 / 为什么现在 / 有多可信 / 依据是什么」。

## 7. 不在本契约范围内

- ❌ UI 接线
- ❌ 与 Runtime / Orchestrator 的实时集成（Phase 1.3.4）
- ❌ GoalState 持久化（定义为下一层）
- ❌ 生产级 `select()` 集成（transfer_engine / misconception 实时信号）——由 Phase 1.3.3 实现替换参考函数
