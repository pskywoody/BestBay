# 每日总结（daily_summary）

> 自动汇总当日重大决策与产出，供次日衔接。生成于 2026-08-10。

## 2026-08-10 当日要点

### 1. 后端服务上线（Part B）
- FastAPI 决策层引擎在 `http://localhost:8000` 常驻（最终 task `OrMTcM`）。`/health`、`/docs`、`/api/v1/engine/judge` 验证通过。
- 启动路径修正：实际入口 `backend/src/main.py`（sibling import），需在该目录以 `python -m uvicorn main:app` 启动。
- 端口冲突：释放了占用 `127.0.0.1:8000` 的遗留 `http.server`。

### 2. S/C/P/D 全量规则矩阵测试 + 契约对齐
- 用户提供的矩阵脚本字段与引擎契约不符，已对齐：`dwell_time_ms`(alias)、`user_answer/correct_answer` 反推 `confusion_pair`、通用 `{{dotted.path}}` 变量解析。
- 优先级调整：P001→1（强弹窗）、C001-C004→3（状态栏）、D001 触发值 `FORM_ADV`→`POS_MISMATCH` + tag/target 对齐。
- 矩阵测试 `backend/tests/test_rule_matrix.py` 4/4 通过；后端总测试 **31 个全绿**。

### 3. P001 阈值决策（方案 A）
- 用户确认 P001 `dwell_time` 阈值 `4000 → 3000`（一行配置）；TC-04(3500ms) 现触发 P001 绿色弹窗 + "⚠️ 检测到犹豫（>3秒）"。
- 验收标准文档 `docs/acceptance_criteria.md` 固化该决策（含 A/B 方案权衡、回退到方案 B 的触发条件）。

### 4. 规则库扩充 17 → 23（新增 G001-G006 语法规则）✅
- 追加 G001 非谓语·to do / G002 非谓语·doing / G003 定语从句·关系代词 / G004 定语从句·关系副词 / G005 时态·主将从现 / G006 虚拟语气·wish。
- 全部 `priority=1`（强弹窗主诊断），`category="G"`，沿用引擎 `conclusions` 消费结构（`show_diagnosis`/`add_tag`/`schedule_cluster`）。
- 全量测试不回归：`test_engine_api.py` 的 `test_health` 断言 `rules_loaded` 由 17 更新为 23；4 个套件全 OK；矩阵扩至 **6/6**（新增 TC-05 G001、TC-06 G005 端到端验证）。
- `rule_coverage_report.md` 新增 G 类覆盖节，6 条均标记 **⚠️ 待补充例句标签**（当前 110 词簇未携带 grammar `error_type` 标签）。
- schema 对齐说明见 blockers.md **B-006**（用户要求的 `diagnosis_text`/`tag`/`schedule_action` 字段名映射至 `conclusions.*`，以保证引擎可消费且 32 测试不破坏）。

### 5. G 类例句标注闭环（Req F）✅
- 备份 `data/word_clusters_extended.json` → `.bak`（原 110 词簇零改动）。
- 编写可复现脚本 `backend/src/enrich_grammar_examples.py`：为 G001–G006 触发词写入携带 `error_type`+`trigger_word` 的 `exam_sentences` 例句。
- 放置策略（非破坏性）：`avoid`(G002) 命中真实词簇 `c0009`；其余语法功能词/动词（不在 110 高考词汇词簇中）统一收进 6 个 `category:"G"`、`grammar_anchor:true` 锚点词簇 `g001_anchor`…`g006_anchor`。词簇总数 **110 → 116**，原 110 词簇例句数量不变（仅 c0009 +1）。
- 新增 `backend/tests/test_grammar_rules.py`：端到端验证 G001–G006 在对应 `context.*` 下均可被 judge API 触发，**6/6 PASS**。
- 修复 `test_srs_integration.py` 中 D001 的过期断言（`error_type FORM_ADV`→`POS_MISMATCH`、`target adj_adv_family`→`adj_family`），与当前 D001 定义对齐。
- 全量测试 **6 文件全绿 / 42 用例**（rule_matcher 16 / cascade 5 / engine_api 6 / rule_matrix 6 / grammar_rules 6 / srs_integration 3）。
- `rule_coverage_report.md` G 节 ⚠️ 已清除，6 条均标记 ✅ 已补充例句。

## 待办 / 下一步
- 推进 Phase 6 真机验收（device_test_report）：当前环境无 Flutter SDK（B-004），前端未编译/未真机勾验。
- 真机反馈"答对了总弹窗烦"时，按 acceptance_criteria.md §5 切方案 B（P004 状态栏）。
- （可选）若后续希望 G 例句直接绑定到具体词汇词簇而非锚点词簇，可调整 `enrich_grammar_examples.py` 的放置策略，但当前方案已保证覆盖闭环且不污染原词簇。

## 关键文件
- 规则库：`data/rules_v1.json`（23 条）
- 词簇数据：`data/word_clusters_extended.json`（116 词簇，含 6 语法锚点）+ `.bak` 备份
- 引擎：`backend/src/{main,rule_matcher,cascade_processor}.py`
- 标注脚本：`backend/src/enrich_grammar_examples.py`
- 测试：`backend/tests/{test_rule_matcher,test_cascade_processor,test_engine_api,test_rule_matrix,test_grammar_rules,test_srs_integration}.py`
- 文档：`docs/{acceptance_criteria,rule_coverage_report,blockers,qa_test_report,device_test_report}.md`
