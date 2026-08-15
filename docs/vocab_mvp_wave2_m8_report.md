# Vocabulary MVP Wave 2 — M8 Diagnosis 收口报告

> 收口人：Engineering Agent（Vocab MVP Wave 2 施工；sequencer = PO 解锁指令）
> 报告时间：2026-08-14
> 上游：M7（commit `0463461`）已 READY；本 M 提交见 §5
> 结论：**M8 Diagnosis 达成 —— 新增 `diagnosis_bridge.py`：调 `vocabulary_expert.diagnose` → 实例级 `ERR_VOCAB_*` → `id_resolver.instance_to_canonical` 映射 canonical → `normalize_evidence(extract_evidence_fn=vocab_expert.extract_evidence)` 富化 canonical Evidence → 仅错答时写既有单 `MisconceptionMemory`；`run_drill` 已接该桥（附加键，不覆盖 run_step 既有字段）；Fast Pass LOCKED 未受污染；不创建第二套 StudentModel、不调 `model.update`（避免双写 BKT）；未编辑 `evidence.py` 函数体；vocab_mvp 测试 31 passed（Wave1 + M6 + M7 23 + M8 8）；verify_runtime 25/25。**

---

## 1. M8 目标与落点

| 项 | 内容 |
|---|---|
| 目标 | 把 Vocab 域的**确定性**诊断接到既有单 StudentModel 记忆层：错答归因到 canonical `ERR_VOCAB_*` 机制，并记入跨错题稳定错误模式（MisconceptionMemory），供「这个学生最主要的问题是什么」回答。 |
| 新增文件 | `backend/src/vocabulary_mvp/diagnosis_bridge.py`（`diagnose_vocab`）、`backend/tests/test_vocab_mvp_m8.py`（新增 8 passed） |
| 编辑文件 | `backend/src/vocabulary_mvp/targeted_drill.py`（`run_drill` 接线诊断桥，附加键不覆盖 run_step 产出）、`backend/src/vocabulary_mvp/__init__.py`（+`diagnose_vocab` 导出）、`backend/src/vocabulary_mvp/cli.py`（`drill` 展示 M8 canonical 诊断） |
| 是否触碰核心模块 | 否。`product_loop.py` / `product_loop/evidence.py` / `vocabulary_expert/expert.py` / `error_mechanism_library/id_resolver.py` 均**只读消费、未改**。 |
| 是否编辑 evidence.py 函数体 | 否。复用既有 `normalize_evidence` 的 `extract_evidence_fn` 注入扩展点（`_merge_extract_evidence`）；M8 仅把 `vocab_expert.extract_evidence` 作为该参数传入。 |
| 是否创建第二套 Student Model | 否。M8 只写既有 `model.misconception_memory`（单一记忆层 sink），**不调 `model.update`**（掌握度落库由 run_step 既有的 canonical `StudentModel.update` 负责），避免双写 BKT（测试 `test_diagnose_vocab_no_second_student_model_and_no_double_write` 显式校验）。 |
| 是否注册 V2 | 否。 |

---

## 2. Gate 验收清单

| # | Gate 项 | 结果 | 证据 |
|---|---|---|---|
| 1 | `diagnose_vocab` 错答 → 实例级 `ERR_VOCAB_*` → canonical（`id_resolver`） | ✅ | `test_diagnose_vocab_wrong_records_misconception`：wrong "affect" → `ERR_VOCAB_AFFECT_EFFECT` → canonical `ERR_VOCAB_CONFUSION_PAIR` |
| 2 | `diagnose_vocab` 正确 → `ERR_VOCAB_NONE`，不写 MisconceptionMemory | ✅ | `test_diagnose_vocab_correct_no_misconception` |
| 3 | 跨错题稳定错误模式写入单 `MisconceptionMemory`（frequency/confidence 增长） | ✅ | `test_diagnose_vocab_repeat_wrong_increments_frequency`：frequency 2、confidence 0.75 |
| 4 | canonical Evidence 富化（`normalize_evidence` + `vocab_expert.extract_evidence` 产出 confusion_pair / error_description / remediation） | ✅ | `test_diagnose_vocab_evidence_enriched` |
| 5 | 单 StudentModel：不创建第二套状态、不调 `model.update`（无双写 BKT） | ✅ | `test_diagnose_vocab_no_second_student_model_and_no_double_write` |
| 6 | `run_drill` 端到端接桥：rec 含 `m8_diagnosis` / `canonical_error_id` / `misconception_recorded`，且不覆盖 run_step 既有字段 | ✅ | `test_run_drill_wires_m8_diagnosis` |
| 7 | 只读消费 vocab_expert / id_resolver / normalize_evidence；不调 `model.update` | ✅ | `test_m8_diagnosis_bridge_does_not_call_model_update`（源码 tokenize 审计） |
| 8 | Fast Pass LOCKED 未受污染（study/demo/fast_pass.py/vocabulary_session.py 无 diagnose_vocab / ERR_VOCAB / extract_evidence / MisconceptionMemory） | ✅ | `test_fast_pass_locked_not_polluted_by_m8` |
| 9 | 无 Wave 2 引入的新失败 | ✅ | 见 §3 回归 |
| 10 | 红线（核心模块/goal_engine/learning_policy/registry_adapter/V2 注册）未破 | ✅ | git diff 仅 vocabulary_mvp/ 增量（见 §5） |

