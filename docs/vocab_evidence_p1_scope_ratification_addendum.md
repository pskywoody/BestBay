# Vocabulary Evidence P1 — Scope Ratification Final Addendum

> **角色**：E（System Architect / Freeze Gate）
> **性质**：对 `docs/vocab_evidence_p1_scope_ratification.md` 的最终补充裁决
> **约束（E 不得）**：❌ 改 JSON ❌ 改 KG ❌ 生成 patch ❌ 扩大 scope ❌ 修改 formula ❌ commit

---

## Task 1 —— 为什么本轮不用 296？

**必须明确：不是因为「数字太大」，而是因为以下三条工程_gate 理由。**

| 误判（❌ 不是原因） | 真实原因（✅ 是原因） |
|---|---|
| 296 数字太大 | **① audit coverage 不足**：296 中 102 之外的 194 词**未经 G 本轮 safety gate**，provenance 未验证 |
| 想挑小范围 | **② blast radius 增大**：scope 从 102 扩到 296，未验证 surface 近翻倍，pre-apply 阶段净增上线风险 |
| — | **③ 当前 gate 针对 102**：G 的 CONDITIONAL PASS（F4 显式 `canonical 102 P1`）审计范围即 102；扩大使其失效，须重审计 |

> 结论：296 在「目标定义」上是完整 evidence 集（所有具 writing_collocation evidence 的词），但**其 194 词增量尚未获得本轮 gate 放行**。在 provenance 未补证前扩大 scope，等于把未审计 evidence 直接推上线 —— 这才是拒绝本轮采用 296 的唯一正当理由。

---

## Task 2 —— 冻结三个 scope 层级

| scope | 定义 | 状态 |
|---|---|---|
| **40** | initial pilot（C 早期目标范围，第一批人工确认小范围） | **历史 / HISTORICAL**（已 ⊂ 102，非独立 canonical） |
| **102** | audited apply batch（A patch-safe v2：latin core + active trigger + writing_collocation 存在；G 已审计） | **APPROVED（本轮 apply candidate）** |
| **296** | future expansion set（B-R2 宽口径 safe superset：所有具 writing_collocation evidence 的词） | **BACKLOG（batch-2 目标，须自带 G 重审计）** |

层级关系：`40 ⊂ 102 ⊂ 296`，即 `296 的 194 词增量 = 296 − 102`。

---

## Task 3 —— 给后续 agent 的明确指令

### → A（patch 生成方）
- **使用**：若重新生成 patch，`p1_scope = 102`。
- **禁止**：自动扩展到 296。任何 296 增量必须由 A **另行**生成独立 manifest，且**仅在 G 对 296 增量重审计通过后**才允许（非修改本 102 patch）。

### → G（safety gate）
- **重新审计条件**：**只有当 `296 − 102` incremental review 完成后**，才允许把 scope 扩大到 296。
- 当前 102 的 CONDITIONAL PASS **维持有效**，无需重跑；仅 batch-2（194 增量）触发新审计。

### → D（apply 执行方）
- **只允许**：`p1_productive_evidence = 102`。
- **禁止**：读取 B-R2 的 296 作为输入；禁止把 296 全集灌入 apply。
- apply 动作在 G 的 F1–F5 apply-time 条件下自行执行；E 不代为触发。

---

## Completion

**E = COMPLETE**

**Decision:** P1 current scope = 102

**296 status:** BACKLOG

**Reason:**
1. **audit coverage 不足** —— 296 的 194 词增量未经过 G 本轮 safety gate，provenance 未验证；扩大即把未审计 evidence 推上线。
2. **blast radius 增大** —— scope 从 102 扩到 296 使未验证 surface 近翻倍，在 pre-apply 灰度阶段净增上线风险。
3. **当前 gate 针对 102** —— G 的 CONDITIONAL PASS（F4 显式 `canonical 102 P1`）审计范围即 102；扩大使其失效并强制重审计，违反灰度纪律。

> **收尾指令**：今晚不再开启 A / B / C / D 任务。P1 scope 已冻结为 102（APPROVED）/ 296（BACKLOG），待 batch-2 增量经 G 重审计后再议扩大。
