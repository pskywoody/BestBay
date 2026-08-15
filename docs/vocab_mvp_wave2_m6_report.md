# Vocabulary MVP Wave 2 — M6 弱信号触发 收口报告

> 收口人：Engineering Agent（Vocab MVP Wave 2 施工；sequencer = PO 解锁指令）
> 报告时间：2026-08-14
> 基线上游：Wave 1（M1–M5）已 commit `18fd1e6`；本 M 提交 `3971a3a`
> 结论：**M6 weak_signal_trigger 达成 —— 薄层只读探测器，复用单 StudentModel 既有状态、零新增字段、确定性、Fast Pass LOCKED 未受污染、vocab_mvp 测试 12 passed（Wave1 7 + M6 5）、verify_runtime 25/25。**

---

## 1. M6 目标与落点

| 项 | 内容 |
|---|---|
| 目标 | 在既有单 StudentModel 上，从 `knowledge_mastery` / `forgetting_curve` 只读判定「弱/到期」词汇，作为后续 targeted_drill（M7）的输入弱信号集 |
| 实际落点 | `backend/src/vocabulary_mvp/weak_signal.py`（新增，1 文件 ~29 行） |
| 是否触碰核心模块 | 否。仅 `import` `candidate_selection_adapter.word_status`（既有的单口径判定函数），未改 `student_model` / `goal_engine` / `learning_policy` / `registry_adapter` |
| 是否新增状态 | 否。无第二套 Student Model、无 `mastery`/`EMA`/`priority`/`word_state` 字段；只读 + 确定性 |
| 是否注册 V2 | 否 |
| CLI 落点 | `backend/src/vocabulary_mvp/cli.py` 新增 `weak` 子命令（产出弱信号证据 JSON）；Fast Pass `study`/`demo` 路径未动 |

核心实现（`weak_signal.py`）：

```python
def weak_signal_trigger(model, index, today: Optional[str] = None) -> List[str]:
    today = today or datetime.now().date().isoformat()
    return [w for w in index.words if word_status(model, w, today) in ("weak", "due")]
```

- `word_status` 复用 `candidate_selection_adapter` 既有阈值：`WEAK_MASTERY=0.6` / `KNOWN_MASTERY=0.8` / `RETRIEVAL_RISK_THRESHOLD=0.5`。
- `weak` = mastery < 0.6；`due` = retrievability(today) < 0.5（遗忘曲线到期）；`known`/`new` 被排除。
- 冷启动（`knowledge_mastery` 为空）返回 `[]`；两次调用结果一致（确定性）。

---

## 2. Gate 验收清单

| # | Gate 项 | 结果 | 证据 |
|---|---|---|---|
| 1 | M6 落点为纯薄层只读函数，复用单 StudentModel 既有判定 | ✅ | `weak_signal.py` 仅 import `word_status`，无写操作 |
| 2 | 不创建第二套状态 / 不新增字段 | ✅ | `test_weak_signal_trigger_readonly_no_new_fields`：调用前后 `knowledge_mastery`/`forgetting_curve` 字典不变、`vocab::` topic 集合不变 |
| 3 | 确定性 | ✅ | `test_weak_signal_trigger_deterministic`：两次调用相等 |
| 4 | 冷启动安全 | ✅ | `test_weak_signal_trigger_cold_model_empty`：空模型 → `[]` |
| 5 | weak/due 命中、known/new 排除 | ✅ | `test_weak_signal_trigger_detects_weak_and_due` + `..._excludes_known_and_new` |
| 6 | Fast Pass LOCKED 未受污染 | ✅ | 见 §4 审计 |
| 7 | 无 Wave 2 引入的新失败 | ✅ | 见 §3 回归 |
| 8 | 红线（核心模块/goal_engine/learning_policy/registry_adapter/V2 注册）未破 | ✅ | 仅新增 1 文件 + CLI 子命令 + 导出；diffstat 见 §5 |

---

## 3. 回归证据（zero new failures attributable to Wave 2）

```
pytest tests/test_vocab_mvp_wave2.py tests/test_vocab_mvp_fast_pass.py
-> 12 passed  (Wave1 7 + M6 5)

python -m error_mechanism_library.verify_runtime
-> mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25  (25/25)
```

- WAVE6 baseline 既有 `test_gate3.py::test_experiment_runs` 失败为**前置已知问题**，与本 M 无共享可变状态、未改任何核心模块，**不作为 Wave 2 blocker**，也未顺手修复。
- M6 要求「zero new failures attributable to Wave 2」满足：vocab_mvp 套件 12 passed，无新增红。

---

## 4. Fast Pass LOCKED 审计（M7 之前必须保持 study 无 ask()/user_answer/diagnosis/evidence）

对 `fast_pass.py` / `cli.py` / `vocabulary_session.py` 扫描：

| 扫描项 | 命中 |
|---|---|
| `ask(` 真实调用（非注释） | 0 |
| `user_answer` 真实引用 | 0 |
| `ERR_VOCAB_*` | 0 |
| `extract_evidence` / `diagnose(` | 0 |

> 唯一「命中」是 `fast_pass.py:8` 的约束 docstring 本身（写明「不得出现 user_answer / ask() / 诊断 / evidence / ERR_VOCAB_*」），非代码。M6 未向 Fast Pass 注入任何新阶段能力，符合「M7 才引入 ask()、M8 才引入 diagnosis/evidence」的引入顺序。

---

## 5. Git 提交

| commit | 范围 | 文件 |
|---|---|---|
| `3971a3a` | Wave2 M6 | `backend/src/vocabulary_mvp/weak_signal.py`（新增 29）· `__init__.py`（+2）· `cli.py`（+26 weak 子命令）· `backend/tests/test_vocab_mvp_wave2.py`（新增 119，5 passed）· `data/vocab_mvp_wave2/weak_signal.json`（+28）· `data/vocab_mvp_wave2/users/m6_evidence.json`（+930 模拟历史学习证据） |

提交说明要点：vocab MVP 薄层、只读既有单 StudentModel；Fast Pass LOCKED 未受污染；回归 12 passed / verify_runtime 25/25。

> `data/vocab_mvp_wave2/` 已按 Wave 1 `data/vocab_mvp_wave1/` 约定置于仓库根 `data/`（非 `backend/data/`），证据可独立复现。

---

## 6. 下一步（暂停，等待 PO 解锁 M7）

- **M7 targeted_drill**：新增 `session_io.py` 流 B `ask(item)->user_answer` + `question_validator.py`（`validate_vocab_question` + `classify_bank`，将 16 个破损 `exam_like/*.json` 标 FIXTURE）；`cli drill` 复用 `ProductLoop.run_step(session, item, ask(item))`。**仍不得污染 Fast Pass LOCKED。**
- 每个 M 完成后同本 M 流程：针对性测试 → 回归 → 提交 → 报告 → 暂停。

---

## 7. 一句话结论

**M6 = READY（已提交 `3971a3a`）。弱信号探测器为纯只读薄层，复用单 StudentModel 既有判定、零新增状态、确定性强、Fast Pass 红线守住、回归零新增失败。等待 PO 解锁 M7。**