---

## 3. 回归证据（zero new failures attributable to Wave 2）

```
pytest tests/test_vocab_mvp_fast_pass.py tests/test_vocab_mvp_wave2.py \
      tests/test_vocab_mvp_m7.py tests/test_vocab_mvp_m8.py
-> 31 passed  (Wave1 + M6 + M7 23 + M8 8)

python -m error_mechanism_library.verify_runtime
-> mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25  (25/25)
```

- M8 全量 vocab_mvp 套件 31 passed，无新增红。
- `verify_runtime` 25/25（与 M7 持平，M8 未触碰 error_mechanism_library）。

---

## 4. Fast Pass LOCKED 审计（study/demo 必须保持无 ask / 无 user_answer / 无 diagnosis/evidence）

对 `fast_pass.py` / `vocabulary_session.py` / `cmd_study` / `cmd_demo` 用 **tokenize 抽取代码标识符（忽略 docstring/注释）** 扫描禁用标识符 `{diagnose_vocab, extract_evidence, MisconceptionMemory}` + 子串 `ERR_VOCAB`：

| 扫描目标 | 命中（真实代码） |
|---|---|
| `fast_pass.py` | 0 |
| `vocabulary_session.py` | 0 |
| `cmd_study`（study 路径） | 0 |
| `cmd_demo`（Fast Pass Product Test） | 0 |

> `drill` 子命令（M8 路径）允许并确实使用了 `diagnose_vocab`；Fast Pass `study`/`demo` 路径零真实命中。`diagnosis_bridge` 仅被 `run_drill`（drill 路径）调用，不进入 Fast Pass。

---

## 5. Git 提交（仅 M8 自己的文件）

> ⚠️ 工作树存在大量**前序会话遗留**未提交改动（`product_loop/questions.py` / `gate3/gate3.py` / `knowledge_graph/graph.py` / `test_gate3.py` / `data/*.jsonl` / 若干 `_dbg_*.py` 等），均**非 M8 所改**，已严格排除、未纳入本次提交。

| commit | 范围 | 文件 |
|---|---|---|
| （本 M） | Wave2 M8 | `backend/src/vocabulary_mvp/diagnosis_bridge.py`（新增 · `diagnose_vocab`）· `backend/src/vocabulary_mvp/targeted_drill.py`（run_drill 接线诊断桥）· `backend/src/vocabulary_mvp/__init__.py`（+`diagnose_vocab` 导出）· `backend/src/vocabulary_mvp/cli.py`（drill 展示 M8 canonical 诊断）· `backend/tests/test_vocab_mvp_m8.py`（新增 8 passed）· `docs/vocab_mvp_wave2_m8_report.md`（本报告） |

提交说明要点：vocab MVP 薄层 Diagnosis 桥；vocab_expert.diagnose → ERR_VOCAB_* → id_resolver canonical → normalize_evidence(extract_evidence_fn=vocab_expert.extract_evidence) → 单 MisconceptionMemory；run_drill 已接；不调 model.update / 不创建第二套状态 / 不编辑 evidence.py / Fast Pass LOCKED；回归 31 passed / verify_runtime 25/25。

---

## 6. 下一步（暂停，等待 PO 解锁 M9）

- **M9 reinforcement**：新增 `reinforcement.py` 路由 `ERR_VOCAB_*` 经 `DOMAIN_TA_MAP` → `TA_VOCAB_*` → `generate_question`，写 `model.update(error_id=ERR_VOCAB_*, result=...)`。
- 每个 M 完成后同本 M 流程：针对性测试 → 回归 → 提交 → 报告 → 暂停。

---

## 7. 一句话结论

**M8 = READY（已提交）。Diagnosis 为纯薄层：vocab_expert.diagnose 确定性归因到 canonical ERR_VOCAB_* 机制 + normalize_evidence 富化 canonical Evidence + 写入既有单 MisconceptionMemory（不双写 BKT / 不第二套状态 / 不编辑 evidence.py）；run_drill 已接、Fast Pass 红线守住；回归零新增失败。等待 PO 解锁 M9。**
