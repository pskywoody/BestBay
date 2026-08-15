# Phase 2B.1 — Vocabulary Evidence-Repair Spec (23 Grammar-Anchor Words)

- **Role:** Checkpoint Owner / System Architect (track A — read-only design & verification)
- **Mode:** Design + verification only. **No code change. No schema change. No priority-formula change. No Runtime wiring. No commit.**
- **Source of truth:** `backend/data/unified_kg.instance.v3.1.json` (RATIFIED v3.1 schema), `kg_pipeline/map_triggers.py`, `kg_pipeline/build_v3_1_kg.py`, `data/word_clusters_extended.json`.
- **Companion docs:** `docs/architecture_freeze_decision.md` (Parallel Work Rules — KG data build owned by parallel D), `docs/exam_value_model_v1.md` (value feature consumer).

---

## §0 Scope — the 23 grammar-anchor words

Harvested from the `trigger_word` field of `exam_sentences` in 6 grammar-anchor clusters (`g001_anchor` … `g006_anchor`). The anchor clusters are **concept carriers**: Chinese `core_word` (e.g. "非谓语·to do"), `exam_frequency=0`, `writing_collocation=False`, `family_nodes=[]`, and they hold the `exam_sentences` + `recall_clue` that the trigger derivation depends on.

| Anchor cluster | Grammar concept | TP | Anchor words (English) |
|---|---|---|---|
| `g001_anchor` | 非谓语·to do | TP035 | want, decide, refuse, hope, plan, expect, afford |
| `g002_anchor` | 非谓语·doing | TP036 | enjoy, mind, finish, practice, suggest, consider |
| `g003_anchor` | 定语从句·关系代词 | TP009 | who, whom, which, that |
| `g004_anchor` | 定语从句·关系副词 | TP009 | when, where, why |
| `g005_anchor` | 时态·主将从现 | TP004 | if, when, as soon as |
| `g006_anchor` | 虚拟语气·wish | TP008 | wish |

- **23 distinct spellings → 24 trigger edges** (`when` counts twice).

---

## §1 Current evidence inventory (instance KG, as-built)

Instance: `nodes=933`, `edges=1396`, `triggers=739`, `collocation=110`, `word=402`, of which **102 word nodes carry `exam_frequency`**.

Per-word state of the 23 (verified programmatically against the instance file):

| Word | Word node? | `exam_frequency` | `family` edges | `triggers` edge(s) | `collocatesWith` |
|---|---|---|---|---|---|
| (all 23) | **yes** (orphan) | **None** | **none (`family=[]`)** | 1 TP @0.6 (except `when`→2) | **none** |
| `when` | yes | None | none | TP009 @0.6 **and** TP004 @0.6 | none |

- All 23 `triggers` edges are emitted by `map_triggers.build_triggers()` with `source=phase1b_rule_mapper`, `confidence=0.6`, `evidence_type=model_inferred`.
- The 10 pilot anchors (`docs/word_tp_mapping_pilot.md`) survive as `curriculum_expert@1.0`, but **none of the 23 grammar-anchor words are among them** — they are 100% `model_inferred@0.6`.
- All 23 have `family=[]` (no cluster membership) → they are orphan Word nodes.

---

## §2 The four mandatory checks

### 2.1 Are the 23 words' TP mappings unique & reliable? — **VERDICT: RELIABLE**

- **Uniqueness:** 22/23 words map to exactly **one** TP (1:1). The sole exception is **`when`**, which maps to **two** TPs:
  - `when → TP009` (定语从句·关系副词, derived from `g004_anchor` hint `G004`)
  - `when → TP004` (时态·主将从现, derived from `g005_anchor` hint `G005`)
  - This dual mapping is **semantically correct**, not a derivation error: "when" genuinely functions as a relative adverb *and* in 主将从现 temporal/conditional clauses. It is intentional polysemy in TP-trigger terms, and it is mirrored structurally by giving `when` membership in both `g004_vocab` and `g005_vocab` (see §3 R6).
- **Reliability:** Every mapping is derived **deterministically** from `GCODE_TP` in `kg_pipeline/map_triggers.py` (e.g. `G001→TP035`, `G002→TP036`, `G003/G004→TP009`, `G005→TP004`, `G006→TP008`). The hint-code → TP map is a fixed, reviewed lookup, so the derivation is reproducible and not stochastic.
- **Epistemic status:** All 23 are `model_inferred@0.6` (epistemic discount), appropriate for Phase-1B auto-derived triggers awaiting human promotion. The reliability of the *rule* is high; the *confidence* is intentionally discounted until human validation (§3 R1–R2).

