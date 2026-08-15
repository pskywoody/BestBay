# Vocabulary Evidence-Patch Safe Plan (read-only draft) — v1

- **Role:** A — Checkpoint Owner / System Architect
- **Mode:** Read-only patch **draft**. **Does NOT write the KG. Does NOT change schema. Does NOT change the priority formula. Does NOT wire runtime. Does NOT commit.**
- **What this is:** a *safe-eligibility manifest* — "if approved in the future, these fields can be SAFELY backfilled / surfaced." Every entry re-uses **evidence that already exists** in the canonical assets; the patch only *restores visibility* of that evidence to the priority / value layers. It adds no new KG field, changes no formula, touches no runtime.
- **Deliverables:** `data/vocab_evidence_patch_safe_v1.json` (the draft) + this plan.
- **Source of truth:** `data/vocab_exam_priority_pilot.json` (70 words), `data/word_clusters_extended.json` (116 clusters, `writing_collocation`), `backend/data/unified_kg.instance.v3.1.json` (40 TP `exam_usage`).
- **Companion:** `docs/vocab_evidence_repair_safety_review.md` (C audit), `docs/vocab_evidence_repair_spec.md` (Phase 2B.1 evidence design).

---

## §0 Why this is safe (not evidence creation)

| Layer | Existing evidence | Patch action |
|---|---|---|
| P1 `writing_value` | cluster already has `writing_collocation` (curriculum-authored) | **inherit** visibility from `cluster.writing_collocation`; provenance tag only, no invented number |
| P0 `exam_usage` | TP already carries `exam_usage` | inherit the *safe* components (`grammar_fill`/`reading`/`writing`) from `mapped_tp` — **but only when the mapped TP actually carries that subfield** (see §2) |

Neither layer fabricates a value. The pilot simply failed to *surface* this evidence; the patch restores that visibility. Hence "safe".

---

## §1 P1 — writing_value evidence projection (40 words, C-approved)

**Rule (C approved, C1):** inherit `writing_value` from `cluster.writing_collocation`; this is **not** creating productive evidence.

**Mechanism:** every entry is the shape:
```json
{ "type": "writing_value",
  "word": "knowledgeable", "cluster_id": "c0030", "tp": ["TP017","TP018"],
  "patch": { "writing_value": { "source": "cluster.writing_collocation",
                                "action": "inherit", "confidence": 1.0,
                                "evidence_value": "have a good knowledge of" } } }
```

**Data grounding (verified against canonical sources):**
- The 40 words are exactly the C1-approved set: pilot words whose `evidence` array **lacks** `writing_collocation` but whose canonical cluster **has** a non-empty `writing_collocation`.
- All 40 clusters carry a truthy `writing_collocation`; the patch's `evidence_value` equals the cluster's `writing_collocation` (cross-checked, 0 mismatches).
- **SANITY (programmatically verified):** anchor-in-patch = 0, productive-in-patch = 0, cluster-missing = 0, evidence-mismatch = 0, distinct words = 40.

**Explicit exclusions (per C):**
- The 23 grammar-anchor words are **not touched** (their clusters have `writing_collocation=False`; no `writing_value=productive`).
- `enjoy` / `practice` (in `g002_anchor`) — productive vetoed by C → not generated.
- Frequency inheritance is **deferred** to a later batch (out of scope for this patch).

> Note: the canonical data yields a larger 102-word safe superset (all clusters with a Latin core word + `writing_collocation`). Per the user's explicit instruction (C approved **40**), v1 ships exactly the 40-word C1 set. The 102 superset is deferred — do not apply it unless C ratifies a broader first batch.

---

## §2 P0 — exam_usage safe backfill (0 patches — INTENTIONAL, not a bug)

**Rule (C approved, C3):** allow `grammar_fill` / `reading` / `writing` inherited from the mapped TP; **forbid `cloze`.**

**Definitive root-cause investigation (run against canonical data):**

The pilot has **21 incomplete `exam_usage` words** (missing ≥1 of `cloze`/`grammar_fill`/`reading`/`writing`), split into two non-overlapping groups:

| Group | Count | Missing field | Mapped TPs | Does any mapped TP carry the field? |
|-------|-------|---------------|------------|--------------------------------------|
| A | 11 | `grammar_fill` | TP017, TP018, TP019, TP020 | **No** — those TPs' `exam_usage` = `{reading:0.95, writing:0.7, cloze:0.55}` (no `grammar_fill`) |
| B | 10 | `cloze` | TP009, TP035, TP036 | **No** — TP `exam_usage` never contains `cloze` (it is a word-level exam-structure field) |

**Conclusion:** for **every** one of the 21 incomplete words, the mapped TP(s) do **not** contain the missing subfield. There is therefore **no safe inheritance source** for any of them. P0 `word_field_patches = 0` is **correct** — the generator found zero inheritable fields, not a failure.

> ⚠️ **Corrigendum to safety_review C3.** C3 stated *"grammar_fill 缺失 11 个可由 TP 继承自动补齐"*. The canonical data shows the 11 `grammar_fill`-missing words map *only* to TP017–TP020, which themselves do **not** contain `grammar_fill`. So **0** of the 11 are auto-inheritable. The C3 "11 grammar_fill inheritable" figure was an over-assumption; the corrected, data-backed position is: **all 21 incomplete words require `needs_expert_review`** (Group A: no TP source for grammar_fill; Group B: cloze is structural / no TP source). The `vocab_evidence_patch_safe_v1.json` P0 count of 0 is therefore correct and should stand.

---

## §3 Frozen sets (NOT in patch — explicit)

