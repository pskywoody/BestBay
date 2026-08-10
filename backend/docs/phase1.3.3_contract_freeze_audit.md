# Phase 1.3.3 Contract Freeze Audit Report

> **Gate**：Contract Freeze Checkpoint（只读审计，不写任何实现）
> **审计对象**：`src/goal_engine/` 契约层（contracts.py + __init__.py）
> **审计原则**：确认「Contract Lane」冻结正确，再决定是否允许进入 runtime merge
> **日期**：2026-08-11
> **前置状态**：B3 Freeze ✅ PASS；Goal Engine Contract Revision ✅ 接收（上一轮）

---

## 0. 状态重标记（按用户重新划边界）

```
Phase 1.3 Foundation Freeze

KG v2                    ✅ PASS
Memory Foundation        ✅ PASS
Memory Namespace         ✅ PASS
Freeze Gate              ✅ PASS
B3 Review                ✅ PASS

--------------------------------

Phase 1.3.3 Goal Engine  (Contract Lane 已打开)

Contract Layer           ✅ PASS   (本审计报告确认)
Runtime Integration      ❌ 未开始
Selector Implementation  ❌ 未开始
GoalState Persistence    ❌ 未开始
Orchestrator             ❌ 未开始
```

---

## 1. Audit 1 — GoalDecision 是唯一出口

| 检查 | 结果 |
|---|---|
| `class GoalDecision` 全仓定义数 | **1 处** → `src/goal_engine/contracts.py:179` |
| `GoalDecision(...)` 构造点 | **1 处** → `reference_select`（`contracts.py:477`） |
| 是否存在第二份 schema / 平行输出 | **无**（全仓 grep 无重复） |

✅ **PASS** — Goal Engine 只有唯一出口 `GoalDecision`，无第二份契约。

---

## 2. Audit 2 — 不允许反向依赖（只读边界）

| 检查 | 结果 |
|---|---|
| `goal_engine/` 对 `core` / `student_model` / `knowledge_graph` 的 import | **无**（仅 `dataclasses`, `typing`） |
| 外部模块 import `goal_engine`（runtime merge 检测） | **无**（全仓 walk 无命中） |
| `goal_engine` 内写方法调用（`set_*`/`write_*`/`save_*`/`persist`/`update_*`/`append_event`） | **无** |
| `KGReadable` Protocol 声明方法 | 仅读方法（get_prerequisites / get_transfer_targets / get_exam_weight / get_unlocks / get_generated_edges） |

✅ **PASS** — 依赖方向严格单向：`Goal Engine → (KG read / Memory read)`，无反向写回、无 runtime merge。

```
Goal Engine  ──read──▶  KnowledgeGraph(read)
            ──read──▶  Memory(read)
            ──X──✗──▶  StudentModel.write / Memory mutation   (禁止，审计确认未发生)
```

---

## 3. Audit 3 — 不允许提前产生 Intervention

| 检查 | 结果 |
|---|---|
| `intervention_plan` 字段定义 | `Optional[InterventionPlan] = None`（`contracts.py:195`） |
| `intervention_plan` 赋值点 | **唯一**且恒为 `None`（`contracts.py:492`） |
| 是否有任何入口填充 InterventionPlan | **无** |

✅ **PASS** — 在所有入口 `intervention_plan` 恒为 `None`；教学法干预序列被明确推迟到独立 `Teaching Planner`，Goal Engine 不越权决定教学动作。

```
Goal Engine      ──▶  GoalDecision(intervention_plan=None)
Teaching Planner ──▶  InterventionPlan   (后续模块，不在 1.3.3 范围)
```

---

## 4. 支撑检查（import uniqueness / schema snapshot / docs consistency）

### 4.1 Import uniqueness（导入唯一性）
`goal_engine` 是**隔离包**：仅依赖标准库，不依赖任何项目内写能力模块；亦无外部模块反向依赖它。单一事实来源（single source of truth）成立。

### 4.2 Schema snapshot（契约快照，冻结基准）

```python
# 输出契约（唯一出口）
GoalDecision {
    target_skill:        str
    knowledge_path:      list[str]          # KG 前置依赖链（≠ 教学顺序）
    reason:              list[str]          # top-2 信号标签
    confidence:          float              # = confidence_detail.action_confidence
    confidence_detail:   ConfidenceBreakdown  # 必填
    horizon:             str
    goal_type:           str
    expected_impact:     float              # 未校准代理值
    score_breakdown:     ScoreBreakdown      # 必填
    weights_used:        dict[str,float]    # 依据自描述
    intervention_plan:   InterventionPlan|None  # 恒为 None
}

# Confidence 三概念拆分（必填）
ConfidenceBreakdown {
    knowledge_confidence:  float   # KG 边 provenance / epistemic discount
    diagnosis_confidence: float   # Memory inference 可信度
    action_confidence:    float   # scoring model 证据覆盖×强度
}
```

### 4.3 Docs consistency（文档一致性）
- `phase1.3.3_goal_engine_contract.md` 覆盖 `GoalDecision` 全部 **11** 字段 ✅
- 覆盖 `ConfidenceBreakdown` 全部 **3** 字段 ✅
- 代码与文档字段一一对应，无遗漏 ✅

---

## 5. Contract diff review（自上次 freeze 以来的修订摘要）

| 项 | 修订前 | 修订后 |
|---|---|---|
| Confidence | 单一 `confidence`（语义污染） | `ConfidenceBreakdown{knowledge, diagnosis, action}` 三概念拆分 |
| `ScoreBreakdown.confidence` | 与 `GoalDecision.confidence` 重名 | 重命名为 `action_confidence` |
| `score_breakdown` | `Optional`（可能缺失） | **必填** |
| `confidence_detail` | 不存在 | **必填**，承载三概念 |
| `repair_path` | 暗示「会修复学生」 | 更名 `knowledge_path`（仅 KG 依赖拓扑） |
| `intervention_plan` | 不存在 | 新增 `Optional`，**恒为 None**（边界声明） |
| `weights_used` | 不存在 | 新增（依据自描述） |

> 以上修订**只动契约层**，未写引擎、未接 Runtime/Orchestrator/UI、未改 KG schema —— 与 Freeze Gate 冻结契约无冲突。

---

## 6. 结论

```
VERDICT:  PASS ✅  ——  Contract Lane 冻结正确，可形成 checkpoint
```

- 三项用户指定审计（唯一出口 / 无反向依赖 / 无提前 Intervention）**全部 PASS**；
- 支撑检查（import 唯一性 / schema 快照 / 文档一致性）**全部 PASS**；
- Freeze Gate 仍 **5/5 passed**（无回归）。

**但：本审计明确反对现在 merge 到 runtime。**

```
当前禁止（与用户指令一致）：
  ❌ GoalSelector 生产实现
  ❌ scoring engine
  ❌ Runtime hook
  ❌ Orchestrator 接入
  ❌ GoalState persistence
  ❌ agent loop
  ❌ 修改 KG schema
```

**下一步（须经 checkpoint 后方可开始）**：
```
Phase 1.3.3-B  GoalSelector Implementation
```
仅在「形成 checkpoint」之后启动。

---

## 7. Checkpoint 建议（待用户授权）

形成两个 checkpoint（概念，非本审计产物）：

```
(已有)  4e7771b   Phase 1.3.1 Memory Foundation
  +
(待建)  <new>     Phase 1.3.3 Goal Contract Revision
```

> 本审计**不执行 commit**——按会话约定「冻结收口后暂不提交」，形成 checkpoint 提交需用户显式授权。
