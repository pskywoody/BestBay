# -*- coding: utf-8 -*-
"""Phase 1.3.3-B GoalSelector —— Production implementation prototype (Phase 0).

Implements the GoalSelector contract (`select(state, kg) -> Optional[GoalDecision]`)
as a concrete class, providing a drop-in alternative to `reference_select` while
keeping behavior parity. Scoring math is reused from contracts.py via the scoring
adapter; only ranking + decision assembly live here (strategy), so production tuning
can replace strategy without touching the frozen contracts.py.

Does NOT modify: contracts.py / Runtime / KG schema / SRS / frontend.
"""
from __future__ import annotations

from typing import Dict, Optional

from goal_engine.contracts import GoalDecision, KGReadable, StudentState
from goal_engine.common import build_ai_conf_map
from goal_engine.strategy import build_goal_decision, rank_candidates


class CognitiveGoalSelector:
    """Production GoalSelector prototype (parity-equivalent to reference_select)."""

    def __init__(
        self,
        *,
        weights: Optional[Dict[str, float]] = None,
        expected_impact_gain: float = 0.15,
    ) -> None:
        self.weights = weights  # None -> DEFAULT_WEIGHTS inside score_candidate
        self.expected_impact_gain = expected_impact_gain

    def select(
        self, state: StudentState, kg: KGReadable
    ) -> Optional[GoalDecision]:
        ai_map = build_ai_conf_map(kg)
        scored = rank_candidates(state, kg, weights=self.weights, ai_map=ai_map)
        if not scored:
            return None
        _, _, _, target, bd = scored[0]
        return build_goal_decision(
            state,
            kg,
            target,
            bd,
            weights=self.weights,
            ai_map=ai_map,
            expected_impact_gain=self.expected_impact_gain,
        )


def select_goal(
    state: StudentState, kg: KGReadable, **kwargs
) -> Optional[GoalDecision]:
    """Module-level convenience mirroring reference_select's call shape."""
    return CognitiveGoalSelector(**kwargs).select(state, kg)


__all__ = ["CognitiveGoalSelector", "select_goal"]
