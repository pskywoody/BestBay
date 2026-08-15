# -*- coding: utf-8 -*-
"""GoalSelector Scoring behavior tests (Phase 0 prototype).

Verifies the scoring adapter faithfully reuses contracts.score_candidate:
  S1  Default weights sum to 1.0 and are applied (no drift).
  S2  5-dimension signals produced, each within [0, 1].
  S3  coverage / action_confidence 3-layer model structure unchanged.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from goal_engine.contracts import DEFAULT_WEIGHTS, StudentState  # noqa: E402
from goal_engine.common import build_ai_conf_map  # noqa: E402
from goal_engine.contracts import (  # noqa: E402
    score_candidate as score_tp,
    candidate_pool as enumerate_candidates,
)


class _KG:
    def __init__(self, prereqs=None, transfer=None, exam=None, generated=None):
        self._prereqs = prereqs or {}
        self._transfer = transfer or {}
        self._exam = exam or {}
        self._generated = generated or []

    def get_prerequisites(self, tp_id):
        return list(self._prereqs.get(tp_id, []))

    def get_transfer_targets(self, tp_id):
        return list(self._transfer.get(tp_id, []))

    def get_exam_weight(self, tp_id):
        return dict(self._exam.get(tp_id, {}))

    def get_unlocks(self, tp_id):
        return []

    def get_generated_edges(self):
        return list(self._generated)


def _state():
    return StudentState(
        mastery={"TP001": 0.9, "TP002": 0.4, "TP003": 0.2},
        root_cause_tp="TP001",
        weakness_ranking=[{"tp_id": "TP003", "blame": 0.8}, {"tp_id": "TP002", "blame": 0.5}],
        misconceptions=[{"bug_id": "B001", "name": "x", "confidence": 0.8, "tp_ids": ["TP003"]}],
        transfer={},
    )


def _kg():
    return _KG(
        prereqs={"TP003": ["TP002"], "TP002": ["TP001"]},
        transfer={"TP002": [{"tp": "TP003", "weight": 0.4}]},
        exam={"TP001": {"grammar": 1.0}, "TP002": {"grammar": 0.8}, "TP003": {"grammar": 0.6}},
        generated=[{"tp": "TP003", "requires": "TP002", "confidence": 0.6}],
    )


def test_default_weights_sum_to_one():
    assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 1e-9
    assert set(DEFAULT_WEIGHTS.keys()) == {
        "root_cause",
        "prereq",
        "exam",
        "transfer",
        "misconception",
    }


def test_five_dimension_signals_in_range():
    kg, state = _kg(), _state()
    am = build_ai_conf_map(kg)
    bd = score_tp(state, kg, "TP003", ai_map=am)
    for v in (
        bd.root_cause_signal,
        bd.prereq_readiness,
        bd.exam_weight,
        bd.transfer_potential,
        bd.misconception_alignment,
    ):
        assert 0.0 <= v <= 1.0
    # TP003 is both root-cause-adjacent (blame) and misconception-aligned
    assert bd.misconception_alignment > 0.0


def test_candidate_enumeration_and_coverage():
    kg, state = _kg(), _state()
    cands = enumerate_candidates(state, kg)
    assert "TP003" in cands and "TP002" in cands
    am = build_ai_conf_map(kg)
    bd = score_tp(state, kg, "TP003", ai_map=am)
    # coverage = fraction of 5 signals above threshold; TP003 has 4 active -> 0.8
    assert bd.coverage == 0.8
    assert 0.0 <= bd.action_confidence <= 1.0
    assert 0.0 <= bd.weighted_sum <= 1.0
