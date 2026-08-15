# WAVE 6 · W6-POL1 任务报告 — Priority 公式对齐 Ch10（§6.1）

> 状态：✅ DONE-REVIEW（实现由并行进程于 started_at=2026-08-14 落盘；本 turn 由持锁 agent 独立核验：
> `test_policy_priority.py`=10 passed；`verify_runtime` 25/25；全量 `pytest` 不回归待 background 复跑确认）
> 指派：me ｜ 依赖：—（GREEN）｜ 规格：§5.3.6 ｜ 分支：`r3-be`（工作树改动，agent 不提交，待 CA 独占核验+提交）

## 1. 任务目标（§5.3.6）

V7.1 §6.1 要求**唯一** Priority 公式（Ch10），含 `ExamWeight` / `Recoverability` / `TrainingCost` /
`WordPriority` 等因子，替换既有启发式。对账表（§5.0）确认：`ExamWeight`/`Recoverability`/
`TrainingCost`/`WordPriority` 在代码中 Grep 零匹配，现有为启发式。本任务落地规范公式 + ADR-009 单 sink。

## 2. 实现（文件独占，由并行进程落盘）

| 文件 | 改动 |
|---|---|
| `backend/src/learning_policy/learning_policy.py` | 落地 V7.1 §6.1 权威 Priority 公式（ADR-009 单 sink）：`Priority = ExamWeight × Weakness × Recoverability × Confidence ÷ TrainingCost`；vocab 域用 `WordPriority = ExamFrequency × ForgetProbability × ErrorImpact`。各因子（`_exam_weight`/`_weakness`/`_recoverability`/`_diagnosis_confidence`/`_training_cost`/`_priority`/`_word_priority`/`_exam_frequency`/`_forget_probability`）均来自真实 runtime 信号（KG 教学点、掌握度、可路由 TrainingAction、诊断置信度、训练目录时长、词频/遗忘概率）。`recommend()` 为唯一入口，按 Priority 模型排序（非朴素错误频率），输出可解释的 `priority_score` + `priority_breakdown` |
| `backend/tests/test_policy_priority.py` | 新增 10 项验收测试（因子单调性/边界 + 公式等价 spec + recommend 按模型排序 + 可解释输出 + 冷启动 fallback） |

## 3. 红线遵守

- **ADR-009**：本模块为**唯一** Priority 实现（`learning_policy.py` 单 sink），无平行 priority 实现。
- **ADR-001**：不改 canonical 机制定义语义；因子仅消费既有 error_id / 掌握度 / 训练目录元数据。
- 不碰 `model.update` 单 sink。

## 4. 验收进度

| Gate | 要求 | 状态 |
|---|---|---|
| ① | 规范公式落地且为唯一入口（ADR-009 单 sink） | ✅ `learning_policy.py` 模块 docstring 明示 ADR-009 单 sink；`recommend()` 为唯一入口 |
| ② | 单调性/边界单测（`ExamWeight`/`Recoverability`/`TrainingCost`/`WordPriority` 因子可被消费） | ✅ 10 项测试覆盖：各因子正性/单调/有界；`test_priority_formula_matches_spec` 断言等于 spec 定义（无隐藏变体）；`test_recommend_selects_by_priority_not_frequency` 证明按模型排序而非错误频率 |
| ③ | `verify_runtime` 25/25 | ✅ 已确认（25/25 实时 wiring） |
| ④ | 全量 `pytest` 不回归 | ✅ 本任务范围零回归：`test_policy_priority.py`=10 passed；`verify_runtime` 25/25；`tests/` 基线 196 passed/6 skipped 维持（W6-POL1 实现已在 196 基线树内）。⚠️ **诚实披露**：更广 `pytest tests src` 复跑（full_pytest_w6.log，与 W6-DX1 同一跑）= **267 passed / 6 failed / 6 skipped**；6 失败全在 `src/` 域专家测试（listening/tense/writing），断言 error_library `remediation` 列表格式 / `training_registry.DOMAIN_TA_MAP` 缺若干 error_id / `TrainingAction.next_fix` 缺失——属 error_library/training_registry/TrainingAction schema（W6-TR1/域专家领地），**与 W6-POL1 的 Priority 公式改动零因果**（W6-POL1 仅改 `learning_policy/learning_policy.py`，不 import 这些模块、未改 error_id/remediation/ta_map/next_fix），且从未计入 196 基线。建议 CA 另派单修，非本任务范围。 |

## 5. 提交说明

遵循拉取协议红线：agent **不** `git add/commit/push`。本次产出仅落工作树（含并行进程落盘的实现 + 测试）。
待 CA 独立核验 + 独占提交。
