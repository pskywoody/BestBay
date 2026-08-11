# 百思背 BestBay

> **BESTBAY = 高考收益最大化学习 OS（Gaokao Score-Gain-Maximizing Learning OS）**

百思背（BestBay）不是通用 AI 教育平台，而是一台**高考英语收益优化引擎**：以认知诊断刻画学生的薄弱考点（Bug / Misconception），以统一知识图谱（KG v3.1）建模考点间的先修与迁移关系，以认知目标选择器（Cognitive Goal Selector）在每次作答后算出**下一个最优学习目标**，把有限的练习时间投向**期望提分收益最高**的考点。

> **顶层目标（防止丢失）**：本仓库的一切工程决策都服务于一个目标——**最大化单位学习时间的期望提分（Expected Score Gain / Time）**。任何偏离该目标的"加功能 / 堆内容 / 做聊天"都不在范围内。

---

## 项目使命

**BESTBAY = 高考收益最大化学习 OS。**

- **收益优化引擎，而非内容平台**：不追求题量、不堆叠功能，只回答——"此刻该练哪一个考点，才能让高考英语分数涨得最多"。
- **认知诊断驱动**：每次作答被转化为可计算的认知状态（掌握度 / 根因考点 / 错误模式），而非简单的对/错标签。
- **动态规划**：学习目标随学生状态与图谱拓扑实时重算，而非固定课表或人工排程。
- **可解释、可审计**：目标选择基于冻结的 `GoalDecision` 契约（5 维信号 + `weights_used` 自描述），每个推荐都可追溯。

---

## 收益函数

```
目标（顶层优化对象）：

        Expected Score Gain
    ──────────────────────────
              Time

即「单位练习时间的期望提分」最大化。
```

**展开模型**：

```
Expected Score Gain = P(success) × Score Value × Transfer Benefit − Learning Cost
```

- **Score Value（高考分值价值）**：该目标考点（TP）在高考中所对应题型 / 考点的分值权重（来自 KG `get_exam_weight`）。
- **P(success)（学生修复概率）**：学生在给定状态下修复该考点的概率，由掌握度、误区置信度、根因可达性综合估计。
- **Transfer Benefit（跨题型迁移收益）**：修复该 TP 后对其下游 TP 的迁移增益（"学会一个，带动一片"），来自实时迁移引擎 `state.transfer` / KG `transfer_targets`。
- **Learning Cost（时间成本）**：掌握该 TP 所需的练习时长（对应策略层 `duration_min`）。

将 `Learning Cost` 显式作为分母，即得到顶层目标 `Expected Score Gain / Time`——追求**每单位练习时间的最大期望提分**。`Transfer Benefit` 使选择器偏好"枢纽型"考点，而非孤立高频点；`Learning Cost` 作为减项，天然抑制投入产出比低的目标。

---

## 当前架构

```
Knowledge Graph（KG v3.1：TP 先修 / 迁移 / 考频权重，RATIFIED）
   │
   ▼
Student Model（掌握度 / 根因 / 错误模式 → StudentState）
   │
   ▼
Goal Engine（Cognitive Goal Selector：KGReadable TP-only → GoalDecision）
   │
   ▼
Runtime（编排诊断 → 目标 → 策略；对外暴露目标）
   │
   ▼
Transfer（实时迁移信号 state.transfer；兜底 KG transfer_targets）
   │
   ▼
Adaptive Training（围绕 Next Best Target 的练习 / 干预 → Score Gain）
```

**关键边界（已冻结）**：
- `GoalSelector` 的 KG 消费面严格 = {TP}，只读 `KGReadable` 5 方法；不读 `Word` / `Cluster` / `Bug` 节点，Misconception 仅经 `StudentState` 流入（保持 `KG ⊃ GoalSelector`）。
- `GoalDecision` 为冻结输出契约（`goal_engine/contracts.py`）；目标决策唯一归属 `goal_engine`，Runtime / Learning Policy / Diagnosis / Transfer 均不决定学习目标。
- `reference_select` 经三阶段（adapter → feature-flag fallback → deprecate/remove）迁移为 `CognitiveGoalSelector`，禁止直接删除。

---

## Agent 分工

| Agent | 角色 | 职责 |
|---|---|---|
| **A**（engineering） | KG / Boundary Owner | KG Protocol v3.1 权威；`KGReadable` 只读契约；Word-TP mapping；边界评审 |
| **B**（engineering） | GoalSelector Owner | `goal_engine` 实现；`reference_select` 迁移；ADR-GOAL 系列；M1–M4 闭合 |
| **C**（engineering） | Runtime / Learning-loop Owner | Runtime 集成；`decide_policy` 替代；Transfer / GoalState 持久化；单入口 |
| **D**（vocabulary） | Vocabulary Coach / Knowledge Content Architect | 词↔考点映射（triggers）；词汇 KG 内容建设；Word-TP pilot |
| **E**（architecture） | System Architect / Freeze Gate | 系统级架构；ADR；冻结门；阶段裁决；本 README 顶层目标守门 |

