"""MIG-03 Policy Convergence tests.

Covers Q1–Q5 of the MIG-03 task package:
  Q1: decide_policy returns training_action_id + training, signature unchanged.
  Q3: training_for_error canonical ERR_* -> TA_* 1:1 via ERROR_TOPIC_MAP.
  Q5: defensive fallback to TA_DIAGNOSTIC when attempt_history empty / primary_bug None.

The src-world modules (learning_policy.engine, learning_policy.training_registry,
student_model.*) resolve under backend/src; the backend-world namespace package
resolves from the repo root (bestbay). Both are added to sys.path so that the
test can be collected and run from anywhere.
"""
import os
import sys
import inspect

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from learning_policy.engine import decide_policy
from learning_policy.training_registry import (
    training_for_error,
    describe,
    ERROR_TRAINING,
    DIAGNOSTIC_ACTION,
    ERROR_TOPIC_MAP,
    TRAINING_ACTIONS,
    domain_of_error,
    classify_training_type,
    duration_of_steps,
)
from student_model.models import StudentModel
from student_model.history import AttemptRecord


def _assert_training_shape(training: dict) -> None:
    """Assert a training catalog entry has the required non-empty fields."""
    assert isinstance(training, dict), "training must be a dict"
    assert training.get("title"), "training.title must be non-empty"
    assert training.get("goal"), "training.goal must be non-empty"
    assert training.get("method"), "training.method must be a non-empty list"


# ---------------------------------------------------------------------------
# Q1: decide_policy returns training fields across all 3 return paths.
# ---------------------------------------------------------------------------
def test_decide_policy_returns_training():
    # --- Path A: error_contrast (root_cause_tp=None, no stable misconception) ---
    sm_a = StudentModel(user_id="tA")
    sm_a.attempt_history.record(AttemptRecord(
        tp_id="TP001", primary_bug="ERR_TENSE_FORM",
        is_correct=False, error_type="rule_missing",
    ))
    res_a = decide_policy(sm_a, "TP001", None, None)
    assert res_a["strategy"] == "error_contrast"
    assert res_a["training_action_id"] == "TA_TENSE_FORM"
    _assert_training_shape(res_a["training"])

    # --- Path B: prerequisite_repair (root_cause_tp provided) ---
    sm_b = StudentModel(user_id="tB")
    sm_b.attempt_history.record(AttemptRecord(
        tp_id="TP001", primary_bug="ERR_TENSE_FORM",
        is_correct=False, error_type="rule_missing",
    ))
    res_b = decide_policy(sm_b, "TP001", "TP_ROOT", None)
    assert res_b["strategy"] == "prerequisite_repair"
    assert res_b["training_action_id"] == "TA_TENSE_FORM"
    _assert_training_shape(res_b["training"])

    # --- Path C: misconception_repair (stable misconception on target_tp) ---
    sm_c = StudentModel(user_id="tC")
    for _ in range(5):
        sm_c.record_attempt(
            tp_id="TP001", is_correct=False,
            error_type="rule_missing", primary_bug="ERR_TENSE_FORM",
        )
    res_c = decide_policy(sm_c, "TP001", None, None)
    assert res_c["strategy"] == "misconception_repair"
    assert res_c["training_action_id"] == "TA_TENSE_FORM"
    _assert_training_shape(res_c["training"])


# ---------------------------------------------------------------------------
# Q1: signature is frozen: (student_model, target_tp, root_cause_tp, graph).
# ---------------------------------------------------------------------------
def test_signature_unchanged():
    params = list(inspect.signature(decide_policy).parameters)
    assert params == ["student_model", "target_tp", "root_cause_tp", "graph"]


# ---------------------------------------------------------------------------
# Q3: canonical ERR_* -> TA_* 1:1 linkage via ERROR_TOPIC_MAP.
# ---------------------------------------------------------------------------
def test_training_for_error_canonical():
    assert training_for_error("ERR_TENSE_FORM") == "TA_TENSE_FORM"
    # Spot-check 3-5 additional ERR_* -> TA_* mappings from the built table.
    samples = list(ERROR_TRAINING.items())[:5]
    assert samples, "ERROR_TRAINING must not be empty"
    for eid, ta_id in samples:
        assert eid.startswith("ERR_")
        assert ta_id.startswith("TA_")
        assert training_for_error(eid) == ta_id


