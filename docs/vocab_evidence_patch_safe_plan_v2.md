# Vocabulary Evidence-Patch Safe — Plan v2 (scope frozen, R1)

- **Role:** A — Checkpoint Owner / System Architect (Engineer)
- **Mode:** Read-only patch **plan + draft**. **Does NOT write the KG. Does NOT change schema. Does NOT change the priority formula. Does NOT wire runtime. Does NOT commit.**
- **Companion artifact:** `data/vocab_evidence_patch_safe_v2.json` (the frozen-scope draft this plan describes).
- **Source of truth:** `data/word_clusters_extended.json` (116 clusters, `writing_collocation`), `backend/data/knowledge_graph.json` (40 TP `exam_usage`), `backend/data/unified_kg.instance.v3.1.json` (collocatesWith / triggers edges).
- **Upstream:** `docs/vocab_evidence_repair_spec.md` (Phase 2B.1 evidence design — owns the 23 grammar-anchor word repair, explicitly *out* of this patch); `docs/vocab_evidence_patch_safe_plan.md` (v1 plan — superseded by this v2 on P1 framing, P2 deferral, and frozen-block restructuring).

---

## §0 What v2 is, and the pipeline

v2 is a **frozen-scope eligibility manifest**. Every entry re-uses evidence that **already exists** in the canonical assets; the patch only *restores visibility* of that evidence to the priority / value layers. It adds no new KG field, changes no formula, touches no runtime.

```
   A (patch draft, frozen scope R1)
            │
            ▼
   scope freeze  ──►  approved subset ratified (e.g. exact 40 P1 words)
            │
            ▼
   parallel-D applies later (within canonical build pipeline)
```

`meta.scope_freeze = true`, `meta.freeze_label = "R1"`, `meta.apply_owner = "parallel-D (later, after approval)"`.

---

## §1 P1 — `productive_evidence` RESTORED from `collocation`

**Rule (C approved):** restore the word's existing productive evidence from its cluster's `collocation`; **not** assign or create a productive value.

**Reframing from v1 (important):** v1 named this `writing_value` with `action: inherit` and `source: cluster.writing_collocation`. That wording risked reading as *inventing* a productive metric. v2 renames it to make the semantics unambiguous:

```json
{ "word": "absorb",
  "cluster": "c0065",
  "patch": { "productive_evidence": {
      "source": "collocation",
      "action": "restore",
      "confidence": 1.0 } },
  "status": "frozen_scope" }
```

- `source: "collocation"` — the cluster already carries a `writing_collocation` phrase, which the KG build materialises as a `collocation` node + a `collocatesWith` edge (core word → collocation). The productive evidence **already exists**; the patch only *restores its visibility* to the priority/value layer.
- `action: "restore"` (not `inherit`, not `assign`) — explicit that no value is computed or fabricated.
- `confidence: 1.0` — reflects curriculum-authored, cluster-sourced collocation (not model-inferred).

**Data grounding (canonical):**
- 110 clusters carry a truthy `writing_collocation`; 102 have a **Latin core word** → 102 `collocatesWith` edges already exist in the instance KG.
- All 102 core words are **active trigger words** (319 trigger words total) → they participate in the priority pipeline.
- **0 overlap** with the 23 grammar-anchor words — those clusters have `writing_collocation=False`, so excluded by construction (defensive exclude also applied).

**Exclusions:** `enjoy`/`practice` (in `g002_anchor`, `wc=False`) are **not** generated as productive — covered by the frozen 23-anchor block (§4). Frequency inheritance is **not** in this block (deferred, §2).

---

## §2 P2 — frequency inheritance: DEFERRED

```json
"p2_frequency_inheritance": {
  "status": "deferred",
  "reason": "frequency inheritance final boundary not yet decided; excluded from this frozen scope"
}
```

C's earlier note: *"frequency inheritance 还没有完成最终边界"* (the final boundary for inheriting `exam_frequency` is undecided). Therefore **no frequency patches are emitted** in v2. The scope is intentionally narrowed so the freeze is clean. P2 is reopened only after the boundary is settled (see §7 apply-step precondition).

---

## §3 P0 — `exam_usage` visibility (40 TPs, safe keys only)

**Rule (C approved):** allow `grammar_fill` / `reading` / `writing` inherited from the mapped TP; **forbid `cloze`**.

```json
{ "tp": "TP004",
  "exam_usage": { "grammar_fill": 0.95, "reading": 0.7, "writing": 0.55 },
  "source": "mapped_tp", "action": "inherit",
  "status": "complete_visibility", "missing_safe": [] }
```

**Data grounding (canonical, 40 TPs):**
- Universe of `exam_usage` keys: `grammar_fill`, `reading`, `writing`, `cloze`.
- **16 TPs are incomplete** (missing ≥1 safe key but having ≥1): TP013–TP016, TP017–TP020, TP021–TP024, TP025, TP026, TP027, TP028.
- **24 TPs are complete** on safe keys — their entry is a harmless visibility assertion (C may drop these from the applied set).
- `cloze` is **stripped** from every entry; the forbidden key never enters the patch (tracked in §4).

P0 is **unchanged from v1** — it was already correctly scoped.

---

## §4 Frozen (not in patch — explicit)

**4.1 23 grammar-anchor words** — `NO productive / NO cloze / NO synthetic evidence`:

