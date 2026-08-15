# Goal Value Simulation — 收益模型模拟与评估

**Phase:** GoalSelector Phase 1 (post-consolidation) / ExamValue design validation
**Author:** B (Goal Engine Architect / Contract Reviewer)
**Date:** 2026-08-11
**Status:** SIMULATION ONLY — 未改动 selector / runtime / KG（符合任务约束）

---

## 0. 目的与边界

本任务的目标是 **离线模拟**：如果 GoalSelector 的打分中加入 `exam_value`（考试价值），
目标排序（Goal ranking）是否会改善。具体回答三个问题：

1. ranking 是否变化？
2. 是否优先「高考关键节点」（高考试频度 + 高分值影响）？
3. 是否会出现「低价值知识霸占」top-1 的情况？

**重点案例（用户指定）**：学生有两个弱点
- 弱点 **A**：低频、很难修复（recurring misconception）
- 弱点 **B**：高频、易提升
- 期望：系统在引入 exam_value 后应 **选择 B**。

**边界约束（本次严禁）**：
- ❌ 不改 selector（`strategy.py` / `contracts.py` / `common.py`）
- ❌ 不改 runtime
- ❌ 不改 KG schema
- ✅ 只做 simulation（独立 toy 公式 + MockKG，无真实 import）

---

## 1. 模拟方法

### 1.1 两套打分公式

```
CURRENT : score = mastery_gap + misconception + transfer
FUTURE  : score = mastery_gap × exam_value × transfer
```

其中 `exam_value`（仅考试侧，避免与 gap / transfer 重复计数）：

```
exam_value(TP) = ExamFrequency × ScoreImpact
ExamFrequency  = min(1.0, Σ exam_usage / 3.0)
ScoreImpact    = min(1.0, max(exam_usage) / 2.0)
```

> **设计说明**：真实的 ExamValue 模型（见 `docs/exam_value_model_design.md`）
> 完整式为 `ExamFrequency × ScoreImpact × StudentGap × TransferGain`，其中
> `StudentGap` 与 `TransferGain` 在本模拟里被**显式外提为独立乘子**
> （`mastery_gap` 与 `transfer`），以隔离「考试侧」贡献、避免重复计数。
> 本模拟只验证「加入考试侧价值」这一增量假设是否成立。

### 1.2 数据来源

- `MockKG`：仅实现模拟读取所需 5 个方法（`get_exam_weight` / `get_transfer_targets` /
  `get_prerequisites` / `get_unlocks` / `get_generated_edges`）。
- 合成学生画像：11 个 TP 的 batch（高/低考试价值 + 高/低 transfer 解耦组合）+ 40 个
  随机生成的稀疏弱点状态（seed=20260811）。
- 无任何对 `src/goal_engine/*` 或真实 KG 的 import —— 纯离线。

---

## 2. 重点案例（A vs B）结果

| 模型 | top-1 | 该节点 exam_value | score | 说明 |
|------|-------|------------------|-------|------|
| CURRENT | **TP_A**（低价值） | 0.0150 | 1.5000 | A 的 gap+misconception 高，霸占 top-1 |
| FUTURE  | **TP_B**（高价值） | 0.2612 | 0.1254 | 考试价值乘子把 B 推到首位 ✅ |

逐节点分数（focus case）：

```
CURRENT:  TP_A score=1.5000 (ev=0.0150)   <-- top-1 (低价值霸占)
          TP_B score=1.4000 (ev=0.2612)

FUTURE :  TP_B score=0.1254 (ev=0.2612)   <-- top-1 (正确选高价值)
          TP_A score=0.0015 (ev=0.0150)
```

**结论**：CURRENT 因 `misconception`（A 是 recurring 误解，confidence=0.8）+ 较大 gap，
把低频难修的 A 排到首位 —— 典型的「低价值知识霸占」。FUTURE 通过 `exam_value` 乘子，
正确翻转为高频易提升的 B。**符合用户期望。**

---

## 3. 聚合批处理结果（11 TP batch，n=40 合成状态）

### 3.1 被选节点的平均 exam_value

```
avg exam_value of chosen node:
    CURRENT = 0.025
    FUTURE  = 0.251
```

