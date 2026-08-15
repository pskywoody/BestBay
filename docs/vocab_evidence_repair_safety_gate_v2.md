# 词汇证据修复安全闸门（Vocab Evidence Repair Safety Gate）v2

> **角色**：G = Gate（安全闸门 / 终审仲裁）。本文件为**只读终审**，不设计方案、不改数据、不生成 patch。
> **审计对象**：`data/vocab_evidence_patch_safe_v2.json`（冻结草稿 R1）
> **只读输入**：`docs/vocab_evidence_repair_plan_v2.md`、`docs/exam_value_v2_calibration_audit.md`、`docs/vocab_evidence_repair_safety_review.md`（C）、`data/exam_value_v2_apply_dryrun.json`（D）
> **只读数据源**：`data/word_clusters_extended.json`（116 簇）、`backend/data/knowledge_graph.json`（40 TP）
> **严守约束**：❌ 未修改 JSON ❌ 未修改 KG ❌ 未修改 schema ❌ 未改公式 ❌ 未 commit ❌ 未创建新 evidence ❌ 未自定 P1/P0 数量。

---

## 0. 总览（Gate 结论摘要）

| 维度 | 对象 | 结论 |
|---|---|---|
| **A** — 证据完整性 / 溯源 | Task 1 (P1 溯源) + Task 2 (23 锚点冻结) | **PASS** |
| **B** — 考试价值 / 优先级安全 | Task 3 (P0 考试用法) + Task 5 (排序安全) | **PASS WITH CONDITIONS** |
| **D** — KG 构建 / Schema 安全 | Task 4 (Schema 边界) + Task 5 (排序 dryrun) | **PASS WITH CONDITIONS** |
| **E** — 执行 / 落地就绪 | 冻结范围 + 应用前置条件 | **PASS WITH CONDITIONS** |

**SAFETY GATE: CONDITIONAL PASS**

---

## Task 1 — Patch Provenance Audit（P1 productive_evidence）

**方法**：对 `p1_productive_evidence` 每个词验证 `word → cluster → writing_collocation → productive_evidence restore` 链路，并交叉 `data/word_clusters_extended.json` 确认证据真实存在、可溯源、无新增数值。

| 检查项 | 结果 |
|---|---|
| 102 words provenance（102 词全链路可溯源） | **PASS** |
| 证据真实存在（cluster 在数据源中存在且 `writing_collocation` 非空） | **PASS**（102/102，0 缺失） |
| 溯源可追溯（source = `collocation`） | **PASS**（102/102） |
| 无新增数值（action = `restore`，仅含 source/action/confidence，无 synthetic 值字段） | **PASS**（102/102） |
| synthetic evidence | **NO** |
| 23 anchor overlap（与冻结 23 锚点重叠） | **NO**（交集为空） |

**发现**：
- 102 个词全部满足 `word → cluster → writing_collocation → restore`，且对应 cluster 在 `word_clusters_extended.json` 中均含非空 `writing_collocation`，证据非虚构。
- 无任何条目写入 synthetic 数值（未出现 `productive`/数值赋值，仅 `confidence` 元信息）。
- 冻结的 23 个 grammar-anchor 词**不在** P1 清单中，无越界。

**Task 1 结论：PASS**

---

## Task 2 — 23 Grammar Anchor Freeze Audit

**对象**：`frozen.grammar_anchor_23`（g001–g006 锚点触发词，共 23：`afford, as soon as, consider, decide, enjoy, expect, finish, hope, if, mind, plan, practice, refuse, suggest, that, want, when, where, which, who, whom, why, wish`）

**规则校验**：patch 是否触碰 `productive / frequency / cloze`。

| Anchor 字段 | 是否触碰 | 结果 |
|---|---|---|
| productive | 未触碰（锚点仅列入 frozen 清单，未进入 p1/p0 patch） | **untouched** |
| frequency | 未触碰 | **untouched** |
| cloze | 未触碰 | **untouched** |

**Anchor Freeze: PASS**

- 23 锚点以独立 `frozen` 区块记录（`rules: NO productive / NO cloze / NO synthetic evidence`），未出现在任何可写 patch 列表中。
- `p2_frequency_inheritance` 显式 `deferred`，未对 23 锚点做频率回填。

---

## Task 3 — P0 Exam Usage Audit（40 TP patch）

**方法**：逐条检查 `p0_exam_usage`（40 项）字段集合是否仅含 `grammar_fill / reading / writing`，无 `cloze` 泄漏，且 `source=mapped_tp / action=inherit`（即继承真实 TP 证据，未编造）。

| 项目 | 结果 |
|---|---|
| safe fields only（仅 grammar_fill/reading/writing） | **PASS**（40/40 无越界字段） |
| cloze absent（无完形填空泄漏） | **PASS**（0 条含 cloze） |
| unknown preserved（cloze 留 unknown 待专家，`frozen.cloze_needs_expert_review` 记录 5 TP） | **PASS**（TP017/018/019/020/025 → needs_expert_review，未推断） |
| thin TP unknown 保持（frozen.thin_tp_unknown 12 条，缺失值 UNKNOWN 不推断） | **PASS** |

**说明**：cloze 缺字段以 `frozen.cloze_needs_expert_review`（**5 个 TP**，对齐 canonical 数据）与 `frozen.thin_tp_unknown`（**12 个 TP**）隔离，符合 C 的红线约束。patch 自身不含任何 cloze 估值。

**Task 3 结论：PASS**

---

## Task 4 — Schema Boundary Audit

