# -*- coding: utf-8 -*-
"""GoalSelector shared reference helpers —— single source of truth.

Lifted out of `contracts.reference_select` and the Phase 0 prototype
(`strategy.py` / `scoring.py`) so that `reference_select` and
`CognitiveGoalSelector` consume *identical* logic. These are REFERENCE
implementations (replaceable). Only the epistemic-discount POLICY
—— AI-generated edges are discounted by their `knowledge_graph_meta.json`
confidence, expert edges weight 1.0 —— is frozen (see `contracts.py`).

Dependency discipline (no import cycle with the frozen contract layer):
this module imports ONLY dataclasses/constants from `goal_engine.contracts`
(nothing else). `contracts.reference_select` / `contracts.score_candidate`
import the helpers from here *lazily* (inside the function body), so there is
no module-level circular import.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from goal_engine.contracts import (
    ADVANCEMENT_TRANSFER_FLOOR,
    ConfidenceBreakdown,
    REMEDIATION_MAX_MASTERY,
    REINFORCEMENT_MAX_MASTERY,
    ScoreBreakdown,
    StudentState,
)


def build_ai_conf_map(kg) -> Dict[Tuple[str, str], float]:
    """Build ``{(tp, requires): confidence}`` for AI-generated edges.

    Mirrors the former ``contracts._build_ai_conf_map``. Expert edges are
    absent (default 1.0). This is the unique source consumed by both
    ``reference_select`` and ``CognitiveGoalSelector``.
    """
    m: Dict[Tuple[str, str], float] = {}
    for e in kg.get_generated_edges():
        tp = e.get("tp")
        req = e.get("requires")
        if tp and req:
            conf = float(e.get("confidence", 1.0))
            key = (tp, req)
            m[key] = min(m.get(key, conf), conf)
    return m


def knowledge_confidence(
    kg, target: str, ai_map: Dict[Tuple[str, str], float]
) -> float:
    """Expert-edge ratio for ``target``: min AI-conf over its prerequisites, else 1.0."""
    requires = kg.get_prerequisites(target)
    if not requires:
        return 1.0
    return min((ai_map.get((target, p), 1.0) for p in requires), default=1.0)


def compute_confidence_breakdown(
    state: StudentState,
    kg,
    target: str,
    breakdown: ScoreBreakdown,
    ai_map: Dict[Tuple[str, str], float],
) -> ConfidenceBreakdown:
    """Assemble the 3-concept ``ConfidenceBreakdown`` (reference implementation).

    - knowledge_confidence: expert-edge ratio (epistemic discount).
    - diagnosis_confidence: misconception hit confidence, else root-cause/blame proxy.
    - action_confidence: the ``score_candidate`` action confidence (unchanged).
    """
    kc = knowledge_confidence(kg, target, ai_map)
    mc_hits = [
        float(m.get("confidence", 0.0))
        for m in state.misconceptions
        if target in (m.get("tp_ids") or [])
    ]
    dc = max(mc_hits) if mc_hits else (0.6 if target == state.root_cause_tp else 0.5)
    return ConfidenceBreakdown(
        knowledge_confidence=kc,
        diagnosis_confidence=dc,
        action_confidence=breakdown.action_confidence,
    )


def decide_goal_type_and_horizon(
    _tp: str, mastery: float, transfer_potential: float
):
    """Derive ``goal_type`` + ``horizon`` from mastery and transfer potential."""
    if mastery < REMEDIATION_MAX_MASTERY:
        return "remediation", "short_term"
    if mastery <= REINFORCEMENT_MAX_MASTERY:
        return "reinforcement", "mid_term"
    if transfer_potential >= ADVANCEMENT_TRANSFER_FLOOR:
        return "advancement", "long_term"
    return "reinforcement", "mid_term"


def collect_prereq_chain(kg, tp: str) -> List[str]:
    """All prerequisite deps of ``tp``, depth-first, de-duplicated (deepest first)."""
    visited: set = set()
    result: List[str] = []

    def dfs(cur):
        for p in kg.get_prerequisites(cur):
            if p not in visited:
                visited.add(p)
                dfs(p)
                result.append(p)

    dfs(tp)
    return result


def build_knowledge_path(kg, tp: str) -> List[str]:
    """Cognitive dependency chain (deepest prereq first, target last)."""
    return collect_prereq_chain(kg, tp) + [tp]


_SIG_ATTR = {
    "root_cause": "root_cause_signal",
    "prereq": "prereq_readiness",
    "exam": "exam_weight",
    "transfer": "transfer_potential",
    "misconception": "misconception_alignment",
}


def top_reasons(breakdown: ScoreBreakdown, weights: Dict[str, float]) -> List[str]:
    """Top-2 contributing signal labels by ``weight * signal`` (explainability)."""
    contrib = {
        name: weights[name] * getattr(breakdown, _SIG_ATTR[name])
        for name in weights
    }
    ranked = sorted(contrib.items(), key=lambda kv: kv[1], reverse=True)
    return [name for name, val in ranked[:2] if val > 0.0]


__all__ = [
    "build_ai_conf_map",
    "knowledge_confidence",
    "compute_confidence_breakdown",
    "decide_goal_type_and_horizon",
    "collect_prereq_chain",
    "build_knowledge_path",
    "top_reasons",
]
