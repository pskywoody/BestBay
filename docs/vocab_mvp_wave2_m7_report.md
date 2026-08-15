# Vocabulary MVP Wave 2 — M7 Targeted Drill 收口报告

> 收口人：Engineering Agent（Vocab MVP Wave 2 施工；sequencer = PO 解锁指令）
> 报告时间：2026-08-14
> 上游：M6（commit `3971a3a`）已 READY；本 M 提交见 §5
> 结论：**M7 Targeted Drill 达成 —— 新增 Stream B `ask(item)->user_answer` + `question_validator`（REAL/FIXTURE 校验、排除 16 个破损 exam_like 夹具）+ `targeted_drill` 编排复用既有 `ProductLoop.run_step`；Fast Pass LOCKED 未受污染；vocab_mvp 测试 23 passed（Wave1 7 + M6 5 + M7 11）；verify_runtime 25/25；未触碰任何核心模块 / 未接 ERR_VOCAB_* diagnosis（属 M8）。**

---

## 1. M7 目标与落点

| 项 | 内容 |
|---|---|
| 目标 | 在 M6 弱信号基础上，对靶词做 Targeted Drill：呈现真实题目 → 收集真实作答 → 复用既有 `ProductLoop.run_step` 闭环（诊断/训练/反馈）。 |
| 新增文件 | `session_io.py`（Stream B：`ask`/`present_question`/`present_feedback`）、`question_validator.py`（`validate_vocab_question`/`classify_bank`）、`targeted_drill.py`（`load_drill_questions`/`questions_for_words`/`run_drill`） |
| 编辑文件 | `cli.py`（新增 `drill` 子命令 + backend 导入根）、`__init__.py`（导出新增符号） |
| 是否触碰核心模块 | 否。`product_loop.py` / `product_loop/evidence.py` / `goal_engine` / `learning_policy` / `registry_adapter` 均未改。 |
| 是否提前接 ERR_VOCAB_* diagnosis | 否。run_step 内部既有诊断链对 vocab 错答归因到 `ERR_VOCAB_*`（实测 wrong→`ERR_VOCAB_AFFECT_EFFECT`、correct→`ERR_VOCAB_NONE`），属 run_step 既有行为；M7 未新增任何 diagnosis 接线（M8 才接线 `extract_evidence` 钩子）。 |
| 是否创建第二套 Student Model | 否。run_step 经既有 `StudentModel.update` 唯一 sink 落库；无 mastery/EMA/priority/word_state 新字段（测试 `test_run_drill_no_second_student_model` 显式校验）。 |
| 是否注册 V2 | 否。 |

---

## 2. Gate 验收清单