**方法**：扫描 patch 全量键，确认无任何 schema 修改 / 新字段 / 新关系 / 新节点 / 新簇；确认 patch 仅是 KG 的**外部 manifest**（引用既有数据，非 KG mutation）。

| 检查项 | 结果 |
|---|---|
| 无 schema modification | **PASS** |
| 无 new field / new relation / new node / new cluster | **PASS**（全文 0 命中） |
| 仅为 external manifest（引用既有 cluster/TP 证据，非写入 KG） | **PASS** |
| `p2_frequency_inheritance` = deferred（未越界执行频率回填） | **PASS** |

**Schema safety: PASS**

- 顶层键仅 `meta / p1_productive_evidence / p0_exam_usage / p2_frequency_inheritance / frozen`，无意外键。
- 条目键均为 `source / action / confidence / status` 等元信息，无 schema 注入。

---

## Task 5 — Ranking Safety Review（结合 D 的 dryrun）

**数据源**：`data/exam_value_v2_apply_dryrun.json`

**现象**：`v2_grammar_in_top10 = 0`（v2 新 Top10 为 reading 4 / writing 4 / vocabulary 2，grammar 落底）。

**判定（二选一）**：

> **ACCEPT**：`EV_norm` measures exam contribution，grammar 落底是「真实分值结构」的正确反映（`exam_value_v2_calibration_audit.md` 已确认此偏置反转属设计内正确行为，且 `v2_bias_flips = 0`、`fixed_by_v2 = true`）。

**但附强制条件（否则退化为风险）**：
- ⚠️ **selector 必须 combine `mastery_gap` 与 `EV_norm`**。若 selector 仅凭 `EV_norm` 单因子排序，grammar 将被完全去优先级（Top10 为 0），造成教学覆盖空洞 → 此时即「grammar under-prioritized」风险。
- 当前 `EV_norm` 段内区分度仍弱（`exam_usage` 平坦 0.95 → q≈均匀），需真题语料细化后才能解锁 per-TP 排序力（D 已在校准审计中列为前置确认）。

**Task 5 结论：ACCEPT（条件：selector 必须 combine mastery_gap）**

---

## Task 6 — Final Gate Decision

### Gate Result

```
SAFETY GATE: CONDITIONAL PASS
```

### Reason:
1. **证据层全链可溯源且零虚构**：102 个 P1 词的 `productive_evidence` 均来自既有 cluster `writing_collocation` 的 `restore`，无 synthetic 数值；23 grammar-anchor 冻结干净（productive/frequency/cloze 均未触碰）；P0 40 TP 仅继承 `grammar_fill/reading/writing`，cloze 零泄漏、unknown 保留。
2. **Schema 零侵入**：patch 是只读外部 manifest，无字段/关系/节点/簇新增，无 KG mutation；`p2_frequency_inheritance` 已显式 deferred，未越界。
3. **排序结果属正常而非模型缺陷**：`v2_grammar_in_top10 = 0` 是 `EV_norm` 正确衡量考试贡献所致；其唯一风险（grammar 被去优先级）可通过「selector 必须 combine mastery_gap」在应用层消除，不构成 patch 本身的不安全。

### Required fixes before apply（应用前必须满足，非当前阻塞）:
- **F1**：`p2_frequency_inheritance` 边界决策必须**先定稿**再执行任何频率回填（当前 deferred，禁止在边界未决时写入 frequency）。
- **F2**：selector **必须 combine `mastery_gap`** 与 `EV_norm`（Task 5 强制条件），否则 grammar 全去优先级。
- **F3**：`frozen.cloze_needs_expert_review` 的 5 个 TP（TP017/018/019/020/025）必须走专家复核，**禁止自动填充 cloze**。
- **F4**：应用范围以 **canonical 102 P1 词**为准（patch 已含 102，与 canonical 一致；C 旧稿的 40/10 计数已在此 patch 中经 `count_discrepancy_note` 透明记录并修正，无需额外动作，但 apply 时再次确认 scope 不回退到 C 的 40）。
- **F5**：`frozen.thin_tp_unknown` 的 12 个 TP 缺失值保持 **UNKNOWN**，禁止推断塞词。

---

## 各角色维度结论（A / B / D / E）

| 维度 | 含义 | 结论 | 依据 |
|---|---|---|---|
| **A** | 证据完整性 / 溯源 / 锚点冻结 | **PASS** | Task 1 PASS + Task 2 PASS |
| **B** | 考试价值 / 优先级安全 | **PASS WITH CONDITIONS** | Task 3 PASS + Task 5 ACCEPT(条件 F2) |
| **D** | KG 构建 / Schema 安全 / 排序 dryrun | **PASS WITH CONDITIONS** | Task 4 PASS + Task 5 ACCEPT(条件 F1/F2) |
| **E** | 执行 / 落地就绪 | **PASS WITH CONDITIONS** | 冻结范围完整；F1–F5 应用前置条件待满足 |

> 四项均非 BLOCK；唯一未决项为应用前置条件（F1–F5），不影响本 patch 作为只读冻结 manifest 的安全性。

---

## G 自我约束声明

- 未修改 `data/vocab_evidence_patch_safe_v2.json` / KG / schema / formula / 任何 JSON。
- 未生成 patch、未创建新 evidence、未调整公式、未自定 P1/P0 数量。
- 未 commit。
- 仅产出本只读终审文档。

**G = COMPLETE**

**Gate: CONDITIONAL PASS**

**Blocking issues: 无（当前 patch 作为冻结外部 manifest 安全可执行；应用前须满足 F1–F5 条件）**
