# Vocab Evidence Repair — Scope Freeze Proposal (B-R2)

**Phase:** ExamValue / Vocab Priority 证据修复 — 范围冻结（Scope Freeze）
**Author:** B (Goal Engine Architect / Contract Reviewer / Freeze-Gatekeeper)
**Date:** 2026-08-11
**Status:** 只读定义 — ❌ 未写 patch / ❌ 未改数据 / ❌ 未改 schema / ❌ 未改 formula / ❌ 未接 runtime / ❌ 未 commit

> 本文件**只定义"什么算修复完成"**：canonical scope、metric 定义、acceptance criteria。它是契约，不是执行。具体回填由 A 起草 patch、D 在 canon 管道应用、E ratify。

---

## 第一部分：P1 Scope Arbitration（解决 40 vs 102）

### 1.1 现状（三方计数）

| 来源 | 计数 | 口径 | 单位 |
|---|---|---|---|
| **C 初始** | **40** | 首批批准写入的 `writing_value` 词（C1 子集） | 词 |
| **A 实测** | **102** | latin **core** 词 ∩ 活跃触发词，且簇有 `writing_collocation` | 词 |
| **B 实测（本文件）** | **296** | latin 词（core + family）在 `writing_collocation` 簇中，且全为活跃触发词 | 词 |

独立验证（脚本 `scripts/vocab_scope_freeze_verify.py`，只读）：
- 110 个簇有 truthy `writing_collocation`；其 `collocatesWith` 边 **110 条，全部 `curriculum_expert`@1.0**（provenance 干净）。
- latin core 词（110 个簇的 core）∩ 触发词 = **102**（即 A 的 102）。
- latin core+family 词（296）∩ 触发词 = **296**（即全 296 都是活跃触发词 → 全部进 vocabulary priority 排名）。
- 23 grammar-anchor 词重叠 = **0**（其簇 `writing_collocation` 为空，构造性排除）。

> **结论：40 ⊂ 102 ⊂ 296，三者同口径（词），只是严格度不同；不是矛盾，是子集关系。**

### 1.2 Q1：102（及 296）是否全部属于 repair scope？

对 canonical superset（296）逐条体检：

| 体检项 | 结果 | 说明 |
|---|---|---|
| canonical collocation 存在 | ✅ 296/296 | 每个词归属的簇都有 truthy `writing_collocation`（curriculum-authored） |
| KG provenance 保留 | ✅ 296/296 | 110 条 `collocatesWith` 边全 `curriculum_expert`@1.0，无 model_inferred |
| active trigger word | ✅ 296/296 | 296 ∩ 触发词 = 296（全为活跃触发词） |
| 是否影响 ranking | ✅ 296/296 | 全部在 vocabulary priority 排名集内；`writing_value`(W) 是 v1 公式因子，赋值 productive 会抬升其优先级 |

→ **所有 296 均通过四体检，全部属于 repair scope。**

### 1.3 P1_canonical_scope = ?

```
P1_canonical_scope = {
  word | word 是 latin 词（core 或 family）
        AND 其归属簇 writing_collocation 为 truthy
        AND provenance = curriculum_expert (collocatesWith @1.0)
        AND word 是活跃触发词
}
=> |scope| = 296
```

- **候选 A（102 all accepted）**：原则成立——全部证据完备的词都应被接受。**本冻结采纳此原则**，但 canonical 计数取规则定义的完整集 = **296**（A 的 102 是 core-only 子集，亦被包含）。
- **候选 B（102 → subset）**：若未来需更窄范围，必须用**规则**而非人工：例如 `priority_rank >= X` / `exam_frequency 存在` / `trigger_coverage >= Y`。**明令禁止"人工挑 40"**——40 是 C 批准的首批**批次**，不是 scope 天花板。
- **C 的 40**：记录为 `v1 首批批准批次`（C1 subset），不影响 canonical scope 定义。

```
P1_canonical_scope = 296
P1_v1_batch        = 40   (C 批准首批, ⊂ 296)
P1_core_trigger    = 102  (A 实测 core-only, ⊂ 296)
```

---

## 第二部分：P0 Definition Freeze（解决 21 vs 16 vs 11）

### 2.1 三个定义（注意单位不同）

| 来源 | 计数 | 定义 | 单位 |
|---|---|---|---|
| **C** | **21** | pilot 70 词中 `exam_usage` 缺 ≥1 子段（cloze/grammar_fill/reading/writing） | **词** |
| **A** | **16** | TP `exam_usage` 缺 ≥1 **safe key**（grammar_fill/reading/writing）但 ≥1 存在 | **TP** |
| **B** | **11** | TP `exam_usage` 仅 1 段（narrow single-section） | **TP** |

独立验证（TP 级，本文件）：
- TP 缺 primary 段 = **0**（全部 TP 带其 domain 主考段）。
- TP narrow（单段）= **11**：TP013–016, TP021–024, TP026, TP027, TP028。
- TP 缺 ≥1 safe key 但 ≥1 存在 = **16**：TP013–016, TP017–020, TP021–024, TP025, TP026–028。

> C 的 21 是 **词级** pilot 指标（缺 ≥1 of cloze/gf/reading/writing，分两组：11 缺 grammar_fill + 10 缺 cloze，均无可继承 TP 源 → `needs_expert_review`）。它与 A/B 的 **TP 级** 口径不同单位，不能直接比较。

### 2.2 B 必须定义：incomplete = 缺任意 allowed key，还是缺 primary 段？

