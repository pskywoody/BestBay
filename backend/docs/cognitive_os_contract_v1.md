# Cognitive OS Contract v1 (Phase 1.3.1 Freeze)

> Status: **FROZEN**. This checkpoint = Knowledge Graph v2 + Learning Memory Layer
> (Raw Memory principle) + Misconception/Root-Cause Analysis + Memory→Policy bridge
> + Runtime + API.
> All field names and formulas below are read directly from the frozen source
> (`backend/src/core/runtime.py`, `backend/src/student_model/models.py`,
> `backend/src/student_model/misconception.py`, `backend/src/core/memory_projection.py`).
> Next phase (Transfer Engine) MUST consume only `Runtime.summarize()` — never the
> internal fields of `StudentModel`.

---

## 1. StudentModel Ownership

- **Owner**: the `student_model/` package (team A).
- **Owned fields (exact names from `student_model/models.py::StudentModel`)**:
  - `knowledge_state: Dict[str, KnowledgeState]` — per-TP mastery
    (the conceptual "mastery" referenced in the freeze decision lives here,
    keyed by `tp_id`; `KnowledgeState` carries `mastery`, `confidence`,
    `stability`, …).
  - `attempt_history: AttemptHistory`
  - `cognitive_history: CognitiveHistory`
  - `misconception_memory: MisconceptionMemory`
  - `learning_memory: LearningMemory`
  - (also owned, non-memory: `cognitive_profile`, `error_profile`, `behavior`)
- **External modules** (Transfer Engine, Goal Engine, Dashboard, Policy) may ONLY:
  - call `Runtime.summarize(user_id)` to obtain the frozen diagnostic dict (§2), and
  - perform **read-only** repository loading of a `StudentModel`.
  (These map to the freeze decision's `read()` / `summarize()` / `query()`
  intent. There is no public `read()`/`query()` method on `StudentModel`; the
  only write entry is `StudentModel.record_attempt(...)`.)
- **FORBIDDEN for external modules**:
  - call the write entry `StudentModel.record_attempt(...)`;
  - mutate `misconception_memory` (its `record()` / `by_bug` dict);
  - write to `knowledge_state` / per-TP `KnowledgeState`;
  - reach into internal history dicts (`attempt_history`, `cognitive_history`,
    `learning_memory.events`).

---

## 2. Memory Output Contract (frozen JSON)

This is the **exact** return shape of `Runtime.summarize(user_id)`
(`backend/src/core/runtime.py`). Consumers MUST depend only on these keys.

```
{
  "user_id":             str,
  "total_attempts":      int,
  "wrong_count":         int,
  "tp_count":            int,                       # len(knowledge_state)
  "top_issue":           str | null,               # natural-language "main problem"
  "top_issue_bug":       str | null,               # bug_id of top issue
  "top_issue_confidence": float | null,            # rounded to 3 dp
  "root_cause_tp":       str | null,               # cognitive root cause TP
  "weakness_ranking":    [ {"tp_id": str, "blame": float}, ... ],
  "misconceptions":      [ {"bug_id", "name", "frequency",
                            "confidence", "tp_ids"}, ... ]
}
```

### Field semantics (frozen)

- **`root_cause_tp`: `str | null`**
  The cognitive root-cause TP, derived via prerequisite blame.
  Implemented as `weakness_ranking[0]["tp_id"]` if the ranking is non-empty,
  else `null`.

- **`weakness_ranking`: `list[dict]`** (sorted **desc** by `blame`)
  Each item: `{"tp_id": str, "blame": float}`.
  Algorithm (`LearningMemory.analyze()`):
  for every **wrong** event (`correct == False`, `tp_id` present),
  add `1.0 * w` to that TP and `0.5 * w` to **each direct prerequisite**
  (`graph.get_prerequisites(tp_id)`), where
  `w = event_weight(ts) = e^(-days_since / 30)` (time decay, 30-day horizon).
  The accumulated `blame` is `round(b, 6)`. Root causes (e.g. `TP002`) thus
  surface from downstream failures (e.g. `TP005`) that blame their prereqs.

