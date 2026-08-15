# W6-POL2 验收报告 — 排序 / 星级对齐（V7.1 §6.2）

- **任务 ID**：W6-POL2（GREEN，依赖 W6-POL1 ✅ VERIFIED `73e326c`）
- **日期**：2026-08-14
- **执行方**：自主拉取 agent（SoftwareCompany pull-loop）；实现由并行 agent 随 W6-POL1 同文件加性落地，本轮回合独立验证 + 补测试 + 收口。
- **状态**：✅ DONE-REVIEW（按协议 §1.1 标 DONE-REVIEW；提交闸留 CA，agent 不 commit）

## 1. 目标（§5.3.7）
V7.1 §6.2 要求训练项排序稳定、星级口径对齐规范。当前排序存在但星级未对齐。

## 2. 交付（文件独占 `backend/src/learning_policy/`）
- `backend/src/learning_policy/learning_policy.py`（加性，未提交，与 W6-POL1 同文件）：
  - `priority_stars(score: float) -> int`：将权威 `Priority`/`WordPriority` 分值映射到 1–5★。
    确定性、单调非减、有界 [1,5]；阈值阶跃（V1 固定 rubric：≥2.5→5★、≥1.3→4★、≥0.7→3★、≥0.3→2★、否则 1★）。
  - `rank(student) -> List[Plan]`：返回**全部候选错误的确定性有序** Plan 列表（同输入同序）；
    `(score desc, count desc, last_seen desc, eid asc)` 全序；`rank()[0]` 即 `recommend()` 焦点。
  - 星级仅为「训练紧迫度 / 推荐强度」UI 呈现，**绝不表示「预计 +N 分」**（§6.2 红线：Score Benefit Model 属 V2/V3，需真实训练→复测→考试 delta 数据才成立）。
  - 复用 `_score_for` 单公式源（ADR-009 单 sink），`rank`/`recommend` 排序完全一致，不引入平行评分。
- `backend/tests/test_policy_stars.py`（新增，未跟踪 → 本次收口）：**5 passed**。
  - 星级单调/有界/确定性（阈值阶跃断言）
  - `recommend` 输出含 `stars` 且 `to_dict` 导出
  - `rank` 全候选确定性有序 + `rank()[0]==recommend()` 焦点一致
  - `rank` 同输入同序（确定性）
  - §6.2 红线：reason 不出现「预计」「+3.2」等 Score Benefit 措辞

## 3. 验收 Gate
| Gate | 结果 |
|---|---|
| ① 排序确定性（同输入同序） | ✅ `test_rank_stable_same_input_same_order` + `test_rank_ordered_and_top_matches_recommend` |
| ② 星级可解释且对齐 V7.1 口径 | ✅ `priority_stars` 由权威公式映射、阈值可审计、reason 含星级、红线不输出「+N分」 |
| ③ 全量 pytest 不回归 | ⚠️ 见下：本任务 0 回归；全量 1 处 pre-existing 失败与本任务零因果 |
| `verify_runtime.py` 25/25 | ✅ mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25 |

- `verify_task.py backend/tests/test_policy_stars.py` → **VERIFY GREEN**（5 passed + verify_runtime 25/25）。
- 全量 `pytest backend/tests`（长超时实测 388.97s）：**220 passed / 6 skipped / 2 xpassed / 1 failed**。
  唯一失败 `tests/test_gate3.py::test_experiment_runs`（AssertionError: 增益退化）——
  **系并行 P-D agent 改 `gate3/gate3.py`(+99) / `transfer/transfer_layer.py`(−52) 致 treatment/control 正确率反转**，在池 §2（W6-DL1/W6-TR1 行）已诚实记录；
  W6-POL2 仅加性改 `learning_policy.py`、不 import/不触 `gate3`/`transfer_layer`/`error_id`/`remediation`/`ta_map`/`next_fix`，故**零因果、非本任务引入**，建议 CA 另派单修。

## 4. 红线合规
- ADR-009 单 sink：`rank`/`recommend`/`priority_stars` 共用 `_score_for`，无平行 Priority。
- ADR-001 不改机制定义语义；无 KG 写入；无 ML；不 mock。
- §6.2 红线：星级从不表示分数增益。

## 5. 独占文件清单（供 CA 提交）
- `backend/src/learning_policy/learning_policy.py`（加性：stars/rank，与 W6-POL1 同文件，未提交）
- `backend/tests/test_policy_stars.py`（新增，未跟踪）
- （池状态行：`docs/wave5_task_pool.md` W6-POL2 → DONE-REVIEW）

> 注意：本任务与 W6-POL1 共享 `learning_policy.py` 同一文件。CA 提交时应将 W6-POL1（已 VERIFIED `73e326c` 但其后追加的 §6.2 改动未入库）与 W6-POL2 的 §6.2 改动一并纳入一次独占提交，避免拆分同一文件的相邻变更。
