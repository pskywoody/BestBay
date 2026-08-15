# GoalSelector Implementation Plan (Draft)

> 起草角色：Contract Reviewer（B，冻结守门人 / 契约边界审计员）
> 阶段：GoalSelector Implementation 前的**实施计划草案**（不实现）
> 前置 Gate：`docs/goal_selector_design_review.md` = **PASS_WITH_NOTES**
> 边界（已遵守）：❌ 未写 `select()` 实现 ❌ 未改 `contracts.py` ❌ 未接 Runtime/SRS/frontend ❌ 未改 KG loader ❌ 未 commit
> 状态：**Implementation Plan Draft: READY → Implementation: WAITING AUTHORIZATION**

---

## 0. 来自 Design Review 的未决依赖（须在进入 Phase 0 前裁决）

设计评审为 `PASS_WITH_NOTES`，以下 4 项是进入实现前必须澄清的 MUST-CONFIRM（详见 `goal_selector_design_review.md`）：

| # | 未决项 | 影响实现的点 |
|---|---|---|
| M1 | `get_unlocks` 去留 / 语义（stored field vs 反向投影；参考模型未调用） | 决定 `KGReadable` surface 是否含 `get_unlocks`；若保留为反向投影，新增计算逻辑 |
| M2 | 权重明确为「非契约、可调参考默认」 | 新 selector 可用不同权重，但须经 `weights_used` 自描述；仅 5 维结构为契约 |
| M3 | 参考实现 vs 契约标注（`knowledge_confidence` 计算、折扣乘式属参考实现） | 新 selector 可替换计算式，但须保留 3 层 confidence 与折扣**策略** |
| M4 | `transfer_targets` / `unlocks` 仅 20/40 覆盖的回退路径保留 | 新 selector 必须保留 `state.transfer` 回退（同 `contracts.py:272-275`） |

> 本计划默认 M1 取「保留 `get_unlocks` 但改为真正 prerequisite 反向投影并修正文档」或「从 surface 移除」二选一，待授权裁决；M2/M3/M4 在新代码中直接落位。

---

## 1. 文件修改范围预测

### 1.1 允许修改（未来实现阶段）

| 范围 | 具体文件（建议） | 说明 |
|---|---|---|
| GoalSelector 主实现模块 | `backend/src/goal_engine/selector.py`（**新增**） | 承载 `GoalSelector` 生产实现；`select(state, kg) -> Optional[GoalDecision]` |
| selection strategy | `backend/src/goal_engine/strategy.py`（**新增**） | 候选排序 / target TP 选择策略（替换 `reference_select` 的排序逻辑） |
| scoring adapter | `backend/src/goal_engine/scoring.py`（**新增**） | 封装 `contracts.py` 的 `score_candidate` / `candidate_pool`（只读复用），接入实时 `transfer_engine` |
| GoalDecision 构造逻辑 | 在 `selector.py` / `strategy.py` 内 | 用 `contracts.py` 的 `GoalDecision` / `ConfidenceBreakdown` dataclass 构造（不修改 dataclass 定义） |
| tests | `backend/tests/test_goal_selector_contract.py`（新增）<br>`backend/tests/test_goal_selector_scoring.py`（新增）<br>`backend/tests/test_kgreadable_mock.py`（新增） | 契约 / 评分行为 / KGReadable mock 测试 |

> 关键约束：新代码**只新增文件**，不修改 `contracts.py`。`score_candidate` / `candidate_pool` / `DEFAULT_WEIGHTS` / `KGReadable` 均从 `contracts.py` **只读 import**。

### 1.2 仅读依赖（import-only，禁止修改）

- `backend/src/goal_engine/contracts.py`（冻结）：`StudentState` / `GoalDecision` / `ConfidenceBreakdown` / `ScoreBreakdown` / `KGReadable` / `score_candidate` / `candidate_pool` / `DEFAULT_WEIGHTS`
- Goal Contract 冻结源：`docs/phase1.3.3_goal_engine_contract.md`、`docs/phase1.3.3_goal_contract_boundary_audit.md`、commit `745806b`
- `KGReadable` 接口 + 具体 provider `backend/src/knowledge_graph/graph.py`（`KnowledgeGraph`）
- v3.1 消费边界：`docs/goal_selector_kg_consumer_design.md`、`backend/data/unified_kg.schema.v3.1.json`（RATIFIED 3.1.0）

