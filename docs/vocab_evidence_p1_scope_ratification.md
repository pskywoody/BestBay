# Vocabulary Evidence P1 — Canonical Scope Ratification（冻结裁决）

> **角色**：E（System Architect / Freeze Gate）
> **裁决对象**：P1 canonical scope = 102 还是 296
> **类型**：冻结裁决（只读）；❌ 不改 patch ❌ 不改 KG ❌ 不重新生成 evidence ❌ 不改 schema ❌ 不 commit ❌ 不直接令 D apply
> **承接**：A `data/vocab_evidence_patch_safe_v2.json`（scope_freeze=R1，P1=102） / G safety gate = CONDITIONAL PASS（F1–F5） / B-R2 重新审计提出 296

---

## 1. Decision

**Option A —— P1 canonical scope = 102（本轮 apply batch）。**

296（即 102 之外的 194 词增量）**不采纳为本轮 scope**，记录为 **backlog / batch-2**，且在其准备 apply 前**必须**通过自己的 G 重审计。

> 注意：本裁决**不是**「挑小数字」。判断依据是以下四条 E 原则，而非 102 比 296 小。

---

## 2. P1 scope

```
        296  (B-R2 宽口径：所有具 writing_collocation evidence 的词)
         │
         ├── 102  (A patch-safe v2：latin core + active trigger + writing_collocation 存在)
         │    │
         │    └── 40  (早期 C 阶段 pilot batch，已 ⊂ 102，非独立 canonical)
```

- **本轮裁定 scope = 102**：与 A 已生成的 patch、G 已审计的范围一致。
- **296 = 完整 evidence 目标集**，但其 194 词增量尚未通过 G 审计，故列为 backlog。

---

## 3. Reason（按 E 判断原则）

### 原则 1 —— 当前阶段是灰度还是全面开放？
**灰度 / pre-apply。** G safety gate 回报的是 **CONDITIONAL PASS**（非 FULL PASS），且既有 v2 冻结决策明确「生产冻结在 C1+C3 满足前 BLOCKED」「仅实验可走」。本流程当前处于**上线前冻结阶段**，不是全面开放。灰度阶段应**最小化 blast radius** → 取已审计的最小完整范围（102），而非一次性放开 296。

### 原则 2 —— evidence provenance 是否足够？
- **102**：G T1 已逐词验证 102/102 全链路 `word→cluster→writing_collocation→restore` 可溯源，cluster 均含非空 `writing_collocation`，`source=collocation / action=restore / 无 synthetic 数值`，`synthetic=NO` → **provenance 已 PASS**。
- **296 的 194 词增量**：B-R2 以「更宽 canonical 规则」得出，但**未经过 G 的 provenance 审计**。这些词是否全部满足「latin core / active trigger」可追溯链路、是否含非 latin 或其他弱证据类，尚不可知。

→ 对 194 增量，**provenance 不足够**。在 provenance 未补证前扩大 scope = 把未验证 evidence 直接送上线。

### 原则 3 —— 扩大 scope 是否增加上线风险？
**是，且结构性。** G 的 CONDITIONAL PASS 是**针对 102 范围**给出的（其 F4 显式写明「范围用 canonical 102 P1」）。若把 scope 扩到 296：
- G 的现有 PASS **失效**（审计范围不再是 apply 范围）；
- 必须 G 重审计 + A 重新生成 manifest + D 延后 apply（即 Option B 自己承认的三项代价）。

在 pre-production 阶段，为「完整利用已有 evidence」而主动让已获得的 gate 状态失效、重走审计，是**净增风险、零净收益**（102 已覆盖 pilot + 主路径 writing evidence）。

### 原则 4 —— 是否应该分 batch？
**应该。** 40 ⊂ 102 ⊂ 296 的天然层级本身就是分批结构：pilot(40) → canonical(102) → backlog(296)。本裁决把 102 定为**第一批 canonical batch**，296（含 194 增量）作为**第二批**，且第二批须自带 G 重审计。分批符合灰度纪律，也避免一次性把未审计证据推入 apply。

**综合**：102 是「provenance 已证 + gate 已 PASS + 覆盖主路径 + 灰度友好」的唯一可立即 apply 范围；296 的正确归宿是 backlog/batch-2，而非替换当前 scope。

---

## 4. Impact

| 项 | 结论 | 说明 |
|---|---|---|
| **A 的 patch 是否继续有效** | ✅ 有效，无需改动 | `vocab_evidence_patch_safe_v2.json` 的 `p1_productive_evidence` 恰为 102 词，与裁定 scope 完全一致。E 禁止改 patch，本裁决不要求任何修改。 |
| **G safety gate 是否需要重跑** | ❌ 对 102 不需要；✅ 对 296 增量需要 | G 已对 102 给 CONDITIONAL PASS（F1–F5 仍适用）。仅当准备 194 增量（batch-2）时，才需 G 按 296 范围重审计。 |
| **D 是否可以 apply** | ⚠️ scope 已对齐，可启动，但 E 不直接令 D apply | 102 patch 经本裁决后 scope 与 gate 对齐；D 可在满足 G 的 F1–F5 apply-time 条件后执行 apply。E 仅做**范围裁定**，不触发 apply 动作（违反禁止项）。 |

### 对下游的明确边界
- **→ A**：patch 维持 102，不动；若后续做 batch-2（296 增量），由 A 在 G 重审计通过后**另行**生成新 manifest（非修改本 patch）。
- **→ G**：当前 102 的 CONDITIONAL PASS 维持有效；仅 batch-2 触发重审计。
- **→ D**：apply 动作归 D，受 G 的 F1–F5 约束；E 不代为下令。
- **→ B-R2**：296 作为 backlog 记录，其「宽口径 canonical」结论被采纳为**第二批目标**，非本轮 scope。

---

## 5. Status

**E = COMPLETE**

- 裁决：Option A，P1 canonical scope = **102**（本轮 apply batch）。
- 296（194 增量）= backlog / batch-2，须自带 G 重审计方可 apply。
- 40 已 ⊂ 102，非独立 canonical scope。
- 边界严守：❌ 未改 patch / ❌ 未改 KG / ❌ 未重新生成 evidence / ❌ 未改 schema / ❌ 未 commit / ❌ 未直接令 D apply。

---

## 6. Decision

> **P1 canonical scope for the current apply batch = 102.** The 296 superset is the complete-evidence target and is recorded as backlog (batch-2) requiring its own G re-audit before apply. Rationale is driven by phase (grayscale, not open), provenance (verified for 102 only), launch-risk (expanding invalidates the existing gate PASS), and batching discipline — not by the magnitude of the number. A's 102-word patch remains valid and untouched; G's CONDITIONAL PASS stands for 102; D may apply under G's F1–F5 but E does not trigger it.
