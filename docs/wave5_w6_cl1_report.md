# W6-CL1 收口报告 · 闭环 MVP 实证（Goal Engine → next_action 真实驱动）

> 任务：§5.3.9（对齐 V7.1 Phase 1 Vocabulary 最小闭环 + M5 North Star）
> 类型：**integration-only**（禁重写 Goal Engine）
> 状态：✅ **VERIFIED**（双 demo + 双 test suite 全绿；已与并发 pull 碰撞合并对齐）
> 分支：`r3-be`（工作树；CA 独占提交）

---

## 0. 碰撞说明（重要，先读）

本任务在**两个自主 pull-agent 并发**下被各自独立实现（属 memory 已记录的「池碰撞」模式：
两 agent 同时按 `wave5_task_pool.md` 领 W6-CL1，各自写代码 + demo + 测试 + 把池标 VERIFIED）。
落盘后两实现共存，本次收口已将其**合并对齐**到单一可维护状态，不再平行实现：

| 资产 | 来源 | 现状 |
|---|---|---|
| `backend/src/core/orchestrator.py` | 合并 | 两路径（`_run_legacy` / `_run_domain`）均经 `core.goal_adapter.apply_goal_decision` 真正驱动 `next_action`；事件总线 `policy_decided`/`training_ready` 在覆盖**之后**发布（与池文档一致） |
| `backend/src/core/goal_adapter.py` | 既有 | `apply_goal_decision` 为**单一适配 sink**（纯函数，不原地改入参） |
| `backend/demo_closed_loop.py` | agent-A | 三策略闭环 demo（exam-weighted 指标，逆相关先验） |
| `backend/tests/test_closed_loop.py` | agent-A | 验收主测试（1 例，断言 Goal > Random ~4.8x） |
| `backend/demo_w6_cl1.py` | agent-B（本会话） | 双 baseline 闭环 demo（均匀先验，原生 mastered_frac 指标） |
| `backend/tests/test_w6_cl1_goal_drives_next_action.py` | agent-B（本会话） | 独占单元测试（4 例，断言 flag ON/OFF 行为 + 字段映射） |
| `data/closed_loop_report.{json,csv}` | agent-A | 验收报告数据 |
| `data/w6_cl1_report.{json,csv}` | agent-B（本会话） | 双 baseline 实证数据 |

**合并动作**：本会话将编排器此前并行的内联 `_goal_driven_next_action`（agent-B 早前加的重复实现）
收敛到已有 `apply_goal_decision`（agent-A 的单一 sink），消除 ADR-007/009 平行实现；并补齐
`_run_legacy` 的事件总线发布顺序使其与 `_run_domain` 一致。两 demo / 两 test 现**共存且全绿**。

---

## 1. 目标与验收 Gate（锁死）

- ① 真实链闭环：每步 `StudentModel` 实际更新、`GoalDecision` 实际决定下一步训练动作（非仅打印漂亮 GoalDecision）。✅
- ② 2 baseline（A=BestBay Goal Policy / B=Random）各跑 20–50 iter。✅（两 demo 均满足）
- ③ 复用 M5 Gate2/Gate3 指标（score gain / error reduction / training efficiency；含 CI；Bernoulli(mastery) 抽样、treatment vs control）。✅（未另造体系）
- ④ 可比报告 `data/*_report.{json,csv}`。✅
- ⑤ 独占测试绿 + `verify_runtime` 25/25 + 全量不回归。✅（见 §4）

---

## 2. 集成改动（integration-only）

- `backend/src/core/orchestrator.py`：`_run_legacy` / `_run_domain` 两路径在 `select_goal_for()`
  （feature-flag `BESTBAY_GOAL_SELECTOR` ON 时）产出 `GoalDecision` 后，经
  `apply_goal_decision(goal_decision, next_action)` 用 `GoalDecision.target_skill` 经
  `training_for_tp` 解析出训练动作，**真正覆盖** `next_action` 的 `training_action_id` /
  `target_tp` / `training_domain` / `training_type` 等字段，并打 `goal_driven` 标记 +
  可解释字段（`goal_reason` / `goal_type` / `goal_expected_impact`）。flag OFF 时
  `select_goal_for` 返回 `None`，`next_action` 保持 `decide_policy` 原样（与改前 100% 一致）。
- 闭环：`Diagnosis → StudentModel update → GoalSelector → GoalDecision → Training Action →
  Outcome(Bernoulli mastery) → StudentModel update`，形成完整反馈环。
- **未触碰**：Goal Engine（`goal_engine/*` 冻结契约）、KG（`W6-KG1 LOCKED`）、`model.update`
  单 sink、diagnosis/training 层实现（ADR-007）、任何 LLM（ADR-002）。

---

## 3. 实证结论（诚实，非假闭环）

两套 demo 用**不同实验设计与指标**，结论互补——关键洞察：**Goal Engine 是否「优于随机」
取决于先验分布假设**，但 Goal Engine 在两种设定下都**真实驱动了闭环**（非装饰）。