### 1.3 禁止修改

- ❌ `backend/src/core/runtime.py` / `Runtime`
- ❌ `backend/src/student_model/`
- ❌ `backend/data/unified_kg.schema.v3.1.json`
- ❌ `backend/data/unified_kg.schema.json`（v2）
- ❌ SRS / Spaced Repetition 模块
- ❌ frontend

---

## 2. 新增模块边界

### 2.1 数据流与职责图

```
StudentState  (来自 Runtime.summarize() 经 from_profile 构造，canonical 学生态)
      │
      │  仅读（输入）
      ▼
┌─────────────────────────────────────────────┐
│                 GoalSelector                 │
│  (backend/src/goal_engine/selector.py)      │
│                                             │
│  负责：                                      │
│   • candidate ranking   候选排序            │
│   • score aggregation   分数聚合            │
│   • confidence calc     置信度计算          │
│   • target TP selection 目标 TP 选择        │
│                                             │
│  不负责：                                    │
│   • misconception detection 误区检测        │
│   • diagnosis              诊断            │
│   • KG mutation            图谱写回        │
│   • exercise generation    出题            │
│   • UI presentation        界面呈现        │
└───────┬───────────────────────┬────────────┘
        │                       │
        │ 只读                  │ 只读
        ▼                       ▼
┌──────────────────┐   ┌────────────────────────┐
│   KGReadable     │   │   scoring pipeline      │
│  (readonly TP层) │   │  (封装 score_candidate  │
│  get_prereq/     │   │   + candidate_pool +    │
│  transfer/       │   │   transfer_engine 适配) │
│  exam_weight/    │   └───────────┬────────────┘
│  get_unlocks?/   │               │
│  generated_edges │               │
└────────┬─────────┘               │
         │                         │
         └───────────┬─────────────┘
                     ▼
              GoalDecision
       (target_skill / knowledge_path /
        reason / confidence /
        confidence_detail(3层) / horizon /
        goal_type / expected_impact /
        score_breakdown / weights_used /
        intervention_plan=None)
```

### 2.2 职责边界（锁定）

**GoalSelector 负责**：
- `candidate ranking`：对 `candidate_pool` 输出排序
- `score aggregation`：5 维 `ScoreBreakdown` 加权聚合（权重可经 `weights_used` 替换，结构不变）
- `confidence calculation`：保留 `ConfidenceBreakdown` 三概念（knowledge / diagnosis / action）
- `target TP selection`：输出单一 `target_skill`（tp_id）

**GoalSelector 不负责**（越界即违反 v3.1 `KG ⊃ GoalSelector` 不等式与冻结契约）：
- misconception detection → `core/misconception.py`（DetectedMisconception，瞬时态，禁入 selector）
- diagnosis → Orchestrator / Diagnostic Coach
- KG mutation → 任何写回（KGReadable 无写方法）
- exercise generation → 后续 pedagogical 模块（`intervention_plan` 在 1.3.3 恒 None）
- UI presentation → frontend

---

## 3. reference_select 替换路径

```
reference_select(state, kg)   [contracts.py, 参考实现，现生产路径]
        │
        │  (Phase 0-3 渐进替换)
        ▼
GoalSelector.select(state, kg) [selector.py, 生产实现]
        │
        ▼
GoalDecision
```

### 3.1 迁移阶段

| 阶段 | 动作 | 生产路径 | 验证 |
|---|---|---|---|
| **Phase 0** | 新增 `selector.py` + `strategy.py` + `scoring.py`；**`reference_select` 保留** | `reference_select` 继续 | 新 selector 与 `reference_select` 在固定 fixture 上**并行验证**（输出 parity） |
| **Phase 1** | contract test 对齐 | `reference_select` 继续 | `test_goal_selector_contract.py` 全部对齐 `contracts.py` 输出 schema；边界测试通过 |
| **Phase 2** | **feature flag 切换** | flag ON → 新 selector；OFF → `reference_select` | 灰度；回退只需翻 flag |
| **Phase 3** | `reference_select` deprecation | 新 selector | 标记 deprecated（保留一个 release 周期），不立即删除 |

### 3.2 替换禁止项