> 并行不冲突：A 守 KG 边界、B 守 GoalSelector 边界、C 守 Runtime / 学习闭环、D 守词汇内容、E 守系统顶层目标。唯一交叉面 = `GoalSelector.select(state, kg)` 接口（冻结于 `contracts.py`）。

---

## 当前里程碑

### 已完成（✅）

- **Phase 1B Trigger Coverage** ✅ —— Word-TP 触发覆盖（pilot 10 条 + coverage 报告）。
- **Runtime Adapter** ✅ —— `goal_adapter.py` 将 `CognitiveGoalSelector` 接入 Runtime 编排，对外暴露目标。
- **Transfer Adapter** ✅ —— `transfer_adapter.py` 提供实时迁移信号 `state.transfer`，KG `transfer_targets` 兜底。
- **Transfer Runtime Wiring** ✅ —— `transfer_runtime_adapter.py` 将 Transfer 信号接入 Runtime 闭环。

### 未完成（⏳）

- **Exam Value Model** —— 高考分值价值模型尚未精确化（`Score Value` 仍用参考权重，需按真实卷面分值校准）。
- **Real Transfer Evidence** —— 真实迁移收益证据尚未采集验证（Transfer Benefit 仍基于结构迁移边，缺实证）。
- **BESTBAY_OS routing** —— 统一入口 / OS 路由未裁决（单入口 ADR-006 待冻结；`backend/main.py` vs `backend/src/main.py` 双入口待收敛）。

---

## 核心闭环

```
Answer Data（作答数据）
   │
   ▼
Bug / Misconception Diagnosis（考点错误 / 误区诊断）
   │
   ▼
Student Model（学生模型：掌握度 / 根因 / 错误模式累积）
   │
   ▼
Knowledge Graph（统一知识图谱 v3.1：TP 先修 / 迁移 / 考频权重）
   │
   ▼
Goal Engine（认知目标选择器：候选生成 → 评分 → 选 T）
   │
   ▼
Next Best Learning Target（下一个最优学习目标 = 单一 TP）
   │
   ▼
Score Gain（高考英语提分）
```

闭环在每次作答后重跑：诊断更新学生模型，图谱约束目标空间，Goal Engine 产出 `GoalDecision`，训练作用于该目标，下一次作答再以新的 `Score Gain` 反馈回模型。

---

## 非目标（明确不做）

为避免定位漂移，BestBay **明确不是**：

- **不是聊天机器人** —— 不提供对话、陪聊、答疑闲聊；所有交互服务于诊断与目标执行。
- **不是内容推荐平台** —— 不推荐文章 / 视频 / 课程；不经营内容库流量。
- **不是泛教育 SaaS** —— 不覆盖多学科、不提供班级管理 / 教务 / 直播；只聚焦**中国高考英语**这一垂直收益场景。

---

## 实现分层（SRS / 专家系统 / Runtime）

```
表现层(Flutter) ──Fact──▶ 决策层(专家系统) ──schedules──▶ 学习层(SM-2)
        ▲                      ▲                            │
        └──── 弹窗 / 调度指令 ──┘                            ▼
                      数据层(词簇 + 规则 + 知识库)       复习队列
```

| 层 | 说明 |
|---|---|
| 数据层 | 116 词簇 + `rules_v1.json`（23 条专家规则）+ 混淆对知识库 + `unified_kg.schema.v3.1.json` |
| 感知层 | 每次作答采集 `Fact`（current_word / action / dwell_time / context / historical_behavior） |
| 决策层（专家系统） | `rule_matcher` → `cascade_processor` → `VariableResolver` → `schedule_dispatch` |
| 学习层 | `srs_scheduler`（SM-2）+ `weekend_pack`（急救包） |
| 表现层 | Flutter 双 Tab：击杀（盲操清词）/ 军火库（词簇进度） |

---

## 特性

- **盲操消除模式**：全屏黑底、左右滑判定「会了 / 不会」，适合碎片时间刷词。
- **词簇化记忆**：116 个高考核心词簇（必修一 / 二 / 三），覆盖高频核心词与多音词。
- **专家系统诊断**：23 条专家规则（D 考点 / S 多音词 / C 混淆对 / P 行为 / G 语法），单次作答多维诊断。
- **认知目标选择**：基于 KG v3.1 + StudentState 的 `Cognitive Goal Selector`，输出可审计的 `GoalDecision`。
- **间隔重复 + 急救包**：SM-2 调度器 + 周末急救包（按遗忘风险排序，番茄钟达标判定）。
- **多端发音**：单词 TTS 含多音词 SSML 音素防御。

