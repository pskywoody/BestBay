# Vocab Evidence Repair Plan v2 — 剩余缺口排序

**Phase:** ExamValue / Vocab Priority 证据修复规划（Phase 2B 之前）
**Author:** B (Goal Engine Architect / Contract Reviewer)
**Date:** 2026-08-11
**Status:** 只读规划 — ❌ 未改任何数据 / ❌ 未直接扩 23 / ❌ 未改 schema / ❌ 未改 selector / ❌ 未 commit

---

## 0. 目的与边界

- **目的**：不再对 23 个 grammar-anchor 词做"直接扩"（即不再用 `vocab_exam_priority_repair_pilot.json` 那样的优先级数值打补丁），而是把**剩余证据缺口**按优先级 **P0→P3** 排序，形成一个可执行的修复规划。
- **边界（严守）**：
  - ❌ **不改数据**：KG 节点 / 边 / `word_clusters_extended.json` / priority pilot 一律不动。
  - ❌ **不直接扩 23**：23 词的修复走"证据修复"路径（补真实 productive + frequency 证据），而非改 priority 公式数值。
  - 本文件只排序、只规划；具体执行由 freeze-owner 批准后再分轨（A=evidence 完整性，B=v2/优先级，D=KG 构建管道）。

---

## 1. 数据来源与方法

| 来源 | 用途 |
|---|---|
| `backend/data/unified_kg.instance.v3.1.json`（933 节点 / 1396 边 / 739 triggers / 40 TP） | TP `exam_usage`、trigger 边计数（P0/P3） |
| `data/word_clusters_extended.json`（116 簇） | `exam_frequency`、`writing_collocation`（P1/P2） |
| 确定性枚举脚本 `backend/scripts/vocab_gap_enumeration.py`（只读，可复现） | 生成各优先级真实计数 |

> 所有计数来自上述脚本的实跑结果，非估算。

---

## 2. 四优先级实况（真实数据）

### P0 — exam_usage incomplete（TP 级，影响全部 40 TP）

| 维度 | 实测 |
|---|---|
| 主考段缺失（无法打分） | **0 / 40**（每个 TP 都带其 domain 主考段） |
| 单段窄画像（仅 1 段） | **11 / 40**：TP013–016、TP021–024、TP026、TP027、TP028 |
| **取值分辨率** | 全部取值仅 `{0.95, 0.7, 0.55}` 三档——**占位符级标度，非真实分科实测频率** |

- **结论**：覆盖完整，但 `exam_usage` 是 **3 档占位标度**，所有 TP 共用同一组 0.95/0.7/0.55。对 v2 而言，`q(TP,s)·SI` 的差异被压成仅由 `score_weight` 区分 → **v2 判别力来自占位数据，非真实测量**。这是最高杠杆、也最基础的结构性缺口。
- 11 个单段 TP 由 v2 的 spillover 机制兜底，非阻塞，列为 P0 次级观察。

### P1 — writing_value missing（簇级 → 词级）

| 维度 | 实测 |
|---|---|
| 缺失 `writing_collocation` 的簇 | **6 / 116**：`g001_anchor … g006_anchor` |
| 影响词 | 这 6 个 concept-anchor 簇对应的 **23 个 grammar-anchor 触发词**（孤儿 Word 节点） |

- 6 个锚点簇是概念载体（中文 `core_word`，无 `family_nodes`），其 `writing_collocation` 为空 → 23 词无法取得 `W=1.5`（productive），在 v1 优先级中只能落到 recognition(0.8)。

### P2 — frequency missing（簇级 vs 词级，**关键澄清**）

| 维度 | 实测 | 说明 |
|---|---|---|
| 缺失 `exam_frequency` 的簇 | **6 / 116**：`g001_anchor … g006_anchor` | 与 P1 **完全相同**的 6 个簇 |
| 词节点 `exam_frequency` 字段为 `null` | **300 / 402** | ⚠️ **这是 schema 位置假象，不是 300 个真实缺口** |
| 真实 targeted 缺口 | **23 词** | 即 P1 的 23 个 grammar-anchor 孤儿词 |

> **澄清（防误报）**：词节点 payload 一律携带 `exam_frequency` 键，但 300 个为 `null`——因为它们**不在任何簇的 `family_nodes` 中**（110 个有 A/B 值的词恰好是簇家族词）。即 300 是"尚未纳入簇体系的词汇广度缺口"，与 23 锚点词是两回事。**本规划 P2 的真实 targeted 缺口 = 23 词（经 6 锚点簇）；其余 277 个 null 词属独立的大型词表补全 backlog，不在本次 23 词范围内。**

### P3 — thin TP（触发词稀疏）

| 维度 | 实测 |
|---|---|
| 触发词 < 10 的 TP | **5 个**：TP008(2)、TP009(7)、TP010(1)、TP035(7)、TP036(9) |
| 触发来源 | 几乎全为 `model_inferred` @0.6（待 Expert Review） |
| 与锚点 TP 重叠 | **4 / 5**：TP008/009/035/036 正是 23 词所映射的 TP |

- 4 个 thin TP 的稀疏性**部分源于 23 锚点词的 trigger 边是 model_inferred(0.6) 低置信、尚未晋升** → 富集 P1/P2（把 23 词证据做实、trigger 晋升到 `curriculum_expert@1.0`）会同步增厚这 4 个 TP。TP010(1) 为独立 thin TP。

### 跨优先级重叠矩阵

| | P0 | P1 | P2 | P3 |
|---|---|---|---|---|
| **P1** | 独立 | — | **≡ 23 词** | 经 TP 重叠 |
| **P2** | 独立 | **≡ 23 词** | — | 经 TP 重叠 |
| **P3** | 独立 | 4 TP 重叠 | 4 TP 重叠 | — |