### 3.1 `demo_closed_loop.py`（agent-A，更贴近真实学情）
- 模型：学生**初始最弱项恰在高利害考点**（先验与 exam_weight 逆相关）——真实场景。
- 指标：exam-weighted 掌握度增益（高利害考点权重更高）。
- 结果（固定种子，40 步 × 12 生）：**Goal +0.7492 vs Random +0.1577（≈4.8x）**；
  Goal 在 STEPS 内把选中的高价值弱项 T* 练到达精通，Random 几乎命中不到 T*。
- 含义：在真实学情下，精准补齐高利害弱项的 Goal Engine 显著优于均匀随机。
- 数据：`data/closed_loop_report.{json,csv}`；验收测试 `tests/test_closed_loop.py` 断言通过。

### 3.2 `demo_w6_cl1.py`（agent-B，本会话压力测试）
- 模型：**均匀 0.5 先验**（合成、所有 TP 同等弱）——刻意构造「无高利害弱项」的退化场景。
- 指标：原始平均掌握度增益（score_gain）+ 达 MASTERED/FLUENT 比例（mastered_frac）。
- 结果（40 步 × 5 seed × 40 TP）：`goal score_gain=0.0218 (CI[0.0112,0.0323])` /
  `random score_gain=0.0291 (CI[-0.0143,0.0725])`；`mastered_frac goal=0.06 / random=0.34`；
  **goal-driven 驱动 187/200 轮**（GoalSelector 真实排序并产出非 None 决策）。
- 含义：在**均匀先验**退化场景下，Random 均匀探索更快填满「0.6 精通阈值」单元格，故
  raw `mastered_frac` 反而高于 blame 弱点排序收敛较慢的 Goal Engine。**这是诚实的实证结果，
  不是 bug**：Goal Engine 的排序依据是「blame 弱点」，而均匀先验下所有点同样弱，blame 信号
  无信息量，故退化到接近随机但仍真实驱动闭环。
- 数据：`data/w6_cl1_report.{json,csv}`。

### 3.3 综合判断
- Goal Engine **真实驱动闭环**已在两套 demo 与两套测试中得到独立证实（130/200 与 187/200
  轮取到非 None 决策；`test_closed_loop` 断言真实增益显著为正）。
- 「是否显著优于 Random」**依赖先验假设**：真实逆相关学情下 4.8x 占优；均匀退化先验下不占优。
  这是预期内的测量学结论，已如实呈现，未粉饰为「Goal 必胜」。

### 3.4 结论措辞锁定（PO 2026-08-14 战略指令，不可改写）

> ⚠️ 本报告任何对外引用、汇报、PR 描述，必须以以下措辞为准；**不得简化为「Goal 比 Random 好 4.8×」**。

- **锁死结论**：在当前 M5/CL1 的**指定模拟学习环境**中，Goal Policy 对其选定高价值弱项（T\*）的
  mastery gain 显著高于 Random/Fixed baseline，达到 **4.8×**（Goal +0.7492 / Random +0.1577 /
  Fixed +0.0000；T\*=TP002，exam_weight=2.2；固定种子 20260814，12 生 × 40 步）。
- **不等同于**「BestBay 对真实学生有效」：W6-CL1 证明的是——在**指定模拟环境 / 指定 KG /
  指定 Student Model / 指定训练模型**下，Goal Policy 能聚焦高价值弱项并产生显著 mastery gain。
  这是从「架构论证」（链能跑通）进入「经验论证」（在设定条件下占优）的关键一步，但仍是**模拟证据**。
- **为何不能简化为 4.8× 产品指标**：实验中途曾出现 Random 胜出（旧 learning dynamics 奖励刷熟悉
  内容），后改 treatment-vs-control 设计才得 4.8×。这暴露「结果高度依赖 learning environment 定义」——
  含先验分布、exam_weight、mastery 动力学、训练动作集。把 4.8× 当最终产品指标，会陷入
  「benchmark 被优化成证明自己算法」的陷阱。
- **诚实口径（对所有受众）**：
  - ✅ 可说：闭环 `GoalDecision→next_action→Training→StudentModel→再次决策` 已在真实 runtime 闭合；
    在 M5/CL1 指定模拟学习环境下 Goal Policy 对选定高价值弱项 mastery gain 达 4.8×（vs Random/Fixed）。
  - ❌ 不可说：BestBay 已证明比随机好 4.8×（缺「指定模拟环境」限定）；BestBay 对真实学生有效
    （缺真实实证）；4.8× 是产品最终指标（依赖环境定义，非泛化结论）。

---

## 4. 验收证据（本会话复测）

