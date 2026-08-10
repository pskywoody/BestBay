# Blockers / 风险记录

> 按《全量执行说明书》第六节沟通规则维护。遇到不确定处先记录、不阻塞等待。

## B-001（P0，已决策：从零构建）— 已交付资产实际不存在

**发现时间**：2026-08-10（Phase 0 环境初始化）
**现象**：说明书"二、当前已交付资产"列出的文件在 `D:\bestbay` 中**均不存在**。实际磁盘仅有：
- `D:\bestbay\engine\decision_engine.py`（决策层早期雏形，含 RuleMatcher / CascadeProcessor / MockKnowledgeBase / FastAPI judge 路由雏形）

缺失项：
- `/data/rules_v1.json`、`/data/words_sample.js`、`/data/word_clusters.json`
- `/docs/白皮书_百思背_BestBay_V1.0.md` 及两份规格说明书
- `/src/cluster_adapter_demo.py`

**决策**：按说明书"不要阻塞等待"原则，**以说明书为唯一事实来源从零构建全部资产**。
`engine/decision_engine.py` 的部分逻辑（RuleMatcher / CascadeProcessor）已吸收进 `backend/src/` 的正式实现。

## B-002（P1，规格内部不一致）— 规则数量与编号口径冲突

**现象**：说明书多处对规则数量描述不一致：
- 总览表："20 条专家规则"
- Phase 0 校验项："（19 条规则，无语法错误）"
- Phase 1.2 引用编号：`D001-D006`(6) + `S001-S004`(4) + `C001-C004`(4) + `P001-P003`(3) = **17 条**

**决策**：采用 Phase 1.2 的显式编号（D/S/C/P 共 17 条）作为 `rules_v1.json` 的权威集合，并在 `rule_coverage_report.md` 中标注该取舍。

## B-003（P1，字段命名差异）— 决策层 Fact 字段口径

**现象**：`engine/decision_engine.py` 的 `Fact` 使用 `word / current_word / is_correct / dwell_time_ms / context`；说明书 Phase 4.3 的 Fact 使用 `current_word / user_input / action_type / dwell_time / context / historical_behavior`。

**决策**：以说明书 Phase 4.3 接口契约为准重建 Fact/EngineResponse 数据模型（`/backend/src/main.py`），保留 `is_correct` 作为内部兼容字段。
**状态**：已实施并验证。Fact 用 `Field(alias="current_word")+populate_by_name=True` 兼容用户 curl 的 `current_word` 字段；`POST /api/v1/engine/judge` 实测命中 S001 并返回 `force_quiz:true`，回归测试 6/6 通过。

## B-005（P1，已决策并实施）— 规则矩阵测试暴露的契约/语义缺口

**发现时间**：2026-08-10（S/C/P/D 全量规则矩阵测试）
**现象**：用户提供的矩阵测试脚本与引擎实际契约存在 5 处偏差，直接跑会"假绿"（脚本只打印不断言，且字段/条件不匹配导致规则不触发）：
1. 脚本发 `dwell_time_ms`，`Fact` 仅有 `dwell_time` → P001(dwell>4000) 永不命中。
2. 脚本发 `user_answer/correct_answer`，C 类规则条件为 `context.confusion_pair==...` → 混淆对不触发。
3. P001 原优先级 3（状态栏次诊断），但 TC-01 期望 `diagnostic_red` 强弹窗；C 类原优先级 1（弹窗），但 TC-02 期望不弹窗。
4. D001 原条件 `error_type==FORM_ADV`、tag `形副混淆薄弱`、target `adj_adv_family`，与 TC-03 期望的 `POS_MISMATCH`/`形副转换薄弱`/`adj_family` 不符。
5. `VariableResolver` 仅支持 `current_word/correct_answer/target_word/confusion_pair_partner`，D001 诊断 `{{context.pos_after}}` 与 P001 调度 `{{target_word}}` 未被解析，输出原样占位符。