**Conclusion:** TP mappings are unique per word except the intentional `when` dual case; the rule is reliable and deterministic.

### 2.2 Does the frequency-inheritance rule mis-harm the 23 words? — **VERDICT: NO DAMAGE TODAY; GUARD REQUIRED**

The inheritance logic in `build_v3_1_kg.py`:
- `ef = c.get("exam_frequency")` (`:228`); passed to a **core-word** node only when `is_latin(core)` is true (`:244–246`).
- `family` edges are created for a word only when `is_latin(w)` is true (`:256–257`).
- `trigger_word`s are added via `add_word(trig)` **without** `exam_frequency` (`:319–320`).

Applied to the 23 words:
- The 6 anchor clusters have **Chinese `core_word`** → `is_latin` is False → **no core-word node, no family edges** (verified: 6 anchor clusters have `family=NONE`).
- The 23 words enter **only** as `trigger_word`s → `add_word(trig)` is called with no `exam_frequency` → they carry `exam_frequency=None` (unknown), **not 0**.
- Therefore the 23 words **do not inherit** the anchor clusters' `exam_frequency=0`. They emerge with `exam_freq=None`, which is the safe outcome (absent ≠ "never examined").

**Risk / guard:** A *future* repair that "inherits `exam_frequency` from the parent anchor cluster" would stamp these high-value grammar words with **0**, which *would* mis-harm them (false demotion in any frequency-weighted priority). This is explicitly **forbidden** (see §3 R4). If real frequency is wanted, it must be **curated explicitly**, never inherited.

**Conclusion:** The current inheritance rule does not mis-harm the 23 words; the correct behavior already falls out of the Chinese-core + trigger-word path. The only hazard is a misguided future inheritance step, which the spec bans.

### 2.3 Is the productive (`writing_collocation`) marker evidenced? — **VERDICT: NO EVIDENCE**

- 110 `collocation` nodes exist in the instance, but **none** of the 23 anchor words appear in the `collocatesWith` set.
- The 6 anchor clusters all have `writing_collocation=False` (falsy) → `build_v3_1_kg.py` creates no collocation node for them (`:289–290`).
- The Word-node payload in this KG version has **no `writing_collocation` field at all**.
- **Conclusion:** There is **zero** productive/collocation evidence for any of the 23 words. They possess only TP-trigger evidence (`model_inferred@0.6`). Any priority formula or GoalSelector term that reads a productive signal for these words must **tolerate its absence** (contribute 0) and must **not** synthesize a collocation (see §3 R5).

### 2.4 Need a new cluster, or overwrite the old one? — **VERDICT: NEW CLUSTER (do NOT overwrite)**

- The 6 anchor clusters are **grammar-concept carriers**: Chinese `core_word`, `members=[Chinese phrase only]`, holding `exam_sentences` + `recall_clue`. Overwriting their `core_word` with an English spelling, or replacing/deleting them, would destroy the concept → `exam_sentence` mapping that the entire trigger derivation depends on. **Therefore: do not overwrite.**
- The 23 words are currently **orphan Word nodes** (`family=[]`, confirmed). They need cluster membership, but not by mutating the concept clusters.
- **Decision:** Add **6 new vocabulary clusters** mirroring the 6 concepts (see §3 R3). This is pure data addition using the **existing** `cluster` node kind + `family` edge kind, so it respects the "no schema change" boundary.

| New vocab cluster | Members (English) | Mirrors concept |
|---|---|---|
| `g001_vocab` | want, decide, refuse, hope, plan, expect, afford | `g001_anchor` (TP035) |
| `g002_vocab` | enjoy, mind, finish, practice, suggest, consider | `g002_anchor` (TP036) |
| `g003_vocab` | who, whom, which, that | `g003_anchor` (TP009 关系代词) |
| `g004_vocab` | when, where, why | `g004_anchor` (TP009 关系副词) |
| `g005_vocab` | if, when, as soon as | `g005_anchor` (TP004 主将从现) |
| `g006_vocab` | wish | `g006_anchor` (TP008) |

Note `when` appears in **both** `g004_vocab` and `g005_vocab` (two `family` edges) — exactly mirroring its two `triggers` edges. This is intentional and consistent.

---

## §3 Executable repair plan (schema-safe, data-level, no Runtime/priority/schema change)

> Role-A boundary: A delivers this design + verification. The actual data edits are executed by / coordinated with **parallel D** (KG construction owner per `architecture_freeze_decision.md`), to avoid clobbering the canonical data-build pipeline. A does **not** mutate code/data in this phase.

