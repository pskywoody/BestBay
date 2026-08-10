# Misconception Confidence Contract（Phase 1.3.3-pre）

> 本契约锁定「错误模式置信度」的唯一 canonical 来源，防止 Goal Engine 实现阶段
> 误把瞬时检测产物当成持久化的错误模式事实来源。
> 对应冻结 Gate 的「Raw Memory 单源 / Memory namespace」边界延伸。
> **不修改任一公式**（非重构），仅以契约 + 测试固化既有正确设计。

## 1. 唯一 canonical confidence 来源（持久化、决策用）

- **位置**：`student_model/misconception.py` → `Misconception.confidence`
- **公式**：`confidence = 1 - 0.5 ** frequency`
- **语义**：跨历史**复现稳定性**（cumulative recurrence stability）。频率越高，说明该错误模式越稳固。
- **生命周期**：**持久化**。由 `MisconceptionMemory.record()` 累加；随 `StudentModel` 一起 JSON 落盘；经 `Runtime.summarize()` 暴露给下游。
- **消费者（唯一合法）**：
  - `learning_policy/engine.py`：`decide_policy` 只读 `student_model.misconception_memory.top_issue()`（frequency≥5 & confidence≥0.9 → `misconception_repair`）。
  - `goal_engine/contracts.py`：`_misconception_alignment` 只读 `StudentState.misconceptions[*].confidence`（来自 `Runtime.summarize()`）。
  - `Runtime.summarize()` 的 `misconceptions` 字段（CognitiveProfile 契约）。

## 2. 瞬时检测信号（非 canonical，严格受限）

- **位置**：`core/misconception.py` → `DetectedMisconception.confidence`
- **公式**：`confidence = decayed / (decayed + 1.5)`，其中 `decayed = Σ e^(-days/30)`（30 天半衰期）
- **语义**：证据**新鲜度**加权强度（recency-weighted evidence intensity）。反映「近期错得有多凶」。
- **生命周期**：**瞬时**。每次 `LearningMemory.analyze()` 重新计算，绝不持久化。
- **唯一合法消费者**：`core/memory_projection.LearningMemory.get_top_misconceptions()`（即时诊断视图）。
- **禁止项**：
  - 不进入 `Runtime.summarize()`；
  - 不被 `learning_policy` / `Goal Engine` 消费；
  - 不被任何持久化路径写入（repository 只序列化 `student_model` 的 `Misconception`）。

## 3. 二者关系：正交，非冲突

| 维度 | Formula A (`core`) | Formula B (`student_model`) |
|------|--------------------|-----------------------------|
| 时间维度 | 有（30 天半衰期衰减） | 无（纯计数） |
| 语义 | 新鲜度 / 近期强度 | 复现稳定性 |
| 持久化 | 否（瞬时重算） | 是 |
| 谁消费 | 诊断即时视图 | Policy + Goal Engine + summarize |
| 典型问题 | 「现在哪错得最凶？」 | 「哪个是最稳固的错误模式？」 |

二者**可以给出不同的 top misconception**，这是**预期行为**，不是 bug。
- Formula A 偏重近期强烈错误信号；
- Formula B 偏重跨历史稳定复现模式。

**不得**为「统一」而删除任一层；Goal Engine 实现者只许消费 Formula B。

## 4. 消费者边界（锁死）

```
diagnostic  → LearningMemory.get_top_misconceptions()  → DetectedMisconception (A, 瞬时)
policy      → student_model.misconception_memory       → Misconception (B, 持久)
goal_engine → StudentState.misconceptions (via summarize) → Misconception (B, 持久)
```

`core/misconception.py` 的模块 docstring 已声明同一边界（见其顶部「架构卫生约定」），
本契约将其提升为可执行的测试锁（`tests/test_misconception_confidence_contract.py`）。

## 5. 锁死测试

`tests/test_misconception_confidence_contract.py`：

- **T1** Formula-B `confidence` 严格等于 `1 - 0.5 ** frequency`（精确浮点相等）。
- **T2** `Runtime.summarize()` 只暴露 Formula-B：字段含 `frequency`、无 `evidence_count`。
- **T3** `get_top_misconceptions()` 返回 `DetectedMisconception`（带 `evidence_count`）；
  持久化层（`repository`）只存 Formula-B（`confidence == 1 - 0.5 ** freq`）。
- **T4** Goal Engine `_misconception_alignment` 经 `StudentState.from_profile()` 桥接，
  从 `misconceptions[*].confidence` 读 Formula-B 值。
- **T5** Formula A 与 Formula B 对 top 的判定可不同 → 正交性回归保护（防误删层）。

## 6. 与本冻结体系的关系

- 本 checkpoint 是冻结审计遗留 Risk #2（Misconception 双公式）的正式结案动作。
- 结论：**非语义冲突，是双层正交设计**；Risk #2 不是 Freeze blocker，仅需本契约 + 测试固化。
- 下一步（Goal Engine 实现）：必须消费 Formula B；禁止 `import core.misconception.DetectedMisconception`
  作为决策输入。
