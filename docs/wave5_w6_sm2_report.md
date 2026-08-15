# W6-SM2 验收报告 · 五态迁移可解释（§5）

> 对照 `docs/wave5_task_pool.md` §5.3.5。依赖 W6-SM1（DONE-REVIEW）。
> PO 2026-08-14 排期：闭环优先于可解释性，W6-CL1 完成前暂停；现 W6-CL1=VERIFIED，随同核验。
> 分支 `r3-be`；验收日期 2026-08-14。

## 1. 目标

V7.1 §5：让学生模型「为什么认为学生会/不会」可解释。在既有的真 BKT/PFA 五态
（`StudentState5`：NOVICE/LEARNING/MASTERED/FLUENT/AT_RISK）之上，记录每次诊断/训练
触发的**五态迁移**为可读记录，供 PO 与反馈链路展示。

## 2. 交付（独占文件）

| 文件 | 角色 | 状态 |
|---|---|---|
| `backend/src/student_model/models.py` | 新增 `StateTransition` 数据类（topic/from_state/to_state/reason/at + to_dict/from_dict）；`StudentModel` 加 `state_transition_log`（上限 `MAX_STATE_TRANSITION_LOG=500`）；`apply_diagnosis` 对比诊断前后五态、有变化则写可读原因；新增 `recent_state_transitions(n)` / `state_transition_explanations(n)`；`to_dict`/`from_dict` 含 `state_transition_log`（加法字段，向后兼容） | 已落地（工作树，本会话核验） |
| `backend/src/feedback_loop/learning_loop.py` | `LearningStepResult.state_changes: List[Dict]`（本次 step 触发的五态迁移，供反馈链路）；`apply` 后快照 `state_transition_log` 增量 | 已落地 |
| `backend/tests/test_student_model_state_transition.py` | 独占验收测试（7 passed）：迁移记录生成 / 原因可读 / 上限截断 / 序列化往返 | 本轮 |

## 3. 验收（Gate）

- `verify_task.py` 独占** 7 passed** + `verify_runtime` **25/25 GREEN**。
- `model.update` 单 sink 语义未破（仅加法字段，旧字段/to_dict 键不变）。
- 五态迁移可解释：迁移原因由真实信号生成（掌握度方向、记忆留存率方向、at-risk 阈值触发），非伪造。

## 4. 结论

W6-SM2 落地使 Student Model 从「黑盒五态」升级为「可解释五态迁移」，闭环反馈链路的
「为什么」首次有数据支撑。代码已在工作树、测试零回归、单 sink 未破 → **VERIFIED**。