**R1 — Human review (light).** Curriculum expert confirms the `GCODE_TP` correctness for the 23 mappings. Because derivation is deterministic rule-application, review is a confirmation of the lookup table, not a per-word rediscovery.

**R2 — Promote triggers to `curriculum_expert@1.0`.** Two reproducible options:
- *Preferred (reproducible):* add a `VALIDATED_TRIGGERS` allowlist in `kg_pipeline/map_triggers.py` that bumps the 23 (24 edges, incl. both `when` edges) to `confidence=1.0`, `source=curriculum_expert`, `evidence_type=curriculum_expert`. Re-running `build_v3_1_kg.py` then reproduces `1.0`. (This is a logic.edit to the mapper, **not** a schema/priority/Runtime change — within the stated constraints.)
- *One-off:* edit `exam_frequency`/confidence directly in the instance JSON. Acceptable only if the pipeline will not be rebuilt; otherwise prefer R2-preferred.

**R3 — Add 6 new vocab clusters.** Append 6 cluster entries to `data/word_clusters_extended.json` with `family_nodes` = the English anchor words (and `writing_collocation=False`, `exam_frequency` left unset or curated). Re-running `build_v3_1_kg.py` then (a) creates the Word nodes (already exist — idempotent), (b) creates `family` edges word→new cluster at `confidence=1.0`, `created_by=vocab_evidence_repair_v1`, `source_ref=docs/vocab_evidence_repair_spec.md`. The `is_latin` guard naturally handles the English members.

**R4 — Frequency guard (hard rule).** Never inherit `exam_frequency` from the parent anchor cluster onto these words. The 23 must keep `exam_frequency=None` (or, if curated, explicit values set by a human — never `0` inherited from `exam_frequency=0` concept clusters).

**R5 — Productive guard (hard rule).** Do not synthesize `writing_collocation`/collocation for these 23. The priority formula / GoalSelector value feature (`exam_value_model_v1`) must tolerate an absent productive signal (contribute 0) and must not assume one exists.

**R6 — `when` handling.** Keep **both** `triggers` edges (TP009 + TP004) and **both** `family` edges (into `g004_vocab` + `g005_vocab`). De-duplication in the build script keys on `(type, from, to)`, so the two `when` edges survive correctly — no special-casing required, only confirmation.

**Coordination note.** KG data construction is owned by parallel D. A's spec is the contract; D executes R2/R3 within the canonical `build_v3_1_kg.py` pipeline so the instance file stays reproducible. No Runtime/selector wiring in this phase (the value feature stays read-only prep per `exam_value_model_v1.md`).

---

## §4 Risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| r1 | Future repair inherits `exam_frequency=0` from anchor clusters → false demotion | Med | High | R4 hard guard; code-comment in `build_v3_1_kg.py` |
| r2 | Someone synthesizes a collocation for the 23 words → fabricated evidence | Low | Med | R5 hard guard; value feature tolerates absent productive |
| r3 | Overwriting concept anchor clusters destroys `exam_sentence`→TP mapping | Low | High | R3 new-cluster-only decision; freeze protects `g001_anchor`…`g006_anchor` |
| r4 | `when` dual edge mistakenly de-duplicated to one TP | Low | Med | R6; build de-dup keys on (type,from,to); verify post-build |
| r5 | KG data edit clobbers parallel-D build | Med | Med | Coordinate execution with D; additive-only (new clusters, allowlist) |

---

## §5 Post-execution verification checklist

- [ ] Instance regenerates with `nodes=933 + 6 new clusters` and `edges=1396 + 23 family edges`; `triggers` for the 23 now `curriculum_expert@1.0`.
- [ ] All 23 words still have `exam_frequency=None` (or explicit curated value, **never 0**).
- [ ] `when` has exactly 2 `triggers` (TP009, TP004) and 2 `family` (g004_vocab, g005_vocab).
- [ ] None of the 23 gained a `collocatesWith` edge unless explicitly curated (should be none).
- [ ] The 6 concept anchor clusters (`g001_anchor`…`g006_anchor`) are **unchanged** (core_word, exam_sentences, members intact).
- [ ] No schema field added; `contracts.py` / `GoalSelector` / Runtime untouched; no commit by A.

---

**Completion reply (fixed format):**

> Vocabulary Evidence-Repair Spec complete.
> Code changed: NO / Schema changed: NO / Priority formula changed: NO / Runtime wired: NO / Commit: NO
> Artifact: docs/vocab_evidence_repair_spec.md
> Status: Review required — 4 checks answered (TP reliable / freq-inherit safe / no productive evidence / new-cluster decision); executable plan R1–R6 handed to parallel-D for data execution.
> A: STANDBY.
