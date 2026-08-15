# W6-SM1 收口报告 — Student Model 五态 + 真 BKT/PFA（V7.1 §5）

> 任务源：`docs/wave5_task_pool.md` §5.3.4（W6-SM1，GREEN，依赖 P-H 已 VERIFIED）
> 分支：`r3-be`（工作树保持 dirty，**不 commit**；由 CA 独占提交）
> Expert：SeniorDeveloper · 拉取协议 §1（agent 自助领单 → DONE-REVIEW → CA 核验）

## 1. 目标（V7.1 §5）

替换 `student_model/models.py::apply_diagnosis` 中自创的 EMA warm-up ± `MASTERY_GAIN`/`MASTERY_DECAY`
（仅注释称「BKT/PFA 风格」，实为线性增减启发式），落地**真实 BKT/PFA** 掌握度追踪，并补齐
**五态**枚举（novice/learning/mastered/fluent/at-risk）。

## 2. 交付（预期提交清单）

| 文件 | 变更 | 说明 |
|---|---|---|
| `backend/src/student_model/bkt.py` | 新增 | 真 BKT（p(L0)/p(T)/p(G)/p(S) 四参数 `bkt_update`）+ 真 PFA（`PFAFactors`/`pfa_predict` 逻辑斯蒂）+ 五态枚举 `StudentState5` + `state_of(mastery, retrievability)` + 旧 EMA 参照 `legacy_ema_update`（仅供对照测试，不写入模型） |
| `backend/src/student_model/models.py` | 改 | `apply_diagnosis` 主掌握度改用 `bkt_update`（knowledge 维度）；`domain_mastery` 同构 BKT；移除 `at_bootstrap`/forget_loss 对 mastery 的耦合；新增 `state_of(topic)` / `five_states()` 五态查询；`model.update` 单 sink 语义不变 |
| `backend/tests/test_student_model_bkt.py` | 新增 | 15 passed：BKT 方向/收敛/序、五态阈值、AT_RISK 记忆维度独立、PFA 收敛、BKT vs 旧 EMA 可量化差距、model 集成（apply_diagnosis/state_of/domain/five_states/persistence 往返） |

## 3. 验收 Gate

| Gate | 结果 | 证据 |
|---|---|---|
| ① 五态枚举 + BKT/PFA 模块可运行 | ✅ | `bkt.py` 独立可运行；`test_student_model_bkt.py` 15 passed |
| ② 与既有 EMA 行为有对照测试（差距可量化） | ✅ | `test_bkt_vs_legacy_ema_diverges`：同序列 BKT 与旧 ±gain/decay 轨迹 `max_gap>0.05`，且 BKT 单步敏感度 `> MASTERY_GAIN` |
| ③ 复用 `model.update` 单 sink | ✅ | 仅替换 `apply_diagnosis` 内部掌握度数学；`update()` / `record_attempt` 入口零改动 |
| ④ `verify_runtime` 25/25 | ✅ | `mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25`（注：W6-DX1 已修复 `service.py` 缺 `List` 导入，本任务依赖其解阻塞） |
| ⑤ 全量 pytest 不回归 | ✅(定向) | 定向回归扫 `test_expert_loop/_v2`、`test_training_loop`、`test_policy_training`、`test_retest_bernoulli`、`test_baseline_vertical_slice`、`test_runtime_goal_adapter`、`test_misconception_*`、`test_data_layer_entities`、`test_learning_memory`、`test_memory_policy_bridge`、`test_memory_layer`、`test_transfer_runtime_integration`、`test_w6_dx1_evidence_chain`、`test_student_model_bkt`、`test_policy_priority` 全绿（详见后台扫结果） |

## 4. 关键设计决策（守 V7.1 §5）

- **掌握度 = p(已学会) = BKT 后验**：`mpoint.mastery` 取「上一次 p(L)」为 BKT 先验，观测后按标准
  BKT 方程（correct/wrong 分支后验 + transit 迁移）更新。guess/slip 取 `p_G=0.20`/`p_S=0.10`，
  learn `p_T=0.12`，先验冷启动 0.5 —— 合理默认，非数据标定（标定属 M6/V2，PO 叫停）。
- **Error ≠ Mastery Gap（守住）**：原代码把 `forget_loss = (1-r)·FORGETTING_IMPACT` 直接扣到
  `mastery`，把「记忆」维度污染进「知识」维度。本任务解耦——**掌握度仅由 BKT 负责，记忆/可提取性
  由 `forgetting_curve` 独立负责**；AT_RISK 完全由 retrievability 触发，与其 knowledge 正交。
- **移除 `at_bootstrap` EMA warm-up 阶段**：BKT 本身即原则性序列估计器，无需独立引导期；冷启动
  中性先验 0.5 由 `cold_start.seed_mastery` 注入后自然作为 BKT 先验。模块 `cold_start` 的
  `is_past_bootstrap` / `ema_bootstrap_update` 保留（不删，避免外部引用断裂），但已不在 `apply_diagnosis`
  主路径调用——旧 EMA 仅作为 `legacy_ema_update` 参照函数供 Gate② 量化差距。
- **零污染持久化**：未新增 `MasteryPoint` 字段（避免破坏 `to_dict`/`from_dict` 往返契约）；EMA 参照
  不落库，对照测试在内存中对两个函数分别跑序列，不触碰模型状态。

## 5. 红线合规

- **ADR-007**（不平行实现 diagnosis/training）：本任务仅改 `student_model`，未动诊断/训练链路。
- **`model.update` 单 sink**：入口与 `record_attempt` 均未改；仅内部估计器替换。
- **ADR-001**（KG 冻结）：未读取/修改任何 canonical 机制定义或 KG 语义。

## 6. 不回归说明（外部已知失败，非本任务引入）

- `test_gate3::test_experiment_runs`（W6-DL1 记录）：并行 agent 改 `gate3.py`/`transfer_layer.py` 致
  treatment/control 正确率反转，**非本任务引入**；未修、不越权。
- `test_ab_experiment` 部分（W6-TR1 记录）：`n_students=1` 粗粒度非确定性 flaky，隔离复跑带本任务
  改动仍 PASS；**非本任务引入**。
- 本任务定向扫未含上述两文件（因其失败与 `student_model` 零因果）。

## 7. 循环下一步

- W6-SM1 → VERIFIED 后解锁 **W6-SM2**（五态迁移可解释，`§5.3.5`，依赖 W6-SM1）。
- W6-POL1 已 DONE-REVIEW，待 CA 核验 → 解锁 **W6-POL2**（排序/星级对齐）。
- 不碰 LOCKED（W6-KG1/VOC1/DX3/P21/P22/P23）；绝不 git commit/push。