```
P0_metric_definition =
  "TP exam_usage 不完整 = 其 exam_usage 缺失 ≥1 个 SAFE 组件
   (grammar_fill / reading / writing)。
   cloze 不属于 safe 集（结构性字段，冻结 → needs_expert_review）。"
```

- **采用 "missing safe component"**（= A 的 16 定义）。canonical count = **16**。
- ❌ 不采用 "missing primary exam segment"：得 0（所有 TP 都有 primary），会**掩盖真实缺口**，不可作 canonical。
- ❌ 不采用 B 的 11（narrow）：是 16 的严格子集，漏掉 TP017–020（有 3 段但缺 grammar_fill safe key 等），**低估**不完整性。
- C 的 21（词级）作为**独立 WORD 级轴**记录（见 §4 handed off 给 A），不混入 TP 级 P0 指标。

```
P0_metric_definition = missing ≥1 SAFE component (grammar_fill/reading/writing); cloze excluded
P0_canonical_count   = 16
```

---

## 第三部分：Acceptance Criteria（D apply 时什么叫 PASS）

> 仅当以下全部满足，D 的 apply 才算 PASS。任何一条 FAIL → 整批拒绝。

### 3.1 P1（writing_value）

| 检查 | PASS 条件 |
|---|---|
| evidence_source != null | 每个接受词必须有 `source = cluster.writing_collocation` 且 `confidence = 1.0` |
| provenance preserved | 仅**继承可见性**，不新建字段；provenance 标签原样保留 |
| no synthetic value | `writing_value` 必须来自既有 `writing_collocation` 文本；**禁止编造数值** |
| scope ⊆ 296 | 接受集必须是 canonical 296 的子集；任何 296 外词（含 23 anchor）出现即 FAIL |
| 23 anchor 零泄漏 | 23 grammar-anchor 词出现于 P1 patch → FAIL（其簇 `writing_collocation=False`） |

### 3.2 P0（exam_usage）

| 检查 | PASS 条件 |
|---|---|
| cloze absent | 任何 TP **不得**经继承获得 `cloze`（结构性字段，冻结） |
| unknown preserved | thin TP / 缺失值保持 `unknown`，**不推断**填空 |
| safe-key-only | 仅可继承 grammar_fill/reading/writing，且**仅当 mapped TP 实际携带该子段** |
| 0 自动继承 | 16 个 incomplete TP 均无 TP 继承源 → 必须路由 `needs_expert_review`，不得静默填充 |

### 3.3 Frozen（硬性冻结，违反即 FAIL）

- **23 anchor 词**：完全不动（不赋 `writing_value=productive`）。
- **enjoy / practice**：productive 被 C veto → 不生成。
- **frequency 继承**：本批 out of scope（deferred），不得夹带。

---

## 第四部分：Handoff（给 A / D / E）

### 4.1 → A（写 patch 草稿）

- **approved_scope**
  - P1：`P1_canonical_scope = 296`（规则定义）；`v1 批次 = 40`（C 批准首批）；`core-trigger = 102`（A 实测子集）。三集合法共存。
  - P0：`P0_metric_definition` 冻结为 "missing ≥1 SAFE component"；canonical count = 16；自动继承 = 0（全路由 `needs_expert_review`）。
- **rejected_scope**
  - 把 40 当 scope 天花板（40 是批次不是 scope）。
  - 任何 synthetic / 编造的 `writing_value`。
  - 23 anchor 进入 P1。
  - 任何 `cloze` 继承。
- **frozen_scope**
  - 23 anchor 词（不动）；`cloze`（needs_expert_review）；11 个 grammar_fill 词（无 TP 源 → needs_expert_review）；thin TP 缺失值（unknown）；frequency 继承（deferred）。

### 4.2 → D（canon 管道 apply）

- 仅当 **§3 全部 PASS** 才 apply；apply 必须**保留 provenance**、**不触碰 frozen_scope**。
- accept 集必须 ⊆ 296；任何越界词 → 整批 FAIL，回退 A。
- apply 在 canon 管道内执行，保证 instance 可复现（A 草稿是契约不是编辑）。

### 4.3 → E（ratify 设计）

- ratify：`P1_canonical_scope = 296`（规则定义，非人工 40）；`P0_metric_definition`（safe-component，count 16）。
- ratify 批次策略：`v1 = 40` 首批，余下按 C 后续核准分批（仍在 296 内）。
- ratify frozen 集：23 anchor / cloze / 11 grammar_fill / thin-unknown / frequency-deferred。
- 注：C 的 21（词级 pilot）与 A 的 16 / B 的 11（TP 级）已厘清单位差异，P0 canonical 取 TP 级 16。

---

## 附：数据溯源与诚实声明

- P1 的 296 / 102 / 40 均来自 `word_clusters_extended.json`（110 wc 簇）+ `unified_kg.instance.v3.1.json`（110 collocatesWith @1.0、319 触发词），B 独立复算一致。
- P0 的 16 / 11 / 0 来自同一 KG 的 40 TP `exam_usage`，B 独立复算与 A 记录一致。
- **C 的 21（词级）与 C 的 40（词级首批）** 引自 A 的 `vocab_evidence_patch_safe_plan.md` 记录；当前盘上 `data/vocab_exam_priority_pilot.json` 仅含 2 条（非 A 所述 70 词 pilot），故 21/40 作为 A 的已测记录引用，本冻结未从 pilot 文件重新派生。建议 A/C 核对 pilot 文件版本。
- 边界：本文件未写任何 patch、未改 KG / schema / formula / runtime、未 commit。

**B = STANDBY**（scope freeze 已定义，待 E ratify 后由 A 起草、D apply）。
