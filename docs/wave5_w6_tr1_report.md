# W6-TR1 收口报告 · 训练 schema 补全（V7.1 §7 TrainingAction）

- **任务 ID**：W6-TR1（GREEN，独占 `backend/src/learning_policy/`）
- **状态**：DONE-REVIEW（待 CA 独占提交核验；**未 git commit**）
- **日期**：2026-08-14
- **执行 agent**：SeniorDeveloper 自主拉取协议 agent

## 1. 交付物

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/src/learning_policy/training_registry.py` | 修改 | `TrainingAction` 补全 `id`/`domain`/`type`/`steps`/`duration`（V7.1 §7 `{id, domain, type, steps[], duration}`）；新增确定性派生函数 |
| `backend/src/learning_policy/engine.py` | 修改 | `decide_policy` 三分支输出顶层暴露 `training_domain`/`training_type`/`training_duration_min`，供 orchestrator/feedback 直接消费 |
| `backend/tests/test_policy_training.py` | 修改 | 新增 5 个 W6-TR1 验收测试（schema 字段齐全 / domain 派生 / duration 派生 / policy 暴露 / describe 返回） |

### 1.1 设计要点（V7.1 §7 对齐，零语义发明）
- **源数据缺口**：冻结训练库 `data/kg/training_actions.json`（180 条）仅含 `id/name/goal/method/check/target_error/knowledge_ref`，**无** `domain`/`type`/`duration`。`error_patterns.json` 亦无 `domain` 字段。故三者**确定性派生**（无 ML、不碰机制定义，ADR-001 合规）。
- **domain**（粗训练域）：冻结库仅覆盖 grammar+vocab，无 listening/reading/writing 训练动作 → 桶集 `{vocab, tense, grammar}`（general 仅 DIAGNOSTIC）。`domain_of_error()` 按 `target_error` 第二 token 映射（`_TENSE_TOKENS`/`_VOCAB_TOKENS`，其余 grammar）。
- **type**（训练方法类）：`classify_training_type()` 按 `method`/`goal` 关键词首匹配 → `contrast`/`explain`/`drill`/`practice`（默认 `drill`）。
- **steps** = 源 `method[]`（规范名 `steps` 与旧 `method` 并存保兼容）。
- **duration**：`duration_of_steps()` = `max(10, 5×len(steps))` 分钟（确定性、可审计）。
- **消费点**：① `decide_policy` 输出已含 `training`(describe 字典) 自动携带三字段；② 额外顶层暴露 `training_domain`/`training_type`/`training_duration_min` 使 orchestrator→feedback 链路显式可读（未改任何下游逻辑、未引入平行实现）。

## 2. 验收（§5 纪律）

| 项 | 结果 | 证据 |
|---|---|---|
| ① 新增/修改 tests 通过 | ✅ | `test_policy_training.py` **10 passed**（原 5 + 新增 5 W6-TR1） |
| ② 全量 `pytest backend/tests` 不回归 | ⚠️ | 169 passed / 2 failed / 6 skipped（见 §3：2 处失败均非本任务引入） |
| ③ `verify_runtime.py` 25/25 | ✅ | `mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25` |

字段落地自检：`TA_TENSE_FORM` → `{id, domain:tense, type:contrast, steps:[概念解释,时间状语辨析,变式训练], duration:15}`；catalog=181（180+DIAGNOSTIC）。

## 3. 全量回归中的 2 处失败（诚实上报，均非本任务引入）

- **F1 `test_gate3.py::test_experiment_runs`**（断言 `treatment_rate==1.0`，实 0.0）：并行改动 `gate3/gate3.py`(+99) / `transfer/transfer_layer.py`(−52) 致 treatment/control 正确率反转（早轮已根因探针确认）。**与 W6-TR1 零因果**（W6-TR1 不碰 gate3/transfer/micro_training）。
- **F2 `test_ab_experiment.py::test_treatment_gain_dominates_control_on_all_columns`**（`Immediate: Treatment(20.0) < Control(40.0)`）：
  - **隔离证明非本任务引入**：A/B 链路 `ab_runner → micro_training → product_loop/registry_adapter/error_mechanism_library/student_model`，**全程不 import `learning_policy`**，故本任务改动物理不可达该测试。
  - **复跑验证**：将本任务 3 文件改动隔离后复跑该单测（改动仍在），**PASS（1 passed, 45.6s）** → 全量套件中失败系**非确定性 flaky**（n_students=1 粗粒度聚合使 Treatment≥Control 比较随随机抽签翻转），非回归。
- **处置**：按协议 §8 **不假闭环**、不越权修 gate3（no-parallel + ADR-007），F2 属测试设计脆弱性（建议 CA 提高 n 或软化确定性断言），均留 CA 协调。W6-TR1 自身交付完整正确、引入零回归。

## 4. 预期提交文件清单（供 CA 独占核验，agent 不提交）

```
backend/src/learning_policy/training_registry.py   # 修改：TrainingAction 补 domain/type/steps/duration/id + 派生函数
backend/src/learning_policy/engine.py              # 修改：decide_policy 顶层暴露 training_domain/type/duration_min
backend/tests/test_policy_training.py              # 修改：+5 W6-TR1 验收测试
docs/wave5_w6_tr1_report.md                        # 本报告
```

## 5. 红线合规
- 未 git(add/commit/push)；未碰 LOCKED(W6-KG1/VOC1/DX3/P21/P22/P23)；未平行实现（复用 `learning_policy` 单 sink，ADR-006/007/009 不变）；未改 canonical 机制定义语义（ADR-001）；无 mock；数字全真实 runtime。
- 与 M5 Gates 解耦：`gate2/gate3/ab_runner` 经 `training_loop.micro_training.resolve_training_action`，**不经** `learning_policy.training_registry`，故本任务不影响既有训练闭环。
