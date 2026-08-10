# 规则覆盖报告（rule_coverage_report）

> 生成依据：`data/word_clusters_extended.json` 的 `exam_sentences[].hint` 字段。

## 规则家族说明

- **D 类**：Diagnostic 考点诊断（P1 强弹窗主诊断）
- **S 类**：SRS 调度指令（P2 触发复习调度）
- **C 类**：Confusion 混淆对（P1/P2 诊断+调度）
- **P 类**：Psych/Behavior 行为心理（P3 状态栏次诊断）
- **G 类**：Grammar 语法规则（P1 强弹窗主诊断，按 context.error_type 触发）

## 覆盖总览

| 规则 | 名称 | 被引用词簇数 | 是否达标(>=2) | 词簇列表 |
| :--- | :--- | :---: | :---: | :--- |
| D001 | 形副混淆·修饰对象 | 20 | ✅ | c0001, c0011, c0012, c0013, c0014, c0015, c0016, c0017, c0018, c0019, c0020, c0048, c0050, c0074, c0085, c0088, c0099, c0101, c0103, c0105 |
| D002 | 冠词缺失/错用 | 25 | ✅ | c0004, c0010, c0021, c0022, c0024, c0025, c0026, c0028, c0030, c0032, c0033, c0034, c0035, c0036, c0037, c0039, c0040, c0045, c0073, c0079, c0080, c0082, c0091, c0098, c0100 |
| D003 | 时态误用 | 16 | ✅ | c0002, c0007, c0008, c0049, c0066, c0067, c0068, c0072, c0076, c0084, c0086, c0090, c0092, c0095, c0097, c0104 |
| D004 | 主谓一致错误 | 6 | ✅ | c0023, c0027, c0029, c0031, c0038, c0078 |
| D005 | 非谓语误用 | 11 | ✅ | c0003, c0006, c0009, c0044, c0047, c0065, c0071, c0075, c0077, c0081, c0094 |
| D006 | 介词搭配错误 | 8 | ✅ | c0046, c0069, c0070, c0083, c0089, c0093, c0096, c0102 |
| S001 | 多音词 address 强制高频 | 2 | ✅ | c0051, c0106 |
| S002 | 多音词 record 强制高频 | 2 | ✅ | c0052, c0107 |
| S003 | 多音词 conduct 强制高频 | 2 | ✅ | c0053, c0108 |
| S004 | 多音词 present 强制高频 | 2 | ✅ | c0054, c0109 |
| C001 | affect/effect 混淆 | 3 | ✅ | c0001, c0043, c0061 |
| C002 | adapt/adopt 混淆 | 4 | ✅ | c0005, c0041, c0042, c0087 |
| C003 | quite/quiet 混淆 | 2 | ✅ | c0062, c0110 |
| C004 | lie/lay 混淆 | 2 | ✅ | c0063, c0064 |
| P001 | 答题犹豫(>4s) | 2 | ✅ | c0002, c0009 |
| P002 | 重复错误(>=2) | 2 | ✅ | c0005, c0041 |
| P003 | 低频复习(total_correct<=1) | 2 | ✅ | c0030, c0035 |

## G 类语法规则覆盖（✅ 已补充例句标签）

> G 类规则按 `context.error_type` 触发，与 D/S/C/P 按词簇/词/行为触发的覆盖模型不同。
> 已于 `data/word_clusters_extended.json` 补全语法例句：在 6 个语法锚点词簇
> （`g001_anchor`…`g006_anchor`）及各触发词对应的 `exam_sentences[]` 中写入携带
> `error_type` + `trigger_word` 的例句；`avoid`（G002）另命中真实词簇 `c0009`。
> 同步新增 `backend/tests/test_grammar_rules.py`，端到端验证 G001–G006 在对应
> `context.*` 下均可被 judge API 触发（6/6 PASS）。

| 规则 | 名称 | 触发条件 | 例句数 | 覆盖载体 | 覆盖状态 |
| :--- | :--- | :--- | :---: | :--- | :---: |
| G001 | 非谓语·to do | `error_type=WRONG_VERB_FORM` + `verb_trigger∈{want,decide,refuse,hope,plan,expect,afford}` | 7 | g001_anchor | ✅ |
| G002 | 非谓语·doing | `error_type=WRONG_VERB_FORM` + `verb_trigger∈{enjoy,avoid,mind,finish,practice,suggest,consider}` | 6 (+1@c0009) | g002_anchor + c0009 | ✅ |
| G003 | 定语从句·关系代词 | `error_type=RELATIVE_CLAUSE_ERROR` + `clause_missing∈{subject,object}` | 4 | g003_anchor | ✅ |
| G004 | 定语从句·关系副词 | `error_type=RELATIVE_CLAUSE_ERROR` + `sentence_complete=true` | 3 | g004_anchor | ✅ |
| G005 | 时态·主将从现 | `error_type=TENSE_ERROR` + `main_clause_tense=future` + `sub_clause_type=time` | 3 | g005_anchor | ✅ |
| G006 | 虚拟语气·wish | `error_type=SUBJUNCTIVE_ERROR` + `trigger_word=wish` | 1 | g006_anchor | ✅ |

> 设计说明：语法功能词（who/when/if/wish 等）与多数触发动词不在 110 个高考词汇词簇中，
> 故未采用「按词面散落到无关词簇」的方式（会污染现有 D/S/C/P 例句），而是新建 6 个
> `category:"G"`、`grammar_anchor:true` 的锚点词簇集中承载，保证原有 110 词簇例句零改动。
> 锚点词簇同时写入 `error_type`/`trigger_word`，前端可在 G 规则命中时直接取用对应例句。

## 结论
- **D/S/C/P 共 17 条**：均满足「≥2 个不同词簇引用」✅。
- **G001-G006 共 6 条（新增）**：语法例句已补齐并落库，触发条件与 `context.*` 字段一一对应；经 `test_grammar_rules.py` 端到端验证 G001–G006 全部可触发 ✅。
- **规则总数：23 条**（17 + 6）。
- **词簇总数：116**（原 110 词汇词簇 + 6 语法锚点词簇，原 110 词簇例句零改动）。

> 注：说明书 Phase 1.2 引用编号（D001-D006/S001-S004/C001-C004/P001-P003=17 条）与总览表「20 条」、Phase 0「19 条」口径不一致，本库以 17 条为权威集合（见 blockers.md B-002）。G 类为本次新增（见 blockers.md B-006）。