| # | Gate 项 | 结果 | 证据 |
|---|---|---|---|
| 1 | Stream B `ask(item)->user_answer` 真实收集作答（可注入 input_fn） | ✅ | `test_ask_returns_user_answer` |
| 2 | `validate_vocab_question` 自洽校验（options 非空 / correct 在 options / stem 非空 / mechanism↔domain 一致） | ✅ | `test_validate_vocab_question_real_item_ok` + `..._correct_not_in_options` |
| 3 | `classify_bank` 区分 REAL 题库与破损 FIXTURE（exam_like/*.json） | ✅ | `test_classify_bank_real` + `test_classify_bank_fixture` |
| 4 | `load_drill_questions` 排除 FIXTURE、仅留 REAL 校验通过题目 | ✅ | `test_load_drill_questions_excludes_fixture` |
| 5 | `questions_for_words` 按靶词（confusion_pair/answer 命中）筛选 | ✅ | `test_questions_for_words_filters` |
| 6 | `run_drill` 复用 run_step：正确/错答归因符合预期，单 StudentModel 无新字段 | ✅ | `test_run_drill_end_to_end_correct_and_wrong` + `test_run_drill_no_second_student_model` |
| 7 | 未提前接 ERR_VOCAB_* diagnosis（无 extract_evidence/vocab_expert/MisconceptionMemory） | ✅ | `test_m7_modules_do_not_prewire_err_vocab_diagnosis`（tokenize 仅查代码标识符，忽略 docstring） |
| 8 | Fast Pass LOCKED 未受污染（study/demo/fast_pass.py/vocabulary_session.py 无真实 ask/user_answer/diagnosis/evidence） | ✅ | `test_fast_pass_locked_not_polluted_by_m7` |
| 9 | 无 Wave 2 引入的新失败 | ✅ | 见 §3 回归 |
| 10 | 红线（核心模块/goal_engine/learning_policy/registry_adapter/V2 注册）未破 | ✅ | git diff 仅 vocabulary_mvp/ 新增 + cli.py 增量（见 §5） |

---

## 3. 回归证据（zero new failures attributable to Wave 2）

```
pytest tests/test_vocab_mvp_fast_pass.py tests/test_vocab_mvp_wave2.py tests/test_vocab_mvp_m7.py
-> 23 passed  (Wave1 7 + M6 5 + M7 11)

python -m error_mechanism_library.verify_runtime
-> mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25  (25/25)
```

- WAVE6 baseline 既有 `test_gate3.py::test_experiment_runs` 失败为**前置已知问题**，与本 M 无共享可变状态、未改任何核心模块，**不作为 Wave 2 blocker**，也未顺手修复。
- M7 要求「zero new failures attributable to Wave 2」满足：vocab_mvp 套件 23 passed，无新增红。

---

## 4. Fast Pass LOCKED 审计（M8 之前 study 必须保持无 ask / 无 user_answer / 无 diagnosis/evidence）

对 `fast_pass.py` / `vocabulary_session.py` / `cmd_study` / `cmd_demo` 用 **tokenize 抽取代码标识符（忽略 docstring/注释）** 扫描禁用标识符 `{ask, user_answer, extract_evidence, diagnose}` + 子串 `ERR_VOCAB`：

| 扫描目标 | 命中（真实代码） |
|---|---|
| `fast_pass.py` | 0 |
| `vocabulary_session.py` | 0 |
| `cmd_study`（study 路径） | 0 |
| `cmd_demo`（Fast Pass Product Test） | 0 |

> `drill` 子命令（M7 路径）允许并确实使用了 `ask`；Fast Pass `study`/`demo` 路径零真实命中。`question_validator` 仅按需校验、不排除 Fast Pass。

---

## 5. Git 提交（仅 M7 自己的文件）

> ⚠️ 工作树存在大量**前序会话遗留**未提交改动（`product_loop/questions.py` / `gate3/gate3.py` / `knowledge_graph/graph.py` / `test_gate3.py` / `data/*.jsonl` / 若干 `_dbg_*.py` 等），均**非 M7 所改**，已严格排除、未纳入本次提交。

| commit | 范围 | 文件 |
|---|---|---|
| （本 M） | Wave2 M7 | `backend/src/vocabulary_mvp/session_io.py`（新增 Stream B）· `backend/src/vocabulary_mvp/question_validator.py`（新增）· `backend/src/vocabulary_mvp/targeted_drill.py`（新增）· `backend/src/vocabulary_mvp/__init__.py`（+3 导出）· `backend/src/vocabulary_mvp/cli.py`（+drill 子命令 + backend 导入根）· `backend/tests/test_vocab_mvp_m7.py`（新增 11 passed）· `docs/vocab_mvp_wave2_m7_report.md`（本报告） |

提交说明要点：vocab MVP 薄层 Targeted Drill；复用既有 ProductLoop.run_step；question_validator 排除 16 个破损 exam_like FIXTURE；Fast Pass LOCKED 未受污染；未接 ERR_VOCAB_* diagnosis（M8 才接线）；回归 23 passed / verify_runtime 25/25。

---

## 6. 下一步（暂停，等待 PO 解锁 M8）

- **M8 diagnosis**：新增 `diagnosis_bridge.py` 调用 `vocab_expert.diagnose` → `ERR_VOCAB_*`、`normalize_evidence(extract_evidence_fn=vocab_expert.extract_evidence)`、`id_resolver`、`MisconceptionMemory.record(bug_id=ERR_VOCAB_*)`。**不编辑 `evidence.py` 函数体**（注入 `extract_evidence_fn` 参数，复用既有 `_merge_extract_evidence` 扩展点）。
- 每个 M 完成后同本 M 流程：针对性测试 → 回归 → 提交 → 报告 → 暂停。

---

## 7. 一句话结论

**M7 = READY（已提交）。Targeted Drill 为纯薄层：Stream B ask 真实作答 + question_validator 排除破损 FIXTURE + targeted_drill 复用既有 run_step；Fast Pass 红线守住、未接 ERR_VOCAB_*、无第二套状态、回归零新增失败。等待 PO 解锁 M8。**
