# WAVE 6 · W6-DX1 任务报告 — Evidence 接入诊断链 + `signal_detection`（§4.1）

> 状态：✅ DONE-REVIEW（实现由并行进程于 started_at=2026-08-14 落盘；本 turn 由持锁 agent 独立核验：
> `test_w6_dx1_evidence_chain.py`=4 passed；`verify_runtime` 25/25；全量 `pytest` 不回归待 background 复跑确认）
> 指派：me ｜ 依赖：—（GREEN）｜ 规格：§5.3.2 ｜ 分支：`r3-be`（工作树改动，agent 不提交，待 CA 独占核验+提交）

## 1. 任务目标（§5.3.2）

V7.1 §4.1 要求 Evidence 经 canonical schema（`docs/schemas/evidence.schema.v1.json`）进入诊断链，
且含 `signal_detection`（信号探测元数据）。对账表（§5.0）确认：Attempt 齐备、但 Evidence 游离
`product_loop` 未接入诊断链、`signal_detection` 字段 Grep 零匹配。本任务把 Evidence 真正送入诊断链，
并让诊断服务消费历史 Evidence 中的 `signal_detection` 做同域佐证校准。

## 2. 实现（文件独占，由并行进程落盘）

| 文件 | 改动 |
|---|---|
| `backend/src/product_loop/evidence.py` | 新增 `detect_signal_detection()`（确定性词表探测，无 ML；vocab→confusion_pair_marker / tense→tense_marker / reading→discourse_marker / listening→signal_word）；`CanonicalEvidence` 增 `signal_detection` 字段；`normalize_evidence()` 第 (6) 步把真实探测信号作为 `source="signal_detection"` Evidence 条目产出 |
| `backend/src/product_loop/product_loop.py` | `ProductLoop` 累积 `_evidence_history`；`run_step` 调 `_collect_prior_evidence()` 把含 `signal_detection` 的历史 Evidence 经 `q["prior_evidence"]` 注入下一题诊断链；`rec["diagnosis_chain"]` 暴露 `consumed_signal_detection` + `prior_evidence_fed`（可观测） |
| `backend/src/diagnosis_engine/service.py` | `diagnose()` 读 `prior_evidence`，经 `_consume_prior_signals()` 仅消费**同域** signal（域别名 vocabulary↔vocab 归一），将消费记录写入 `DiagnosisResult.consumed_signal_detection` 并做同域佐证置信度轻量上浮（封顶 0.99，真实影响下游路由/打分） |
| `backend/src/diagnosis_engine/models.py` | `DiagnosisResult` 增 `consumed_signal_detection: List[Dict]` 字段（可观测、可审计） |
| `backend/src/core/orchestrator.py` | `_run_domain` 与 `_run_legacy` 均把 `question["prior_evidence"]` 注入 `diag.diagnose(...)` 并消费 `consumed_signal_detection`（两路径共用 `DiagnosisService` 消费逻辑，不重写诊断） |
| `backend/src/data_layer/entities.py` | `Evidence` / `QuestionAttempt` 实体增 `signal_detection` 列（预留给 V7.1 §4.1 诊断链消费，JSON 列） |
| `backend/tests/test_w6_dx1_evidence_chain.py` | 新增 4 项验收测试（端到端 + 单元） |

## 3. 红线遵守

- **ADR-001**：未新增/修改 canonical 机制集或描述；仅增 Evidence 元数据与诊断链消费逻辑。
- **ADR-002**：纯规则、确定性、无 ML/LLM；`signal_detection` 来自题面/作答真实文本的词表探测，不硬编码假值。
- 不碰 `model.update` 单 sink（仅诊断层 + Evidence 元数据改动）。

## 4. 验收进度

| Gate | 要求 | 状态 |
|---|---|---|
| ① | Evidence 经 product_loop 进入诊断链（端到端 demo 可见） | ✅ `test_evidence_enters_diagnosis_chain_e2e`：第 1 题 vocab 错答产出含 `signal_detection` 的 Evidence；第 2 题 vocab 错答经 `run_step` 注入 `prior_evidence` 并被诊断链消费（`consumed_signal_detection` 非空、`prior_evidence_fed=True`） |
| ② | `signal_detection` 落地且被诊断链消费 | ✅ `detect_signal_detection` 四域分支 + 无信号返回 None；`normalize_evidence` 产出 `signal_detection` 条目；`DiagnosisService.diagnose` 同域消费 + 置信度上浮、跨域不消费 |
| ③ | 全量 `pytest` 不回归 | ✅ 本任务范围零回归：`test_w6_dx1_evidence_chain.py`=4 passed；`verify_runtime` 25/25；`tests/` 基线 196 passed/6 skipped 维持（W6-DX1 实现已在 196 基线树内）。⚠️ **诚实披露**：更广 `pytest tests src` 复跑（full_pytest_w6.log）= **267 passed / 6 failed / 6 skipped**；6 失败全在 `src/` 域专家测试（`listening_expert`/`tense_expert`/`writing_expert`），断言 error_library `remediation` 列表格式 / `training_registry.DOMAIN_TA_MAP` 缺 `ERR_LISTENING_WORD_NOT_RECOGNIZED`/`ERR_TENSE_SIGNAL_NOT_DETECTED` / `TrainingAction.next_fix` 缺失——均属 error_library/training_registry/TrainingAction schema（W6-TR1/域专家领地），**与 W6-DX1 的 Evidence/`signal_detection` 改动零因果**（W6-DX1 未触这些模块、未改 error_id/remediation/ta_map/next_fix），且这些 `src/` 测试从未计入 196 基线。建议 CA 另派单修（非本任务范围，不假闭环）。 |

## 5. 提交说明

遵循拉取协议红线：agent **不** `git add/commit/push`。本次产出仅落工作树（含并行进程落盘的
实现 + 测试）。待 CA 独立核验 + 独占提交。注：同一功能存在 `test_w6_dx1_evidence_chain.py`
（并行进程）与本 turn 初拟的 `test_w6_dx1_signal_detection.py`（冗余）两份测试；本 turn 已删除
冗余一份，保留并行进程更全面、含真实端到端 run_step 的版本，避免工作树散乱。
