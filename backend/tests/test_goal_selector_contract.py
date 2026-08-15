# -*- coding: utf-8 -*-
"""GoalSelector Contract Tests (Phase 0 prototype).

Verifies:
  C1  select() returns a valid GoalDecision (11 fields, 3-layer confidence,
      score_breakdown present, intervention_plan None).
  C2  Parity with reference_select on a fixed fixture (target_skill, knowledge_path,
      confidence_detail, score_breakdown.weighted_sum all equal).
  C3  Boundary: only TP-keyed KGReadable reads are used; get_unlocks never called;
      every parameterized KG read uses a TP id (no word/bug/cluster leak).
  C4  No forbidden imports in the new modules (core.misconception / core.runtime /
      student_model / knowledge_graph).
"""
import os
import sys
import inspect

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

import pytest  # noqa: E402

from goal_engine.contracts import (  # noqa: E402
    GoalDecision,
    StudentState,
    reference_select,
)
from goal_engine.selector import CognitiveGoalSelector  # noqa: E402


class MockKG:
    """KGReadable mock that records every call for boundary assertions."""

    def __init__(self, prereqs=None, transfer=None, exam=None, unlocks=None, generated=None):
        self._prereqs = prereqs or {}
        self._transfer = transfer or {}
        self._exam = exam or {}
        self._unlocks = unlocks or {}
        self._generated = generated or []
        self.calls = []

    def get_prerequisites(self, tp_id):
        self.calls.append(("get_prerequisites", tp_id))
        return list(self._prereqs.get(tp_id, []))

    def get_transfer_targets(self, tp_id):
        self.calls.append(("get_transfer_targets", tp_id))
        return list(self._transfer.get(tp_id, []))

    def get_exam_weight(self, tp_id):
        self.calls.append(("get_exam_weight", tp_id))
        return dict(self._exam.get(tp_id, {}))

    def get_unlocks(self, tp_id):
        self.calls.append(("get_unlocks", tp_id))
        return list(self._unlocks.get(tp_id, []))

    def get_generated_edges(self):
        self.calls.append(("get_generated_edges", None))
        return list(self._generated)


def _fixture():
    kg = MockKG(
        prereqs={"TP003": ["TP002"], "TP002": ["TP001"], "TP010": ["TP001"]},
        transfer={"TP002": [{"tp": "TP003", "weight": 0.4}]},
        exam={
            "TP001": {"grammar": 1.0, "vocab": 0.5},
            "TP002": {"grammar": 0.8},
            "TP003": {"grammar": 0.6},
            "TP010": {"vocab": 0.4},
        },
        generated=[{"tp": "TP003", "requires": "TP002", "confidence": 0.6}],
    )
    state = StudentState(
        mastery={"TP001": 0.9, "TP002": 0.4, "TP003": 0.2, "TP010": 0.5},
        root_cause_tp="TP001",
        weakness_ranking=[
            {"tp_id": "TP003", "blame": 0.8},
            {"tp_id": "TP002", "blame": 0.5},
            {"tp_id": "TP010", "blame": 0.3},
        ],
        misconceptions=[
            {"bug_id": "B001", "name": "x", "confidence": 0.8, "tp_ids": ["TP003"]}
        ],
        transfer={},
    )
    return kg, state


def test_contract_valid_goaldicision():
    kg, state = _fixture()
    gd = CognitiveGoalSelector().select(state, kg)
    assert isinstance(gd, GoalDecision)
    assert gd.target_skill
    assert isinstance(gd.knowledge_path, list) and gd.knowledge_path
    assert isinstance(gd.reason, list)
    assert 0.0 <= gd.confidence <= 1.0
    assert gd.confidence_detail is not None
    assert 0.0 <= gd.confidence_detail.knowledge_confidence <= 1.0
    assert 0.0 <= gd.confidence_detail.diagnosis_confidence <= 1.0
    assert 0.0 <= gd.confidence_detail.action_confidence <= 1.0
    assert gd.horizon in ("short_term", "mid_term", "long_term")
    assert gd.goal_type in ("remediation", "reinforcement", "advancement")
    assert isinstance(gd.expected_impact, float)
    assert gd.score_breakdown is not None
    assert gd.weights_used  # non-empty self-description
    assert gd.intervention_plan is None  # 1.3.3 frozen


def test_parity_with_reference_select():
    kg, state = _fixture()
    new_gd = CognitiveGoalSelector().select(state, kg)
    ref_gd = reference_select(state, kg)
    assert new_gd is not None and ref_gd is not None
    assert new_gd.target_skill == ref_gd.target_skill
    assert new_gd.knowledge_path == ref_gd.knowledge_path
    assert new_gd.confidence_detail.knowledge_confidence == pytest.approx(
        ref_gd.confidence_detail.knowledge_confidence
    )
    assert new_gd.confidence_detail.diagnosis_confidence == pytest.approx(
        ref_gd.confidence_detail.diagnosis_confidence
    )
    assert new_gd.confidence_detail.action_confidence == pytest.approx(
        ref_gd.confidence_detail.action_confidence
    )
    assert new_gd.score_breakdown.weighted_sum == pytest.approx(
        ref_gd.score_breakdown.weighted_sum
    )
    assert new_gd.expected_impact == ref_gd.expected_impact


def test_boundary_only_tp_reads_and_no_unlocks():
    kg, state = _fixture()
    gd = CognitiveGoalSelector().select(state, kg)
    assert gd is not None
    methods = [c[0] for c in kg.calls]
    assert "get_prerequisites" in methods
    assert "get_exam_weight" in methods
    assert "get_transfer_targets" in methods
    assert "get_generated_edges" in methods
    # get_unlocks must NOT be part of the prototype selector surface (M1)
    assert "get_unlocks" not in methods
    # every parameterized KG read used a TP id (no word/bug/cluster leak)
    for name, arg in kg.calls:
        if name == "get_generated_edges":
            continue
        assert isinstance(arg, str) and arg.startswith("TP"), f"{name}({arg}) leaked non-TP id"


def test_no_forbidden_imports_in_new_modules():
    import goal_engine.common as cmn
    import goal_engine.selector as sel
    import goal_engine.strategy as stg

    # Only inspect real `import ...` / `from ... import` statements, not docstrings.
    import ast

    forbidden = ("core.misconception", "core.runtime", "student_model", "knowledge_graph")
    for mod in (sel, stg, cmn):
        tree = ast.parse(inspect.getsource(mod))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    imported.add(n.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported.add(node.module)
        for f in forbidden:
            # match module or submodule prefix (e.g. "core.runtime" matches "core")
            assert not any(
                imp == f or imp.startswith(f + ".") or f.startswith(imp + ".")
                for imp in imported
            ), f"{mod.__name__} must not import {f} (found {sorted(imported)})"