- **`misconceptions`: `list[dict]`** (sorted **desc** by `frequency`)
  Bug-level misconception list emitted by `StudentModel.summarize()` from
  `misconception_memory.by_bug.values()`. Each item:
  - `bug_id: str`
  - `name: str` (resolved lazily from `bug_library.json`)
  - `frequency: int` (number of times this `primary_bug` was recorded)
  - `confidence: float` (rounded to 3 dp)
  - `tp_ids: list[str]` (TPs this bug has appeared on)

  **Confidence formula (frozen — as implemented in
  `student_model/misconception.py`):**
  ```
  confidence = 1.0 - 0.5 ** frequency
  ```
  i.e. freq 1 → 0.50, 2 → 0.75, 3 → 0.875, 6 → 0.984, …
  (This is the formula used by `Runtime.summarize()`. Note: the *separate*
  `core/misconception.py::MisconceptionDetector` derives `DetectedMisconception`
  instances via a different formula `decayed / (decayed + 1.5)` for its
  internally-derived, **ephemeral** misconception list; that detector output is
  NOT surfaced by `summarize()` and is not part of this contract. The canonical,
  persisted misconception consumed by `Runtime.summarize()` / Goal Engine is
  `student_model/misconception.py::Misconception`. The two are deliberately
  distinct classes — `DetectedMisconception` (diagnostic / recency confidence,
  carries `concept` + `evidence_count`) is never to be confused with
  `Misconception` (persistence confidence, carries `frequency` + `tp_ids`).)

### Frozen example JSON block

The block below uses **stable external names** (`tp` / `score` / `bug`) chosen
for the contract; the **real code keys** are `tp_id` / `blame` / `bug_id`.
See the mapping table immediately after.

```json
{
  "root_cause_tp": "TP002",
  "weakness_ranking": [{"tp": "TP002", "score": 10.5}],
  "misconceptions": [{"bug": "BUG_SYN_001", "confidence": 0.98}]
}
```

| Stable external name | Real code key (in `summarize()` output) |
| -------------------- | --------------------------------------- |
| `tp`                 | `tp_id`                                 |
| `score`              | `blame`                                 |
| `bug`                | `bug_id`                                |

> Consumers should bind to the real code keys (`tp_id`, `blame`, `bug_id`).
> The `tp`/`score`/`bug` aliases above are documentation-only stable names.

---

## 3. Consumers

- **Transfer Engine**, **Goal Engine**, and **Dashboard** MUST consume ONLY the
  frozen `Runtime.summarize()` contract (§2).
- They MUST NOT read `StudentModel` internal fields directly
  (`knowledge_state`, `attempt_history`, `cognitive_history`,
  `misconception_memory`, `learning_memory.events`).
- Any future field added to `summarize()` output is part of this contract; any
  change to these keys/semantics is a **contract-breaking change** and requires
  a new contract version + lead sign-off.

---

## 4. Data Directory (single source of truth)

- **`backend/data/`** is the ONLY data directory.
  Resolved by `_BACKEND_DIR = os.path.dirname(os.path.dirname(__HERE))`
  (two levels up from a module under `backend/src/...` → `backend/`), then
  joined with `data/`. Canonical files:
  `knowledge_graph.json`, `bug_library.json`, `test_points.json`,
  `golden_ten.json`, `test_transfer_cases.json`.
- **`backend/src/data/` is DELETED** (stale duplicate — its
  `knowledge_graph.json` lacked the canonical taxonomy and no `src/` or
  `tests/` module read from it; verified via grep = 0 references).
- `backend/data/users/` is runtime-generated student profiles, **gitignored**,
  and must NEVER be committed.

---

## 5. Frozen Scope

This checkpoint freezes:
- Knowledge Graph v2 (40 nodes, prerequisite edges),
- Learning Memory Layer (Raw Memory principle — only `learning_memory.events`
  is persisted; misconceptions / weakness_ranking are derived on read),
- Misconception / Root-Cause Analysis (`MisconceptionMemory` + `weakness_ranking`),
- Memory→Policy bridge,
- `Runtime` (`process` / `summarize`) + API.

**Next**: Transfer Engine — must consume the §2 contract, NOT `StudentModel`
internals.