---

## 技术栈

- **后端**：Python 3 + FastAPI（决策层引擎，`POST /api/v1/engine/judge`）；v4 Runtime（`core/runtime` + `core/orchestrator`）承载诊断—目标—策略闭环。
- **学习层**：Python（SM-2、急救包）。
- **认知核心**：`knowledge_graph`（KG v3.1）、`student_model`、`goal_engine`（冻结契约 + 选择器）、`diagnosis_engine`、`learning_policy`、`transfer_engine`。
- **前端**：Flutter / Dart（强制深色、全屏盲操）。
- **数据**：JSON 词簇库 + 规则库 + `unified_kg.schema.v3.1.json`（RATIFIED 3.1.0）。

---

## 目录结构

```
bestbay/
├── backend/                  # 决策层引擎（FastAPI）+ 单测
│   ├── main.py               # /api/v1/engine/judge + /api/v1/srs/* 入口
│   ├── src/
│   │   ├── core/             # runtime / orchestrator / session / event_bus / memory_projection / goal_adapter / transfer_adapter / transfer_runtime_adapter
│   │   ├── student_model/    # models / repository / history / cognitive_memory / misconception
│   │   ├── knowledge_graph/   # graph(KGReadable 实现) / schema / resolver / validator / domain
│   │   ├── goal_engine/       # contracts(冻结) / common / selector / strategy / scoring
│   │   ├── learning_policy/   # engine(decide_policy) / selector / schemas
│   │   ├── diagnosis_engine/  # service / evidence / bug_matcher / mastery_updater
│   │   └── transfer_engine/   # rules / calculator / analyzer / models
│   ├── data/                 # 词簇库 + 规则库 + knowledge_graph.json + unified_kg.schema.v3.1.json
│   ├── scripts/              # KG 升级 / QA 脚本（维护资产）
│   └── tests/                # 回归 + 契约保护测试
├── engine/                   # 决策引擎早期原型（未接入）
├── data/                    # 顶层数据（词簇库 + 规则库 + 知识库）
├── frontend/                # Flutter 应用（lib/ 含击杀页 / 军火库 / 诊断弹窗 / TTS）
├── kg_pipeline/              # KG 构建流水线
├── docs/                    # 规格说明、架构审计、设计评审、项目说明文档
└── tests/                   # 学习层单测
```

---

## 快速开始

### 后端（决策层引擎）

```bash
cd backend
pip install fastapi uvicorn pydantic
uvicorn main:app --reload --port 8000
# 健康检查：GET  http://localhost:8000/health
# 诊断接口：POST http://localhost:8000/api/v1/engine/judge
```

### 前端（Flutter）

```bash
cd frontend
flutter pub get
flutter run          # 需要 Flutter 3.19+ SDK 与目标设备
```

> 当前前端源码已完成，但需在具备 Flutter SDK 的环境编译 / 真机验收（详见 `docs/device_test_report.md`）。

---

## 测试

- 后端自动化：**32 测试全绿**（rule_matcher 16 + cascade 5 + engine_api 6 + 规则矩阵 4 + 语法 6）
- QA 验收：`docs/qa_test_report.md` 16/16 PASS

---

## 文档

- [`docs/项目说明文档.md`](docs/项目说明文档.md) — 项目现状 + 专家系统提分协同设计（会诊 / 闭环 / 归因 / 跨场域协同）
- [`docs/system_architecture_audit.md`](docs/system_architecture_audit.md) — 系统级架构审计与下一阶段路线
- [`docs/goal_system_architecture_decision.md`](docs/goal_system_architecture_decision.md) — Goal 决策子系统架构收敛设计（ownership / 内部结构 / 契约边界 / reference_select 迁移 / M1–M4 / ADR）
- [`docs/goal_selector_kg_consumer_design.md`](docs/goal_selector_kg_consumer_design.md) — GoalSelector KG 消费边界设计（TP-only）
- [`docs/kg_protocol_v3_1_ratification.md`](docs/kg_protocol_v3_1_ratification.md) — KG Protocol v3.1 ratification
- [`docs/architecture_freeze_decision.md`](docs/architecture_freeze_decision.md) — 架构冻结决策（A/B/C/D/E 并行工作规则）
- [`docs/vocabulary_kg_construction_plan.md`](docs/vocabulary_kg_construction_plan.md) — 词汇 KG 建设方案（Agent D）

---

## 许可

仅供学习与研究使用。