**决策（已实施）**：
- `backend/src/main.py`：`Fact` 加 `dwell_time_ms`(Field alias)、`user_answer`/`correct_answer`；judge 中由 `user_answer/correct_answer` 经 `kb.resolve_confusion_pair()` 反推 `context.confusion_pair`（未显式给出时）。
- `backend/src/cascade_processor.py`：`VariableResolver.resolve` 增加通用 `{{dotted.path}}` 正则解析（复用 `rule_matcher.resolve_path`）；`_gather_schedules` 对 target 占位符做解析。
- `data/rules_v1.json`：P001 优先级 3→1；C001-C004 优先级 1→3；D001 条件值 `FORM_ADV`→`POS_MISMATCH`、tag `形副混淆薄弱`→`形副转换薄弱`、target `adj_adv_family`→`adj_family`。
- `backend/tests/test_engine_api.py`：同步更新两处旧断言（P001 现入 `primary_diagnosis` 且弹窗；D001 用 `POS_MISMATCH`）。
- 新增 `backend/tests/test_rule_matrix.py`（真实断言，子集匹配）。后端 32 测试全绿（16+5+6+4）。

**注意**：TC-04 期望"底部状态栏 ⚠️ 检测到犹豫"，但 P001 阈值 dwell>4000，TC-04 的 3500 不触发 P001；若要在更短停留即提示，需下调阈值或新增 soft-hesitation 规则（待用户确认）。

**B-005 补充（2026-08-10，用户决策 Option A）**：P001 阈值 `dwell_time > 4000` → `> 3000`（一行配置）。理由：3 秒停留对高三生已足以判断"卡住"；TC-04(3500ms) 现触发 P001 犹豫提示。由于 P001 已为强弹窗(优先级1)，TC-04 由"不弹窗"变为"绿弹窗(做对)+⚠️ 检测到犹豫"，`test_rule_matrix.py` 的 TC-04 期望已同步更新（rules_must 含 P001、popup=True、diagnostic_green、diag 含"犹豫"）。诊断文案同步改为"（>3秒）"。矩阵 4/4、后端 32 测试全绿。**验收标准见 `docs/acceptance_criteria.md`（最终决定：保持方案 A；回退方案 B 的触发条件与做法写入第 5 节）。**

## B-006（P1，已决策并实施）— G 类规则字段名与引擎消费结构不一致

**发现时间**：2026-08-10（规则库 17→23 扩充）
**现象**：用户要求新增 G001-G006 时指定的字段名为 `id / name / priority / category / conditions / diagnosis_text / tag / schedule_action`（扁平时字段）。但现有 17 条规则与引擎（rule_matcher + cascade_processor）实际消费的结构是 `rule_id / priority / enabled / conditions / conclusions.{show_diagnosis.text, add_tag, schedule_cluster}`，且 `matched_rules` 读取 `rule_id`。若直接写入扁平时字段，G 规则将变成"死数据"（cascade 读不到诊断/标签/调度），并威胁"32 测试不破坏"的要求。

**决策（已实施）**：G001-G006 沿用引擎现有 `conclusions` 消费结构承载，等价映射如下：
- `id` → `rule_id`（引擎读取键）
- `diagnosis_text` → `conclusions.show_diagnosis.text`
- `tag` → `conclusions.add_tag`
- `schedule_action: "schedule_cluster:to_do_family"` → `conclusions.schedule_cluster.{action:"schedule_cluster", target:"to_do_family", delay:0}`
- 额外保留 `category: "G"` 作分组标记（引擎忽略未知字段，安全）
- 全部 `priority: 1`（语法诊断=强弹窗主诊断，与 D 类同级）

**结果**：`/health` 报 `rules_loaded=23`；全量测试不回归（仅 `test_engine_api.test_health` 的 `rules_loaded` 断言 17→23 同步更新）；矩阵扩至 6/6（新增 TC-05 G001、TC-06 G005 端到端验证 G 规则真实命中）。若后续确需"扁平时字段"原样入 JSON，再扩展引擎支持双 schema（可读 `diagnosis_text`/`tag`/`schedule_action` 作为 `conclusions.*` 的别名）——目前为避免过度设计未做。

## B-004（P1，环境受限）— Flutter 前端未编译/未真机验收

**现象**：当前执行环境无 Flutter SDK（`flutter` 命令不可用），无法 `flutter pub get / analyze / build apk`，亦无法在 Redmi Turbo 4 Pro 上真机验收。
**影响**：Phase 3（frontend/*）与 Phase 6.2（device_test_report）仅完成源码编写与代码审查，未做编译验证与真机勾验。
**决策**：前端源码按 Flutter 3.19 / Dart 3.3 规范编写（pubspec 已声明依赖与 assets）；待有 Flutter SDK 环境后执行 `flutter analyze` 与 `flutter build apk` 完成验收（见 device_test_report.md 清单）。Python 后端/SRS/联调不受影响，已全部通过自动化测试。
