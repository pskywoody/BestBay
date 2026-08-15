# -*- coding: utf-8 -*-
"""Phase 1.3.3-B GoalSelector —— Selection strategy (consolidated).

Holds candidate ranking, target selection, and GoalDecision assembly
(horizon/type, reasons, knowledge_path, confidence_detail). All shared logic is
delegated to ``goal_engine.common`` (single source of truth) so this module
stays a thin orchestration layer and never duplicates ``reference_select``.

Read-only deps: goal_engine.contracts (dataclasses + constants + scoring model),
goal_engine.common (shared reference helpers).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from goal_engine.common import (
    build_ai_conf_map,
    build_knowledge_path,
    compute_confidence_breakdown,
    decide_goal_type_and_horizon,
    top_reasons,
)
from goal_engine.contracts import (
    DEFAULT_WEIGHTS,
    GoalDecision,
    KGReadable,
    ScoreBreakdown,
    StudentState,
    candidate_pool,
    score_candidate,
)


def rank_candidates(
    state: StudentState,
    kg: KGReadable,
    *,
    weights: Optional[Dict[str, float]] = None,
    ai_map: Optional[Dict[Tuple[str, str], float]] = None,
) -> List[Tuple[float, bool, float, str, ScoreBreakdown]]:
    """Enumerate + score all candidates; return sorted (weighted_sum desc, root, blame)."""
    w = weights or DEFAULT_WEIGHTS
    am = ai_map if ai_map is not None else build_ai_conf_map(kg)
    scored = []
    for tp in candidate_pool(state, kg):
        bd = score_candidate(state, kg, tp, weights=w, ai_map=am)
        is_root = (tp == state.root_cause_tp)
        blame = state.blame_of(tp)
        scored.append((bd.weighted_sum, is_root, blame, tp, bd))
    scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    return scored


def build_goal_decision(
    state: StudentState,
    kg: KGReadable,
    target: str,
    breakdown: ScoreBreakdown,
    *,
    weights: Optional[Dict[str, float]] = None,
    ai_map: Optional[Dict[Tuple[str, str], float]] = None,
    expected_impact_gain: float = 0.15,
) -> GoalDecision:
    """Assemble a GoalDecision for the chosen target (delegates to common helpers)."""
    w = weights or DEFAULT_WEIGHTS
    am = ai_map if ai_map is not None else build_ai_conf_map(kg)

    mastery = state.mastery.get(target, 0.0)
    goal_type, horizon = decide_goal_type_and_horizon(
        target, mastery, breakdown.transfer_potential
    )
    reasons = top_reasons(breakdown, w)
    path = build_knowledge_path(kg, target)
    confidence_detail = compute_confidence_breakdown(state, kg, target, breakdown, am)

    return GoalDecision(
        target_skill=target,
        knowledge_path=path,
        reason=reasons,
        confidence=breakdown.action_confidence,
        confidence_detail=confidence_detail,
        horizon=horizon,
        goal_type=goal_type,
        expected_impact=round(breakdown.weighted_sum * expected_impact_gain, 4),
        score_breakdown=breakdown,
        weights_used=dict(w),
        intervention_plan=None,
    )


__all__ = ["rank_candidates", "build_goal_decision"]
