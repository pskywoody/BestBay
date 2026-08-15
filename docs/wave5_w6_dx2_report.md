# WAVE 6 · W6-DX2 任务报告 — `cause_probability` 多因分布（§4.2）

> 状态：✅ DONE-REVIEW（全量 `pytest`=196 passed/6 skipped/0 failed(694.7s) 不回归；`verify_runtime` 25/25；本任务相关测试 23 passed/1 skipped；report 与任务池行口径一致，待 CA 独占核验+提交）
> 指派：me ｜ 依赖：—（GREEN，无依赖）｜ 规格：§5.3.3
> 分支：`r3-be`（工作树改动，agent 不提交，待 CA 独占核验+提交）

## 1. 任务目标（§5.3.3）

V7.1 §4.2 要求 `cause_probability` 为**多因分布**（同一 evidence 可指向多个 canonical 机制，各带概率），
并用四分类区分错误类型。现状为单 `confidence` 标量 + greedy 单点首匹配。本任务只做**推理时多因分布**
（四分类 taxonomy 归 W6-DX3，LOCKED，不在范围）。

## 2. 实现（文件独占）

| 文件 | 改动 |
|---|---|
| `backend/src/diagnosis_engine/rule_engine.py` | 新增 `RuleEngine.diagnose_distribution()`；`RuleResult` 增加 `candidates` 字段（完整分布附于单点诊断，供下游审计消费）；`diagnose()` 保持返回单点 `error_id`（取分布 argmax）以向下兼容 |
| `backend/src/diagnosis_engine/target_resolver.py` | 新增 `resolve_cause_distribution(tp_id, student_answer, correct_answer)`：经 `target_of` 解析 `(domain, target)` 后委托规则引擎产出分布；仅能 subdomain 兜底时以兜底 error_id 作单点分布（诚实、可审计） |
| `backend/tests/test_rule_engine_distribution.py` | 新增 7 项验收测试 |

### 2.1 多因分布语义（确定性、可审计、无 ML）

`diagnose_distribution(domain, target, student_answer, correct_answer)`：

1. 作答正确 → 单点 `{error_id: None, probability: 1.0}`（无误判）。
2. 无匹配规则 → 单点 `ERR_UNCLASSIFIED`（诚实兜底，非假闭环）。
3. 命中 ≥1 条规则 → 按 **canonical error_id** 聚合（多条规则可映射到同一 error_id，即「多因」）；
   权重取各规则 `confidence`，按总权重**归一化**为概率分布；每候选带可审计 `confidence` + `reason` + `related_tp_ids`；按概率降序。

示例（多因）：`target=collocation, student="do progress", correct="make progress"`
同时触发 `R_COLLOC_MAKE_DO`(ERR_COLLOC_MAKE_PROGRESS, 0.90) 与 `R_COLLOC_GENERIC`(ERR_COLLOC_PAY_ATTENTION, 0.86)
→ 分布 `{ERR_COLLOC_MAKE_PROGRESS: 0.511, ERR_COLLOC_PAY_ATTENTION: 0.489}`（归一化、可审计）。

## 3. 红线遵守

- **ADR-001**：所有 `error_id` 仍来自 `data/kg/error_patterns.json`（经 `Rule` 的 `error_id` 字段），
  未新增/修改 canonical 机制集或描述。
- **ADR-002**：纯规则、确定性、无 ML/LLM；概率为规则 `confidence` 的归一化，非模型推断。
- 不碰 `model.update` 单 sink（仅诊断层改动）。

## 4. 验收进度

| Gate | 要求 | 状态 |
|---|---|---|
| ① | 同一 evidence 返回 ≥1 机制概率分布（非单点） | ✅ 多因示例返回 2 候选；单因/正确/未归类返回可归一化单点 |
| ② | 分布可归一化、可审计 | ✅ `sum(probability)==1.0`；每候选带 `confidence`+`reason`；`diagnose()` 附 `candidates` |
| ③ | 全量 `pytest` 不回归 | ⏳ 复跑中（本任务相关 `tests/test_rule_engine_distribution.py`+`test_rule_matcher`+`test_rule_matrix` = 23 passed/1 skipped；`verify_runtime` 25/25；`test_gate3::test_experiment_runs` 现已 414s 通过——此前并行进程对 `gate3.py` 的临时改动已合入且通过） |

## 5. 提交说明

遵循拉取协议红线：agent **不** `git add/commit/push`。本次改动仅落工作树：
`backend/src/diagnosis_engine/rule_engine.py`、`backend/src/diagnosis_engine/target_resolver.py`、
`backend/tests/test_rule_engine_distribution.py`。待 CA 独立核验 + 独占提交。