```json
"grammar_anchor_23": {
  "words": ["afford","as soon as","consider","decide","enjoy","expect","finish",
            "hope","if","mind","plan","practice","refuse","suggest","that","want",
            "when","where","which","who","whom","why","wish"],
  "rules": ["NO productive", "NO cloze", "NO synthetic evidence"],
  "reason": "23 grammar-anchor word evidence repair tracked separately in vocab_evidence_repair_spec.md; not in this patch"
}
```

These words' evidence repair (TP mapping, new vocab clusters, frequency) lives in `vocab_evidence_repair_spec.md`. They are deliberately **outside** v2's P1/P0 so the two workstreams don't collide. `enjoy`/`practice` productive is thereby vetoed here as a direct consequence.

**4.2 `cloze` → `needs_expert_review`** (forbidden; never backfilled by this patch):
- TPs: **TP017, TP018, TP019, TP020, TP025** (5 TPs carry a `cloze` component).
- Only `cloze` is withheld; the safe components of these TPs are still surfaced in P0.

**4.3 thin TP → `unknown`** (do **not** infer missing values):
- TPs: **TP013, TP014, TP015, TP016, TP021, TP022, TP023, TP024, TP025, TP026, TP027, TP028** (12 TPs have ≤1 safe `exam_usage` key).
- Missing safe values are UNKNOWN; the patch explicitly refuses to invent them.

---

## §5 Changes from v1 (delta)

1. **P1 rename + semantic fix:** `writing_value` → `productive_evidence`; `action: inherit` → `restore`; `source: cluster.writing_collocation` → `collocation`. Restores existing evidence; does not assign/create a productive value.
2. **P2 deferred:** frequency inheritance excluded (boundary undecided).
3. **23 anchor moved into `frozen`** with explicit `NO productive / NO cloze / NO synthetic evidence` (was under `excluded`).
4. **Scope frozen (R1):** `meta.scope_freeze=true`, `freeze_label=R1`, `apply_owner=parallel-D`; all P1 entries tagged `status: frozen_scope`.

---

## §6 Reconciliation table (C targets vs canonical data)

| Item | C target | Canonical data | In v2 patch? |
|---|---|---|---|
| P1 words (`productive_evidence`) | 40 | **102** | all 102 as `frozen_scope` (subset to 40 on C confirm) |
| P0 incomplete `exam_usage` | 21 | **16** (+24 complete) | 16 as `incomplete_backfill` |
| Frozen `cloze` | 10 | **5** | withheld, `needs_expert_review` |
| Frozen thin TP | 29 | **12** | withheld, `unknown` |

> All four C figures differ from canonical counts. v2 is generated from **canonical data under C's rules** and is conservative (includes every safe candidate, freezes every risk). C must ratify the exact approved subset (e.g. rank the 102 P1 words by `exam_frequency`/TP coverage to pick exactly 40) before parallel-D applies.

---

## §7 How to apply — IF approved (blueprint only)

1. **Ratify scope:** confirm the approved P1 subset (exact 40 if C insists) and that P2 stays deferred.
2. **P1:** for each `p1_productive_evidence` entry, the priority/value layer reads the word's existing `collocatesWith` edge (provenance `collocation`) and surfaces `productive_evidence`. No KG field added; `confidence:1.0` reflects cluster-sourced collocation.
3. **P0:** for each `p0_exam_usage` entry, the layer reads the TP's existing `exam_usage` safe components (`mapped_tp`). `cloze` is never read.
4. **Frozen:** `cloze` and thin-TP missing values remain unsurfaced until expert review / data arrival. The 23 anchor words are untouched by this patch.
5. **Ownership:** KG data build is owned by parallel-D. Application is performed by D within the canonical pipeline so the instance stays reproducible; A's draft is the contract, not an edit.
6. **Precondition for reopening P2:** the frequency-inheritance final boundary must be decided first.
7. **No schema / formula / runtime change** — the patch only changes *which existing evidence is surfaced*, satisfying all four "do-not" constraints.

---

## §8 Risk register

| ID | Risk | Mitigation |
|---|---|---|
| r1 | Applying all 102 P1 words when C only approved 40 | entries tagged `frozen_scope`; subset before apply |
| r2 | `cloze` accidentally surfaced | stripped in P0; frozen list explicit; layer must ignore `cloze` |
| r3 | Missing values of thin TP inferred → fabricated evidence | `frozen.thin_tp_unknown`; patch refuses to set them |
| r4 | 23 anchor words leak into P1 (e.g. `enjoy`/`practice` productive) | 0 overlap by construction + defensive exclude + frozen rules |
| r5 | P2 reopened before boundary decided | `p2.status=deferred`; precondition in §7.6 |
| r6 | Count mismatch (C 40/21/10/29 vs data 102/16/5/12) causes wrong scope | reconciliation table §6; C ratifies subset |

---

**Completion reply (fixed format):**

> Vocabulary Evidence-Patch Safe plan v2 complete.
> KG written: NO / Schema changed: NO / Formula changed: NO / Runtime wired: NO / Commit: NO
> Artifacts: data/vocab_evidence_patch_safe_v2.json + docs/vocab_evidence_patch_safe_plan_v2.md
> Status: scope frozen (R1) — P1 productive_evidence restored (102, 0 anchor overlap), P2 deferred, P0 (40 TP, cloze forbidden), frozen 23-anchor + cloze(5) + thin(12); C targets (40/21/10/29) exceed canonical (102/16/5/12) — ratify subset before D applies.
> A: STANDBY.