> 关键发现：**P1 与 P2 是同一批 23 词（6 锚点簇）；P3 的 5 个 thin TP 中有 4 个正是这 23 词的归属 TP**。因此"修 23 词"会**同时推进 P1、P2、并部分缓解 P3**；P0 与之正交（覆盖全部 40 TP）。

---

## 3. 剩余缺口排序（Ranked Backlog）

排序依据：**杠杆 = 影响面 ÷ 执行成本**，并尊重用户给定的 P0→P3 优先级标签。

| Rank | 优先级 | 缺口项 | 范围 | 计数 | 影响 | 成本 | 建议执行轨 |
|---|---|---|---|---|---|---|---|
| R1 | P1+P2 | grammar-anchor 证据补全（同 23 词） | 6 簇 + 23 词 | 23 词 | 清掉 C 带、恢复 23 词正确 ROI、部分增厚 4 个 TP | **低**（证据补全，零公式/零 schema 改动） | A 的 `vocab_evidence_repair_spec` |
| R2 | P0 | exam_usage 重测（占位→真实分科频率） | 40 TP | 40 TP | 解锁 v2 全部判别力，根治占位标度 | **高**（需课程实测数据） | B + 课程数据方 |
| R3 | P3 | thin-TP 触发富集 | 5 TP（4 重叠 R1） | 5 TP | 改善覆盖信号、增厚锚点 TP | 中（R1 完成后顺势做） | D 触发边晋升 |
| R4 | P2-broad | 词表 frequency 广度补全 | 277 个 null 词（非锚点） | 277 词 | 扩大词汇优先级覆盖面 | 高（大型词表 curation） | 独立 backlog，不在本次 23 词范围 |

> **建议执行序列**：R1（快赢）→ R2（基础重测，可与 R1 并行启动数据采集）→ R3（R1 后顺势）→ R4（独立大型 backlog）。
> 注：用户给定的 P0→P3 标签被原样保留为优先级列；上表 Rank 是按杠杆重排的**执行序**，二者不冲突。

---

## 4. 各优先级修复路径（均不改数据，仅规划）

### P0 — exam_usage 重测
- 将 40 个 TP 的 `exam_usage` 从 3 档占位（0.95/0.7/0.55）替换为**真实分科实测频率**（如高考真题分科出现率）。
- 产物应为新的 `exam_usage` 取值，经 curriculum_expert 标注后写入（**执行阶段**才写，本规划不写）。
- 验收：v2 的 `q(TP,s)·SI` 在 TP 间产生非占位差异。

### P1 + P2 — 23 词证据修复（**替代"直接扩 23"**）
- 不再用 priority 数值打补丁；改为在 KG 中补齐 23 词的**真实证据**：
  - `writing_collocation`：为 6 锚点簇补真实写作搭配（据 `vocab_evidence_repair_spec` R3 增 6 个 vocab 簇，family_nodes=英文锚点词）。
  - `exam_frequency`：经 Expert 复核后赋 A/B（非默认 unrated）。
  - trigger 边：模型推断边 `model_inferred@0.6` → 晋升 `curriculum_expert@1.0`（可复现重建，属逻辑改非 schema/priority/runtime）。
- 修复后 v1 优先级公式**零改**即自然恢复（已在前序 `vocab_priority_repair_ranking` 验证：公式站得住，缺的是数据）。

### P3 — thin-TP 触发富集
- TP008/009/035/036：随 R1 完成自然增厚（23 词 trigger 晋升）。
- TP010(1)：独立补触发词，或确认其确为低频 TP 后保留薄覆盖并标注。

---

## 5. 为什么不"直接扩 23" —— 与既有工作衔接

| 既存产物 | 角色 | 本规划如何衔接 |
|---|---|---|
| `vocab_exam_priority_repair_pilot.json`（B, Turn H） | 23 词 priority 数值打补丁（f=1.0/W=1.5 → P 0.287→1.54） | **弃用直接扩**：改走 P1/P2 证据修复，避免"改数值"绕过证据纪律 |
| `vocab_evidence_repair_spec.md`（A, 2B.1） | 23 词 evidence 完整性可执行方案（R1–R6） | 本规划 R1 直接采纳 A 的 spec 为执行轨 |
| `vocab_priority_repair_ranking_report.md`（B, Turn H） | 验证 23 词修复=窄而正确的数据修复，非整体 ROI 提升 | 结论沿用：P1/P2 是"顶到正确位置"，不解决 P0 占位标度 |
| `exam_value_v2_sensitivity.md`（B, Turn I） | v2 对 SW/ρ 稳定，可进灰度 | P0 重测是 v2 灰度前必须补的基础数据 |

> **一句话**：直接扩 23 是"改结果"；本规划是"补证据 + 排优先级"，让 23 词在**零公式改动**下自然归位，并先解决更基础的 P0 占位标度问题。

---

## 6. 边界与下一步

- **本次未做**：未改 KG / 未改 `word_clusters_extended.json` / 未改 priority pilot / 未改 v2 设计 / 未改 selector / 未 commit。
- **下一步（待 freeze-owner 批准）**：
  1. 批准 R1 走 A 的 `vocab_evidence_repair_spec` 执行轨（证据修复，非数值打补丁）。
  2. 启动 R2（exam_usage 真实分科频率采集）——v2 灰度前置条件。
  3. R3/R4 排期（R3 随 R1 后；R4 独立 backlog）。
- **B = STANDBY**（规划交付完毕，等待批准进入执行）。