**3.1 `cloze` → `needs_expert_review`** (forbidden by C, never backfilled by this patch):
- Words (10): `afford, enjoy, mind, finish, practice, suggest, consider, who, whom, which` — all map to TPs (TP009/TP035/TP036) that carry no `cloze`.
- Reason: `cloze` (完形填空权重) is an **exam-structure attribute**, not derivable from knowledge-mastery; must be set by 教研 / expert.

**3.2 `grammar_fill` (11 words) → `needs_expert_review`** (corrected from C3):
- Words: `affect, careful, good, advantage, effect, knowledgeable, solve, adoption, product, ancestor, anxiety` — all map only to TP017–TP020, which carry no `grammar_fill`.
- Reason: no mapped TP supplies the value; auto-fill would fabricate evidence (red line).

**3.3 thin TP → `unknown`** (do **not** infer missing values):
- The 29 zero-word TP nodes (pure rule / sentence-pattern nodes: 五大句型, 谓语识别, 被动语态, 虚拟语气, …) keep `unknown`; the patch refuses to stuff words into them.

---

## §4 Excluded (explicit, by design)

- **23 grammar-anchor words** (full list: afford, as soon as, consider, decide, enjoy, expect, finish, hope, if, mind, plan, practice, refuse, suggest, that, want, when, where, which, who, whom, why, wish): untouched by P1; their evidence repair lives in `vocab_evidence_repair_spec.md`, not here.
- **`enjoy`, `practice`**: productive vetoed by C → not generated as `writing_value=productive`.
- **Frequency inheritance**: out of scope for this batch (deferred).

---

## §5 Reconciliation table (C targets vs canonical data vs v1)

| Item | C target (safety_review) | Canonical data (verified) | In v1 patch |
|---|---|---|---|
| P1 `writing_value` words | 40 | 40 (subset of 102 superset) | **40 ✓** |
| P0 safe inheritances | C3 said 11 (grammar_fill) | **0** (mapped TPs lack the field) | **0 ✓** |
| Frozen `cloze` | 10 | 10 | frozen → `needs_expert_review` |
| `grammar_fill` review (corrected) | — (C3 said 11 inheritable) | 11 | frozen → `needs_expert_review` |
| Frozen thin TP | 29 | 29 | frozen → `unknown` |

> The v1 patch is intentionally **conservative**: it ships the 40 safe `writing_value` inheritances and freezes everything risky. No fabricated value is written.

---

## §6 How to apply — IF approved (blueprint only)

1. **P1:** for each `writing_value` entry, the priority/value layer reads the word's existing `writing_collocation` (provenance `cluster.writing_collocation`) and surfaces `writing_value`. No KG field is added; `confidence:1.0` reflects the cluster-sourced, curriculum-authored collocation.
2. **P0:** **no entries** — the 21 incomplete words remain unsurfaced until expert review (see §2/§3).
3. **Frozen:** `cloze`, the 11 `grammar_fill` words, and thin-TP missing values remain unsurfaced until expert review / data arrival.
4. **Ownership:** KG data build is owned by parallel D. Application (if approved) is performed by D within the canonical pipeline so the instance stays reproducible; A's draft is the contract, not an edit.
5. **No schema / formula / runtime change** — the patch only changes *which existing evidence is surfaced*, satisfying all four "do-not" constraints.

---

## §7 Risk register

| ID | Risk | Mitigation |
|---|---|---|
| r1 | Applying the 102-word superset when C only approved 40 | v1 ships exactly the 40 C1 words; 102 deferred |
| r2 | `cloze` accidentally surfaced | no P0 entries; frozen list explicit; layer must ignore `cloze` |
| r3 | 11 `grammar_fill` words inferred → fabricated evidence | frozen → `needs_expert_review`; patch refuses to set them |
| r4 | 23 anchor words leak into P1 | 0 overlap by construction + verified (0 anchor-in-patch) |
| r5 | C3 "11 grammar_fill inheritable" acted on → fake evidence | corrected in §2/§3; v1 P0 = 0 stands |

---

## §8 Corrigendum to `vocab_evidence_repair_safety_review.md` (C3)

The C3 row *"exam_usage | 21 | cloze block（其余 grammar_fill 可继承）"* is **partially incorrect**:

- ✅ "cloze block" — correct (10 words, no TP source → `needs_expert_review`).
- ❌ "grammar_fill 可继承" — **incorrect as stated**. The 11 `grammar_fill`-missing words map only to TP017–TP020, whose `exam_usage` lacks `grammar_fill`. There is no TP source to inherit from. Those 11 also require `needs_expert_review`.

**Corrected C3 position:** of the 21 incomplete `exam_usage` words, **0** are auto-inheritable; **all 21** require expert review. The `safety_review.md` C3 section should be amended accordingly before any v2 / D-merge gate (C-R2).

---

**Completion reply (fixed format):**

> Vocabulary Evidence-Patch Safe draft v1 complete.
> KG written: NO / Schema changed: NO / Formula changed: NO / Runtime wired: NO / Commit: NO
> Artifacts: data/vocab_evidence_patch_safe_v1.json + docs/vocab_evidence_patch_safe_plan.md
> Status: 40 P1 `writing_value` inheritances (verified, 0 anchor leak); P0 = 0 **by design** (all 21 incomplete words lack a TP inheritance source → `needs_expert_review`); frozen cloze(10)+grammar_fill(11)+thin(29).
> Corrigendum: safety_review C3 over-stated 11 grammar_fill as inheritable — corrected to 0.
> A: STANDBY. Future C-R2 Pre-merge Safety Gate applies to `vocab_evidence_patch_safe_v2.json` (once produced).
