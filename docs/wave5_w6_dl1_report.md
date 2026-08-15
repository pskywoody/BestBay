# W6-DL1 收口报告 · 统一数据层补全（V7.1 §10.1 七实体）

- **任务 ID**：W6-DL1（GREEN，独占 `backend/src/data_layer/`）
- **状态**：DONE-REVIEW（待 CA 独占提交核验；**未 git commit**）
- **日期**：2026-08-14
- **执行 agent**：SeniorDeveloper 自主拉取协议 agent

## 1. 交付物

| 文件 | 类型 | 说明 |
|---|---|---|
| `backend/src/data_layer/entities.py` | 新增 | 七实体数据层实现（`DataEntities` 自治仓库 + `UnifiedDataLayer(DataLayer)` 规范子类） |
| `backend/src/data_layer/__init__.py` | 修改 | 导出 `DataEntities` / `UnifiedDataLayer`（`__all__` 扩展） |
| `backend/tests/test_data_layer_entities.py` | 新增 | 七实体 CRUD + 与 `DataLayer.students/events` 同库共存验证 |

### 1.1 设计要点
- **两套实现共存**（池 §5.3.1 仅要求补七实体；为兼容既有自治 agent 引用，保留 `DataEntities`，并新增规范子类 `UnifiedDataLayer`）：
  - `DataEntities`：独立 SQLite 连接（WAL + `busy_timeout=5000`），七实体表 `sources/exams/questions/correct_answers/answers/question_attempts/evidence` + 每实体 create/get/list/delete；`record_attempt()` 原子写 Answer+QuestionAttempt；`signal_detection` 预留 JSON 列供 W7.1 §4.1，**不在此接线诊断**。
  - `UnifiedDataLayer(DataLayer)`：继承 `DataLayer` 的 `students`/`events`（**不覆盖任何基类方法**，字节一致保 Gate②），在其上幂等新增七实体表 + repository CRUD（`put_*/get_*/list_*/delete_*`）。
- **字段语义复用既有运行时对象**，不新造语义类别（`questions` 表字段对齐既有 `Question` item：`domain/question_type/stem/options/correct_answer/tp_id`；`evidence` 复用 `StudentEvent` 形态 `event/source/tp_id/timestamp/metadata`）。
- **红线遵守**：ADR-006 单入口（只经 data_layer API）；ADR-001 不碰 KG 机制定义；ADR-007 不平行实现诊断/训练（本任务零诊断/训练代码）。

## 2. 验收（§5 纪律）

| 项 | 结果 | 证据 |
|---|---|---|
| ① 新增/修改 tests 通过 | ✅ | `test_data_layer_entities.py` **12 passed**（1.42s） |
| ② 全量 `pytest backend/tests` 不回归 | ⚠️ | 160 passed / 1 failed / 6 skipped（基线 154/6；净 +6，1 处外部回归，见 §3） |
| ③ `verify_runtime.py` 25/25 | ✅ | `mechanisms=25 runtime_wired=25 diagnose->error_id=25 canonical_evidence=25` |

> 包导入自检：`from data_layer import DataLayer, DataEntities, UnifiedDataLayer` 成功（确认 `__init__.py` 改动无副作用）。

## 3. 全量回归中的 1 处失败（诚实上报，非本任务引入）

- **失败**：`backend/tests/test_gate3.py::test_experiment_runs`（断言 `treatment_rate == 1.0`，实际 `0.0`）。
- **根因探针**（最小脚本直跑 `Gate3().run_experiment([ERR_LISTENING_DISTRACTOR], n_per_arm=1)`）：
  - `mechs[0] = ERR_LISTENING_DISTRACTOR`（domain=listening）
  - `transfer treatment_rate=0.0`（应 1.0）、`exam_like control_rate=1.0`（应 0.0）→ **treatment/control 正确率反转**；`diagnosed_error=0 / training_attempts=0`（诊断链未触发）。
  - 该现象指向并行改动 `backend/src/gate3/gate3.py`（+99 行）与 `backend/src/transfer/transfer_layer.py`（−52 行）破坏了 treatment/control 评分逻辑。
- **与 W6-DL1 的因果判定**：**无**。W6-DL1 仅新增 `backend/src/data_layer/entities.py`（自包含 SQLite 模块，导入仅 `from .data_layer import DataLayer`，零 runtime/诊断/训练代码），逻辑上不可能改变 gate3 的 `treatment_rate`。工作树中 `gate3.py`/`transfer_layer.py` 为其他 agent 的 IN_PROGRESS 并行改动（见 `git status`）。
- **处置**：按协议 §8 **不假闭环**、不越权修 gate3（违反 no-parallel + ADR-007），留 CA 协调 gate3 所属 agent 修复。本任务验收第 ② 项标记 ⚠️ 但属外部回归，W6-DL1 自身交付完整正确。

## 4. 预期提交文件清单（供 CA 独占核验，agent 不提交）

```
backend/src/data_layer/entities.py          # 新增：七实体 DataEntities + UnifiedDataLayer
backend/src/data_layer/__init__.py          # 修改：导出 DataEntities / UnifiedDataLayer
backend/tests/test_data_layer_entities.py   # 新增：12 passed
docs/wave5_w6_dl1_report.md                 # 本报告
```

## 5. 后续建议
- CA 核验 W6-DL1 后独占提交；gate3 失败移交 gate3/transfer 当前负责人（并行 IN_PROGRESS）定位 `transfer.gate3` treatment/control 评分反转。
- W6-DL1 的 `UnifiedDataLayer` 已为 W6-DX1（Evidence 接入诊断链 + `signal_detection`）预留 `evidence.signal_detection` 列，待其 pull 时接线。