→ 引入 exam_value 后，被选节点的平均考试价值 **提升约 10×**，
证明系统显著向「高考关键节点」倾斜。

### 3.2 排序变化率

```
Ranking changed in 40/40 synthetic states (100%)
```

→ 在所有 40 个合成学生状态下，两套模型的 top-1 排序 **全部不同**。
exam_value 不是微调，而是对排序的**结构性重排**。

### 3.3 低价值霸占抑制（suppression case）

构造一个状态，其中高 transfer 的节点恰好是低考试价值 hub（`TPh2`），
同时存在高考试价值节点（`TPv1`，transfer 略低）：

```
current = TPh2   (low-ev hub, 靠高 transfer 上位)
future  = TPv1   (high-ev, 正确上位)   ✅ 且 future 永不把 zero-ev 节点排到 top-1
```

→ FUTURE 不会把 `exam_value=0`（`TPz1`）或接近 0 的低价值节点排到首位，
有效抑制了「低价值知识霸占」。

### 3.4 Batch 各节点 exam_value 分布（供复现）

```
TPv1 : 0.2612   TPv2 : 0.1204   TPv3 : 0.1067   (高价值)
TPh1 : 0.0017   TPh2 : 0.0037   (低价值 hub)
TPl1 : 0.0267   TPl2 : 0.0338   (中)
TPz1 : 0.0000   (零价值)
TPm1 : 0.0150   TPm2 : 0.0938   TPm3 : 0.0417   (中-低/中-高)
```

---

## 4. 对 brief 三个问题的回答

| 问题 | 回答 | 证据 |
|------|------|------|
| 1. ranking 是否变化？ | **是，且是结构性变化** | 40/40 合成状态排序全部改变 |
| 2. 是否优先高考关键节点？ | **是** | 被选节点平均 ev 0.025 → 0.251（≈10×） |
| 3. 是否出现低价值知识霸占？ | **CURRENT 有；FUTURE 已抑制** | focus case A 霸占 → B 上位；suppression case TPh2 → TPv1 |

**重点案例（A/B）结论**：FUTURE 模型正确选择 **B**（高频易提升），
满足用户「系统应该选择 B」的验收标准。✅

---

## 5. 结论

离线模拟强有力地表明：**在 GoalSelector 打分中加入 exam_value（考试价值），
能显著改善目标排序** —— 从「按 gap+misconception 堆砌」转向「优先高考试价值节点」，
并消除低价值知识霸占 top-1 的反模式。

本模拟是 **toy 公式验证**（仅 freq×impact 考试侧），用于证明方向正确。
要落到生产，需走以下路径（**不在本次范围**）：

1. **采用 Turn E 的完整 ExamValue 模型**：`ExamFrequency × ScoreImpact × StudentGap × TransferGain`，
   并应用 **floor 归一化**（`0.5 + 0.5×weight`）解决 20/40 TP 无 `transfer_targets`
   导致 `TransferGain` 硬乘为 0 的问题（见 `docs/exam_value_model_design.md` §Coverage）。
2. **接入真实 selector**：在 `common.py` / `strategy.py` 中把 exam_value 纳入
   `ScoreBreakdown`（新增 `exam` 维度或作为 weight 修饰），并补齐 parity test。
3. **阶段门控**：属于 Phase 2 Runtime integration 范畴，需冻结 owner 审批 +
   Phase 1（common.py + adapter + parity）已绿（68 passed）作为前置。

---

## 6. 交付物与测试

- `tests/test_goal_value_simulation.py` — 自包含模拟，5 个测试 **全部通过 (5 passed)**：
  - `test_focus_current_prefers_low_value_A` ✅ （验证 CURRENT 反模式存在）
  - `test_focus_future_prefers_high_value_B` ✅ （验证 FUTURE 修正）
  - `test_focus_ranking_changes` ✅
  - `test_future_top1_has_higher_exam_value` ✅ （avg ev 0.025 → 0.251）
  - `test_future_suppresses_zero_transfer_low_value` ✅
- 运行命令：
  ```
  cd D:/bestbay/backend
  python -m pytest tests/test_goal_value_simulation.py -q -s
  ```

**B 状态：standby。** 等待下一步授权（Phase 2 Runtime integration / ExamValue 真实接入）。
