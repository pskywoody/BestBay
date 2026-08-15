"""W6-POL1 tests — V7.1 §6.1 authoritative Priority formula (ADR-009 single sink).

Covers:
  * Each factor is positive / monotone / bounded (ExamWeight, Weakness, Recoverability,
    Confidence, TrainingCost, WordPriority components) — derived from real runtime signals.
  * The formula equals the spec definition (no hidden variant).
  * ``recommend`` ranks by the Priority model, NOT by naive error frequency (demonstrates
    the heuristic was replaced).
  * The single-sink output carries an explainable ``priority_score`` + ``priority_breakdown``.

Run from anywhere: backend/src and backend are on sys.path so the src-world modules
(learning_policy.*, student_model.*, knowledge_graph.error_topic_map) resolve.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from learning_policy.learning_policy import (
    recommend,
    Plan,
    _exam_weight,
    _weakness,
    _recoverability,
    _diagnosis_confidence,
    _training_cost,
    _priority,
    _word_priority,
    _exam_frequency,
    _forget_probability,
)
from knowledge_graph.error_topic_map import ERROR_TOPIC_MAP
from student_model.models import StudentModel


# ---------------------------------------------------------------------------
# Factor: ExamWeight
# ---------------------------------------------------------------------------
def test_exam_weight_positive_and_canonical_beats_unclassified():
    # Unclassified errors are not exam-relevant -> floor 0.5
    assert _exam_weight("ERR_UNCLASSIFIED") == 0.5
    # A canonical error is exam-relevant -> weight >= 1.0
    w = _exam_weight("ERR_TENSE_FORM")
    assert w > 0.5
    # monotonic in curriculum centrality (more KG teaching points -> higher weight)
    assert w >= 1.0


# ---------------------------------------------------------------------------
# Factor: Weakness (monotone in mastery: lower mastery -> higher weakness)
# ---------------------------------------------------------------------------
def test_weakness_monotone_in_mastery():
    eid = "ERR_TENSE_FORM"
    topic = ERROR_TOPIC_MAP[eid]
    sm_hi = StudentModel(user_id="hi", mastery={topic: 0.9})
    sm_lo = StudentModel(user_id="lo", mastery={topic: 0.1})
    w_hi = _weakness(sm_hi, eid)
    w_lo = _weakness(sm_lo, eid)
    assert 0.0 <= w_hi <= 1.0 and 0.0 <= w_lo <= 1.0
    assert w_hi < w_lo  # weaker student -> higher Weakness


# ---------------------------------------------------------------------------
# Factor: Recoverability (targeted training -> 1.0; DIAGNOSTIC-only -> 0.5)
# ---------------------------------------------------------------------------
def test_recoverability_targeted_high_diagnostic_low():
    assert _recoverability("ERR_TENSE_FORM") == 1.0       # has a targeted TA
    assert _recoverability("ERR_UNCLASSIFIED") == 0.5     # DIAGNOSTIC only
    assert 0.0 < _recoverability("ERR_TENSE_FORM") <= 1.0


# ---------------------------------------------------------------------------
# Factor: TrainingCost (always > 0; DIAGNOSTIC baseline = 1.0; monotone in duration)
# ---------------------------------------------------------------------------
def test_training_cost_positive_and_monotone():
    # DIAGNOSTIC baseline duration 15 -> cost 1.0
    assert _training_cost("ERR_UNCLASSIFIED") == 1.0
    # never zero / negative (it is a denominator)
    assert _training_cost("ERR_TENSE_FORM") > 0

    # monotone in training duration across the real catalog
    durs = {eid: __import__("learning_policy.training_registry", fromlist=["describe"])
            .describe(ta)["duration"]
            for eid, ta in __import__("learning_policy.training_registry",
                                      fromlist=["ERROR_TRAINING"]).ERROR_TRAINING.items()}
    ordered = sorted(durs.items(), key=lambda kv: kv[1])
    if len(ordered) >= 2:
        lo_eid, hi_eid = ordered[0][0], ordered[-1][0]
        assert _training_cost(lo_eid) <= _training_cost(hi_eid)


# ---------------------------------------------------------------------------
# Factor: Confidence = diagnosis confidence (cause_probability), monotone in repetitions
# ---------------------------------------------------------------------------
def test_diagnosis_confidence_monotone_in_repetitions():
    sm1 = StudentModel(user_id="c1")
    sm1.misconception_memory.record("ERR_REPEAT_X", "TP001", "2026-08-14")
    sm4 = StudentModel(user_id="c4")
    for _ in range(4):
        sm4.misconception_memory.record("ERR_REPEAT_X", "TP001", "2026-08-14")
    c1 = _diagnosis_confidence(sm1, "ERR_REPEAT_X")
    c4 = _diagnosis_confidence(sm4, "ERR_REPEAT_X")
    assert 0.0 < c1 <= 1.0 and 0.0 < c4 <= 1.0
    assert c4 > c1  # more stable repetitions -> higher diagnosis confidence


# ---------------------------------------------------------------------------
# WordPriority (vocab): monotone in ExamFrequency (error count)
# ---------------------------------------------------------------------------
def test_word_priority_monotone_in_exam_frequency():
    eid = "ERR_WORD_RECOGNIZE"
    sm0 = StudentModel(user_id="w0", errors={eid: {"count": 0, "last_seen": None}})
    sm5 = StudentModel(user_id="w5", errors={eid: {"count": 5, "last_seen": "2026-08-14"}})
    wp0 = _word_priority(sm0, eid)
    wp5 = _word_priority(sm5, eid)
    assert wp5 > wp0
    # forget_probability is a valid probability
    assert 0.0 <= _forget_probability(sm0, eid) <= 1.0


# ---------------------------------------------------------------------------
# Formula equals the spec definition (no hidden variant)
# ---------------------------------------------------------------------------
def test_priority_formula_matches_spec():
    eid = "ERR_TENSE_FORM"
    sm = StudentModel(user_id="spec")
    expected = (
        _exam_weight(eid)
        * _weakness(sm, eid)
        * _recoverability(eid)
        * _diagnosis_confidence(sm, eid)
        / _training_cost(eid)
    )
    assert abs(_priority(sm, eid) - expected) < 1e-9


# ---------------------------------------------------------------------------
# recommend ranks by Priority model, NOT by naive error frequency
# ---------------------------------------------------------------------------
def test_recommend_selects_by_priority_not_frequency():
    # Pick two canonical errors on distinct topics; make one high-frequency but high-mastery
    # (weakness low) and the other low-frequency but low-mastery (weakness high).
    chosen, seen = [], set()
    for e in ERROR_TOPIC_MAP:
        t = ERROR_TOPIC_MAP[e]
        if t not in seen:
            seen.add(t)
            chosen.append(e)
        if len(chosen) == 2:
            break
    e_hi, e_lo = chosen[0], chosen[1]
    t_hi, t_lo = ERROR_TOPIC_MAP[e_hi], ERROR_TOPIC_MAP[e_lo]

    sm = StudentModel(
        user_id="pol1",
        mastery={t_hi: 0.9, t_lo: 0.2},  # high-mastery vs low-mastery
        errors={
            e_hi: {"count": 20, "last_seen": "2026-08-14"},  # naive heuristic would pick this
            e_lo: {"count": 2, "last_seen": "2026-08-13"},
        },
    )
    plan = recommend(sm)
    # The formula must pick the WEAK one (low mastery), not the most frequent one.
    assert plan.priority == e_lo
    assert plan.priority != e_hi
    assert plan.is_fallback is False


# ---------------------------------------------------------------------------
# Single sink output is explainable (priority_score + priority_breakdown)
# ---------------------------------------------------------------------------
def test_recommend_output_is_explainable():
    eid = "ERR_TENSE_FORM"
    topic = ERROR_TOPIC_MAP[eid]
    sm = StudentModel(user_id="exp", mastery={topic: 0.4},
                      errors={eid: {"count": 3, "last_seen": "2026-08-14"}})
    plan = recommend(sm)
    assert isinstance(plan, Plan)
    d = plan.to_dict()
    assert "priority_score" in d
    assert "priority_breakdown" in d
    assert isinstance(d["priority_score"], float)
    assert d["priority_breakdown"]["formula"] in {"Priority", "WordPriority"}


# ---------------------------------------------------------------------------
# Regression: brand-new student -> topic-level fallback (R1-4 cold-start seeds
# a neutral 0.5 mastery prior for every topic, so path 2 fires, not path 3).
# ---------------------------------------------------------------------------
def test_recommend_new_student_topic_fallback():
    sm = StudentModel(user_id="new")
    plan = recommend(sm)
    assert plan.is_fallback is True
    assert plan.topic is not None
    assert plan.training  # a (deterministic weakest-topic) training action is returned
