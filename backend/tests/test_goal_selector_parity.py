# -*- coding: utf-8 -*-
"""GoalSelector parity tests: reference_select vs CognitiveGoalSelector.

Both implementations are driven by the SAME shared logic in
``goal_engine.common`` (single source of truth), so they must produce an
identical ``GoalDecision`` on every fixture. This is the primary guard against
the duplication / drift problem flagged in the Phase 0 architecture review.
"""
import os
import sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from goal_engine.contracts import (  # noqa: E402
    DEFAULT_WEIGHTS,
    GoalDecision,
    StudentState,
    reference_select,
)
from goal_engine.selector import CognitiveGoalSelector  # noqa: E402


class MockKG:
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


def _base_kg(all_ai=False):
    generated = (
        [
            {"tp": "TP003", "requires": "TP002", "confidence": 0.6},
            {"tp": "TP002", "requires": "TP001", "confidence": 0.6},
        ]
        if all_ai
        else [{"tp": "TP003", "requires": "TP002", "confidence": 0.6}]
    )
    return MockKG(
        prereqs={"TP003": ["TP002"], "TP002": ["TP001"], "TP010": ["TP001"]},
        transfer={"TP002": [{"tp": "TP003", "weight": 0.4}]},
        exam={
            "TP001": {"grammar": 1.0, "vocab": 0.5},
            "TP002": {"grammar": 0.8},
            "TP003": {"grammar": 0.6},
            "TP010": {"vocab": 0.4},
        },
        generated=generated,
    )


def _base_state(transfer=None, misconceptions=None):
    return StudentState(
        mastery={"TP001": 0.9, "TP002": 0.4, "TP003": 0.2, "TP010": 0.5},
        root_cause_tp="TP001",
        weakness_ranking=[
            {"tp_id": "TP003", "blame": 0.8},
            {"tp_id": "TP002", "blame": 0.5},
            {"tp_id": "TP010", "blame": 0.3},
        ],
        misconceptions=(
            misconceptions
            if misconceptions is not None
            else [{"bug_id": "B001", "name": "x", "confidence": 0.8, "tp_ids": ["TP003"]}]
        ),
        transfer=transfer or {},
    )


FIXTURES = {
    "baseline": lambda: (_base_kg(), _base_state()),
    "all_ai_edges": lambda: (_base_kg(all_ai=True), _base_state()),
    "with_transfer": lambda: (_base_kg(), _base_state(transfer={"TP010": 0.7})),
    "multi_misconception": lambda: (
        _base_kg(),
        _base_state(
            misconceptions=[
                {"bug_id": "B001", "confidence": 0.8, "tp_ids": ["TP003"]},
                {"bug_id": "B002", "confidence": 0.6, "tp_ids": ["TP002"]},
            ]
        ),
    ),
    "no_misconception": lambda: (_base_kg(), _base_state(misconceptions=[])),
}


@pytest.mark.parametrize("name", list(FIXTURES.keys()))
def test_parity_on_fixture(name):
    kg, state = FIXTURES[name]()
    ref = reference_select(state, kg)
    new = CognitiveGoalSelector().select(state, kg)
    assert isinstance(ref, GoalDecision) and isinstance(new, GoalDecision)

    assert new.target_skill == ref.target_skill
    assert new.knowledge_path == ref.knowledge_path
    assert new.reason == ref.reason
    assert new.horizon == ref.horizon
    assert new.goal_type == ref.goal_type
    assert new.expected_impact == ref.expected_impact
    assert new.weights_used == ref.weights_used

    cd_n, cd_r = new.confidence_detail, ref.confidence_detail
    assert cd_n.knowledge_confidence == pytest.approx(cd_r.knowledge_confidence)
    assert cd_n.diagnosis_confidence == pytest.approx(cd_r.diagnosis_confidence)
    assert cd_n.action_confidence == pytest.approx(cd_r.action_confidence)

    sb_n, sb_r = new.score_breakdown, ref.score_breakdown
    assert sb_n.weighted_sum == pytest.approx(sb_r.weighted_sum)
    for attr in (
        "root_cause_signal",
        "prereq_readiness",
        "exam_weight",
        "transfer_potential",
        "misconception_alignment",
        "coverage",
        "action_confidence",
    ):
        assert getattr(sb_n, attr) == pytest.approx(getattr(sb_r, attr))


def test_parity_no_candidates():
    kg = MockKG()
    state = StudentState(mastery={}, weakness_ranking=[], misconceptions=[], transfer={})
    ref = reference_select(state, kg)
    new = CognitiveGoalSelector().select(state, kg)
    assert ref is None and new is None


def test_parity_custom_weights():
    kg, state = _base_kg(), _base_state()
    custom = dict(DEFAULT_WEIGHTS)
    custom["root_cause"] = 0.5
    custom["exam"] = 0.1
    ref = reference_select(state, kg, weights=custom)
    new = CognitiveGoalSelector(weights=custom).select(state, kg)
    assert isinstance(ref, GoalDecision) and isinstance(new, GoalDecision)
    assert new.target_skill == ref.target_skill
    assert new.weights_used == ref.weights_used
    assert new.score_breakdown.weighted_sum == pytest.approx(ref.score_breakdown.weighted_sum)
    assert new.expected_impact == ref.expected_impact