# ---------------------------------------------------------------------------
# Q5: defensive fallback to DIAGNOSTIC when no error_id is available.
# ---------------------------------------------------------------------------
def test_defensive_fallback():
    # Case 1: attempt_history empty -> no records -> DIAGNOSTIC.
    sm = StudentModel(user_id="empty")
    res = decide_policy(sm, "TP001", None, None)
    assert res["training_action_id"] == "TA_DIAGNOSTIC"
    assert res["training"]["title"], "DIAGNOSTIC entry must carry a title"

    # Case 2: record present but primary_bug is None -> DIAGNOSTIC.
    sm2 = StudentModel(user_id="none_bug")
    sm2.attempt_history.record(AttemptRecord(
        tp_id="TP001", primary_bug=None,
        is_correct=False, error_type="rule_missing",
    ))
    res2 = decide_policy(sm2, "TP001", None, None)
    assert res2["training_action_id"] == "TA_DIAGNOSTIC"
    assert res2["training"]["title"]


# ---------------------------------------------------------------------------
# Q2: Policy layer sources ERROR_TOPIC_MAP from the canonical location only.
# (Full-repo grep is performed by QA; this test documents the contract and
# confirms training_registry imports cleanly from the canonical source.)
# ---------------------------------------------------------------------------
def test_no_student_model_error_topic_import():
    assert ERROR_TOPIC_MAP is not None
    assert DIAGNOSTIC_ACTION == "TA_DIAGNOSTIC"
    # describe() must resolve any known TA id; unknown falls back to DIAGNOSTIC.
    assert describe("TA_TENSE_FORM")["target_error"] == "ERR_TENSE_FORM"
    assert describe("UNKNOWN_TA")["title"] == describe(DIAGNOSTIC_ACTION)["title"]


# ---------------------------------------------------------------------------
# W6-TR1: TrainingAction schema completion (V7.1 §7 = {id, domain, type, steps[], duration}).
# ---------------------------------------------------------------------------
def test_training_action_schema_fields_present():
    """Every catalog entry (incl. DIAGNOSTIC) carries the V7.1 §7 fields."""
    valid_domains = {"vocab", "tense", "grammar", "general"}
    for ta_id, entry in TRAINING_ACTIONS.items():
        assert entry.get("id") == ta_id, f"{ta_id} missing id"
        assert entry["domain"] in valid_domains, f"{ta_id} domain={entry['domain']}"
        assert entry["type"], f"{ta_id} missing type"
        assert isinstance(entry.get("steps"), list), f"{ta_id} steps not a list"
        assert isinstance(entry.get("duration"), int) and entry["duration"] >= 10, \
            f"{ta_id} duration invalid: {entry.get('duration')}"


def test_domain_derivation_deterministic():
    """domain_of_error maps the frozen library's grammar/vocab categories to buckets.

    Note: the frozen training library uses fine-grained grammatical target_error tokens
    (ERR_WORD_*, ERR_COLLOC_*, ERR_POS_*, ERR_NOUN_* for vocabulary; ERR_TENSE_* family for
    tense; everything else for grammar). There is no ERR_VOCAB_* prefix.
    """
    assert domain_of_error("ERR_TENSE_FORM") == "tense"
    assert domain_of_error("ERR_WORD_RECOGNIZE") == "vocab"
    assert domain_of_error("ERR_COLLOC_MATCH") == "vocab"
    assert domain_of_error("ERR_POS_TAG") == "vocab"
    assert domain_of_error("ERR_NOUN_COUNT") == "vocab"
    assert domain_of_error("ERR_ARTICLE_THE") == "grammar"
    assert domain_of_error("ERR_RELATIVE_CLAUSE") == "grammar"
    assert domain_of_error(None) == "general"
    assert domain_of_error("NOT_AN_ERR") == "general"


def test_duration_from_steps():
    assert duration_of_steps([]) == 10          # floor
    assert duration_of_steps(["概念解释"]) == 10  # 1 step -> floor 10
    assert duration_of_steps(["a", "b", "c"]) == 15  # 3 steps * 5


def test_decide_policy_exposes_training_schema():
    """Policy output (consumed by orchestrator/feedback) carries domain/type/duration."""
    sm = StudentModel(user_id="tr1")
    sm.attempt_history.record(AttemptRecord(
        tp_id="TP001", primary_bug="ERR_TENSE_FORM",
        is_correct=False, error_type="rule_missing",
    ))
    for root in (None, "TP_ROOT"):
        res = decide_policy(sm, "TP001", root, None)
        assert res["training_domain"] == "tense"
        assert res["training_type"] in {"explain", "contrast", "drill", "practice"}
        assert res["training_duration_min"] >= 10
        # top-level fields must agree with the embedded training catalog entry
        assert res["training_domain"] == res["training"]["domain"]
        assert res["training_type"] == res["training"]["type"]
        assert res["training_duration_min"] == res["training"]["duration"]


def test_describe_returns_schema_fields():
    d = describe("TA_TENSE_FORM")
    assert set(["id", "domain", "type", "steps", "duration"]).issubset(d.keys())
    diag = describe(DIAGNOSTIC_ACTION)
    assert diag["domain"] == "general" and diag["type"] == "diagnostic" and diag["duration"] == 15
