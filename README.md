# 百思背 BestBay

> 面向高考英语的「盲操消除式」词汇 + 语法诊断学习 App。

百思背（BestBay）用 SM-2 间隔重复把高考核心词簇刻进长期记忆，并用一套规则引擎（**专家系统**）在每次作答时做「专家级」考点诊断，把薄弱点自动调度回复习队列，形成「诊断 → 复习 → 再诊断」的闭环。

## 特性

- **盲操消除模式**：全屏黑底、左右滑判定「会了 / 不会」，适合碎片时间刷词。
- **词簇化记忆**：116 个高考核心词簇（必修一 / 二 / 三），覆盖高频核心词与多音词。
- **专家系统诊断**：23 条专家规则（D 考点 / S 多音词 / C 混淆对 / P 行为 / G 语法），单次作答多维诊断。
- **间隔重复 + 急救包**：SM-2 调度器 + 周末急救包（按遗忘风险排序，番茄钟达标判定）。
- **多端发音**：单词 TTS 含多音词 SSML 音素防御。

## 架构

```
表现层(Flutter) ──Fact──▶ 决策层(专家系统) ──schedules──▶ 学习层(SM-2)
        ▲                      ▲                            │
        └──── 弹窗 / 调度指令 ──┘                            ▼
                      数据层(词簇 + 规则 + 知识库)       复习队列
```

| 层 | 说明 |
|---|---|
| 数据层 | 116 词簇 + `rules_v1.json`（23 条专家规则）+ 混淆对知识库 |
| 感知层 | 每次作答采集 `Fact`（current_word / action / dwell_time / context / historical_behavior） |
| 决策层（专家系统） | `rule_matcher` → `cascade_processor` → `VariableResolver` → `schedule_dispatch` |
| 学习层 | `srs_scheduler`（SM-2）+ `weekend_pack`（急救包） |
| 表现层 | Flutter 双 Tab：击杀（盲操清词）/ 军火库（词簇进度） |

## 技术栈

- **后端**：Python 3 + FastAPI（决策层引擎，`POST /api/v1/engine/judge`）
- **学习层**：Python（SM-2、急救包）
- **前端**：Flutter / Dart（强制深色、全屏盲操）
- **数据**：JSON 词簇库 + 规则库

## 目录结构

```
bestbay/
├── backend/            # 决策层引擎（FastAPI）+ 单测
│   ├── main.py         # /api/v1/engine/judge 入口
│   └── src/            # rule_matcher / cascade_processor / schedule_dispatch
├── src/                # 学习层（srs_scheduler / weekend_pack / cluster_adapter）
├── data/               # 词簇库 + 规则库 + 知识库
├── frontend/           # Flutter 应用（lib/ 含击杀页 / 军火库 / 诊断弹窗 / TTS）
├── docs/               # 规格说明、测试报告、项目说明文档
├── engine/             # 决策引擎早期原型
└── tests/              # 学习层单测
```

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

## 测试

- 后端自动化：**32 测试全绿**（rule_matcher 16 + cascade 5 + engine_api 6 + 规则矩阵 4 + 语法 6）
- QA 验收：`docs/qa_test_report.md` 16/16 PASS

## 文档

- [`docs/项目说明文档.md`](docs/项目说明文档.md) — 项目现状 + 专家系统提分协同设计（会诊 / 闭环 / 归因 / 跨场域协同）

## 许可

仅供学习与研究使用。