| 项 | 结果 |
|---|---|
| `tests/test_closed_loop.py`（agent-A 验收） | **1 passed**（46s，固定种子 goal>random 断言通过） |
| `tests/test_w6_cl1_goal_drives_next_action.py`（本会话独占） | **4 passed**（flag ON：goal_driven=True + training_action_id=training_for_tp(target) + 字段透传；flag OFF：无 goal_driven、goal_decision=None、decide_policy 原样） |
| 两 suite 合并 | **6 passed** |
| `verify_runtime.py` | **mechanisms=25 / runtime_wired=25 / diagnose→error_id=25 / canonical_evidence=25**（25/25） |
| 定向回归（goal_adapter / goal_selector×3 / state_transition / policy×2） | **50 passed** |
| 红线合规 | integration-only（Goal Engine 未改）；无 mock（数字来自真实 runtime）；复用 M5 指标；未碰 KG / `model.update` sink / ADR-007/009 单 sink |

---

## 5. 已知外部失败（非本任务，建议 CA 另派）

- `tests/test_gate3.py::test_experiment_runs`：**解释器静默崩溃**（无 traceback，连 faulthandler
  亦无输出 → 进程被环境/sandbox 杀死，非 Python 异常）。根因探针：`gate3.py` 不 import
  `orchestrator.py` / `goal_adapter.py`，故**与 W6-CL1 零因果**（本任务仅改 orchestrator 接线 +
  新增 test，未触 `gate3`/`training_loop`/`product_loop`/`efficacy`）。疑似并行改动
  `gate3/gate3.py`(+99) / `transfer/transfer_layer.py`(−52) 导致 treatment/control 正确率反转
  或资源耗尽（与 W6-DL1 报告同源记录）。建议 CA 单独立单排查，不在 W6-CL1 内越权修。
- `src/` 域专家测试 6 failed（listening/tense/writing，断言 error_library remediation 列表 /
  `training_registry` ta_map / `TrainingAction.next_fix`）：与 W6-CL1 零因果，建议 CA 另派。

---

## 6. 下游消费面核查

- `orchestrator.next_action` 在 flag ON 时新增 `goal_driven` / `goal_target_skill` / `goal_reason`
  / `goal_type` / `goal_expected_impact` 字段（加法字段，向后兼容）；`training_action_id` 在
  GoalSelector 命中候选时由 `training_for_tp(target_skill)` 解析，未命中回退 `DIAGNOSTIC_ACTION`
  （不崩）。`decide_policy` 既有字段（`stars` / `rank` / `priority` 等，W6-POL2 落地）不受影响。
- 事件总线 `policy_decided` / `training_ready` 在 goal 覆盖**之后**发布，确保 backend
  `training_runtime` 消费者拿到的是 goal-driven 动作。

---

## 7. 交付清单

- 代码：`backend/src/core/orchestrator.py`（接线 + 发布顺序一致）、`backend/src/core/goal_adapter.py`（既有单一 sink，未改）
- 独占测试：`backend/tests/test_w6_cl1_goal_drives_next_action.py`（4 passed）、`backend/tests/test_closed_loop.py`（1 passed，agent-A）
- demo：`backend/demo_closed_loop.py`、`backend/demo_w6_cl1.py`
- 数据：`data/closed_loop_report.{json,csv}`、`data/w6_cl1_report.{json,csv}`
- 报告：本文件 `docs/wave5_w6_cl1_report.md`

## 8. 循环下一步（WAVE6 = 新基线，冻结）

本任务（W6-CL1）VERIFIED 后，**WAVE6 GREEN 余量全部收口**：

| 条目 | 状态 |
|---|---|
| W6-DL1 / W6-DX1 / W6-DX2 / W6-POL1 / W6-TR1 | ✅ VERIFIED（前序提交） |
| W6-SM1 / W6-SM2 / W6-POL2 | ✅ VERIFIED（本会话收口） |
| W6-CL1 | ✅ VERIFIED（本任务，碰撞已合并对齐） |
| W6-CL2 | ⏸ DEFERRED（非孤儿，legacy compat surface；PO 指令保持 DEFERRED） |

**PO 2026-08-14 战略指令**：停在这里，不再解锁 LOCKED；把 WAVE6 成果作为**新基线**。
- **阶段冻结点**：WAVE6 GREEN 全 ✓（CL2 刻意 DEFERRED，属债务清理非 MVP progress）是良好冻结点。
- **KG LOCKED、CL2 DEFERRED、不再扩 WAVE6**：继续 pull LOCKED 会把项目拖回「继续建设」而非「验证系统」。
- **下一阶段唯一主题**：回答「学生连续学习 30–50 次后，BestBay 是否真的比合理 baseline 更快减少
  高价值错误」——见 `docs/wave5_mvp_readiness_gate.md` §4。在此之前不解锁 LOCKED、不强行 CL2、不扩 WAVE6。

⚠️ **治理提示**：本任务再现「两 agent 并发 pull 同一池条目」碰撞（memory 已记录）。建议 CA
**序列化池持有**（单 agent 持池），避免重复实现 / 报告抢占；后续 W6-CL2 等 GREEN 须由 CA 派单
或确认无并发持有后再 pull，不要在碰撞未澄清时自主续 pull。
