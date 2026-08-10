# 词汇数据说明（data/README）

## 词表覆盖范围

- **必修一**：40 个词簇
- **必修三**：41 个词簇
- **必修二**：29 个词簇

**合计 110 个核心词簇**（覆盖人教版必修一 / 必修二 / 必修三 高频核心词）。

## 文件清单

| 文件 | 说明 |
| :--- | :--- |
| `word_clusters_extended.json` | 100+ 词簇主数据（前后端共用） |
| `word_clusters.json` | 前 19 个种子词簇（兼容旧适配器） |
| `words_sample.js` | 同上，JS 模块导出（Node 可 `import`） |
| `cards_demo.json` | 种子词簇展开后的卡片（cluster_adapter_demo.py 产出） |
| `rules_v1.json` | 决策层 17 条专家规则 |

## 词簇字段

`cluster_id, core_word, ph, level, exam_frequency, difficulty, favorite_meaning, family_nodes(>=2), exam_sentences(>=1: stem/hint/answer), writing_collocation, confusion_pairs, recall_clue, [tts_config]`

## 多音词 SSML 防御

`tts_config` 字段为 address/record/conduct/present/object/produce/content/contrast/desert/export 提供 IPA 音素标注，供前端 TTS 防御使用（见说明书 Phase 3.4）。