- ❌ **直接删除 `reference_select`**（须经 Phase 3 deprecation，保留回退能力）
- ❌ **修改 Goal Contract**（`contracts.py` 的 `GoalDecision` / `KGReadable` / `ConfidenceBreakdown` 定义冻结）
- ❌ **改 Runtime 输入结构**（`StudentState.from_profile()` 契约不变）

---

## 4. 测试策略

### 4.1 Contract tests（契约测试）

- 输入：`StudentState`（由 fixture 构造） + `KGReadable`（mock 或 `KnowledgeGraph`）
- 输出：断言为 `GoalDecision` 且 11 字段齐全；`confidence_detail` 三概念非空；`score_breakdown` 必填；`intervention_plan is None`
- 目标：新 selector 与冻结契约 100% 对齐（复用 `phase1.3.3_goal_contract_boundary_audit.md` 的 schema 清单）

### 4.2 Boundary tests（边界测试）

- **不读取 Word**：`KGReadable` mock 断言无 `word_id` 入参调用
- **不读取 Bug**：断言无 `bug_id` 入参调用；`misconceptions` 仅消费 `tp_ids`
- **不读取 Cluster**：断言无 `cluster_id` 入参调用
- **不写 KG**：`KGReadable` mock 无写回方法被调用（冻结边界 #5）
- 延续 T5 风格：新 selector 模块不 import `core.misconception.DetectedMisconception`

### 4.3 Regression tests（回归测试）

- **原 `reference_select` 行为基线保持**：固定 fixture parity 测试（同输入下 target_skill + 主要信号一致；允许因权重替换产生的可控偏差，须经 `weights_used` 可解释）
- **scoring 权重不漂移**：`DEFAULT_WEIGHTS` 结构（5 维、和=1.0）在契约测试中锁定
- **confidence 三层模型不变**：`ConfidenceBreakdown{knowledge_confidence, diagnosis_confidence, action_confidence}` 结构 + 语义不变

### 4.4 KG mock tests（KGReadable mock 测试）

- 模拟：`get_prerequisites` / `get_transfer_targets` / `get_exam_weight` / `get_unlocks`（若保留）/ `get_generated_edges`
- **epistemic discount 正确消费**：`get_generated_edges()` 返回 `conf=0.6` 的 AI 生成 prerequisite 边时，断言 `prereq_readiness` 与 `knowledge_confidence` 按折扣压低（对照专家边 `conf=1.0` 基线）
- 数据覆盖：`transfer_targets` / `unlocks` 仅 20/40 节点的回退路径（`state.transfer`）须被 mock 覆盖验证（M4）

---

## 5. 回滚点

| 回滚点 | 时机 | 状态 | 恢复动作 |
|---|---|---|---|
| **Rollback Point A** | 实现开始前 | `reference_select` 继续生产路径；新 selector 未启用 | 不部署新代码；生产无变化 |
| **Rollback Point B** | 并行验证阶段（Phase 0-1） | 保留 selector 代码；**feature flag OFF** | 翻 flag OFF → 立即回退到 `reference_select` |
| **Rollback Point C** | 生产切换后（Phase 2-3） | 新 selector 生产路径 | 恢复 `reference_select` adapter（flag OFF / 适配层切回）；新代码保留待 deprecate |

> 每个回滚点均**不破坏冻结契约**：rollback 仅切换 selector 实现，不改 `contracts.py` / Runtime / KG。

---

## 6. Gate

```
GoalSelector Design Review : PASS_WITH_NOTES   ✅ (docs/goal_selector_design_review.md)
        │
        ▼
Implementation Plan Draft : READY             ✅ (本文档)
        │
        ▼
Implementation            : WAITING AUTHORIZATION
```

**进入实现前的待办（非阻塞，但建议先决）**：
1. 裁决 M1–M4（见 §0）
2. 授权 Phase 0（新增 `selector.py` / `strategy.py` / `scoring.py` + 3 个测试文件）
3. 确立 feature flag 机制（Phase 2 切换用）

---

## 停止点

本计划为**只读起草**，已完成。未写任何 `select()` 实现、未改 `contracts.py`、未接 Runtime/SRS/frontend、未改 KG loader、未 commit。等待实现授权（及 M1–M4 裁决）。B 回到 standby。
