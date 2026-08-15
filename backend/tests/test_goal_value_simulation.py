# -*- coding: utf-8 -*-
"""Offline simulation: does adding exam_value improve Goal ranking?

Compares two scoring schemes over synthetic student profiles + a MockKG:

    CURRENT : score = mastery_gap + misconception + transfer
    FUTURE  : score = mastery_gap * exam_value * transfer
              where exam_value = ExamFrequency * ScoreImpact (from KG exam_usage)

This is a SELF-CONTAINED simulation. It does NOT import or modify the real
GoalSelector / Runtime / KG (per task constraints). It only exercises the two
toy formulas specified by the simulation brief and reports ranking behaviour.

Verifies the focus case (A=low-freq/hard-to-fix  vs  B=high-freq/easy-to-improve)
and an aggregate batch for low-value-dominance analysis.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)


class MockKG:
    """Minimal KG stand-in providing only what the simulation reads."""

    def __init__(self, exam_usages, transfer_targets):
        self._exam = exam_usages
        self._transfer = transfer_targets

    def get_exam_weight(self, tp):
        return dict(self._exam.get(tp, {}))

    def get_transfer_targets(self, tp):
        return list(self._transfer.get(tp, []))

    def get_prerequisites(self, tp):
        return []

    def get_unlocks(self, tp):
        return []

    def get_generated_edges(self):
        return []


# ---------------------------------------------------------------------------
# exam_value (exam-side only, to avoid double-counting gap/transfer)
# ---------------------------------------------------------------------------
def exam_value(kg, tp):
    u = kg.get_exam_weight(tp) or {}
    if not u:
        return 0.0
    freq = min(1.0, sum(u.values()) / 3.0)
    impact = min(1.0, max(u.values()) / 2.0)
    return freq * impact


def _transfer(state, kg, tp):
    if tp in state.get("transfer", {}):
        return state["transfer"][tp]
    tt = kg.get_transfer_targets(tp) or []
    ws = [t["weight"] for t in tt if isinstance(t, dict)]
    return max(ws) if ws else 0.0


def score_current(state, kg, tp):
    g = 1.0 - state["mastery"].get(tp, 0.0)
    m = max(
        [x["confidence"] for x in state["misconceptions"] if tp in (x.get("tp_ids") or [])]
        or [0.0]
    )
    t = _transfer(state, kg, tp)
    return g + m + t


def score_future(state, kg, tp):
    g = 1.0 - state["mastery"].get(tp, 0.0)
    ev = exam_value(kg, tp)
    t = _transfer(state, kg, tp)
    return g * ev * t


def rank(model, state, kg, tps):
    fn = score_current if model == "current" else score_future
    scored = [(fn(state, kg, tp), tp) for tp in tps]
    scored.sort(key=lambda kv: kv[0], reverse=True)
    return scored


# ---------------------------------------------------------------------------
# Focus case (user-specified): A = low-freq / hard-to-fix ; B = high-freq / easy
# ---------------------------------------------------------------------------
def focus_kg():
    return MockKG(
        exam_usages={
            "TP_A": {"grammar_fill": 0.3},            # low exam frequency
            "TP_B": {"reading": 0.95, "writing": 0.7},  # high exam frequency
        },
        transfer_targets={
            "TP_A": [{"tp": "X", "weight": 0.2}],   # hard to fix -> low transfer
            "TP_B": [{"tp": "Y", "weight": 0.8}],   # easy to improve -> high transfer
        },
    )


def focus_state():
    # A also carries a persistent misconception (recurring, "hard to fix");
    # B is a plain knowledge gap that is high-stakes and easy to improve.
    return {
        "mastery": {"TP_A": 0.5, "TP_B": 0.4},
        "weakness_ranking": [
            {"tp_id": "TP_A", "blame": 0.8},
            {"tp_id": "TP_B", "blame": 0.5},
        ],
        "misconceptions": [
            {"bug_id": "B", "name": "x", "confidence": 0.8, "tp_ids": ["TP_A"]}
        ],
        "transfer": {},
    }


def test_focus_current_prefers_low_value_A():
    kg, state = focus_kg(), focus_state()
    cur = rank("current", state, kg, ["TP_A", "TP_B"])
    assert cur[0][1] == "TP_A", f"current top-1 = {cur[0][1]}, expected TP_A (low-value dominates)"


def test_focus_future_prefers_high_value_B():
    kg, state = focus_kg(), focus_state()
    fut = rank("future", state, kg, ["TP_A", "TP_B"])
    assert fut[0][1] == "TP_B", f"future top-1 = {fut[0][1]}, expected TP_B (high-value)"


def test_focus_ranking_changes():
    kg, state = focus_kg(), focus_state()
    cur = [tp for _, tp in rank("current", state, kg, ["TP_A", "TP_B"])]
    fut = [tp for _, tp in rank("future", state, kg, ["TP_A", "TP_B"])]
    assert cur != fut, "ranking should change between current and future models"


# ---------------------------------------------------------------------------
# Aggregate batch: do low-value nodes dominate under CURRENT but not FUTURE?
# ev and transfer are DECOUPLED so the two models can disagree.
# ---------------------------------------------------------------------------
def _batch_kg():
    exam = {
        "TPv1": {"reading": 0.95, "writing": 0.7},   # value: high ev
        "TPv2": {"grammar_fill": 0.85},               # value: high ev
        "TPv3": {"cloze": 0.8},                       # value: high ev
        "TPh1": {"grammar_fill": 0.1},                # hub: low ev, high transfer
        "TPh2": {"writing": 0.15},                    # hub: low ev, high transfer
        "TPl1": {"reading": 0.4},                     # mid
        "TPl2": {"cloze": 0.45},                      # mid
        "TPz1": {},                                    # zero ev
        "TPm1": {"writing": 0.3},                      # mid-low ev, high transfer
        "TPm2": {"reading": 0.75},                     # high ev, low transfer
        "TPm3": {"grammar_fill": 0.5},                # mid
    }
    transfer = {
        "TPv1": [{"tp": "X", "weight": 0.5}],
        "TPv2": [{"tp": "X", "weight": 0.45}],
        "TPv3": [{"tp": "X", "weight": 0.4}],
        "TPh1": [{"tp": "X", "weight": 0.9}],
        "TPh2": [{"tp": "X", "weight": 0.85}],
        "TPl1": [{"tp": "X", "weight": 0.6}],
        "TPl2": [{"tp": "X", "weight": 0.55}],
        "TPz1": [{"tp": "X", "weight": 0.3}],
        "TPm1": [{"tp": "X", "weight": 0.7}],
        "TPm2": [{"tp": "X", "weight": 0.3}],
        "TPm3": [{"tp": "X", "weight": 0.55}],
    }
    return MockKG(exam, transfer), list(exam.keys())


def _gen_states(tps, n=40, seed=20260811):
    rng = random.Random(seed)
    states = []
    for _ in range(n):
        k = rng.randint(3, 6)
        weak = rng.sample(tps, k)
        mastery = {t: round(rng.uniform(0.1, 0.8), 2) for t in weak}
        misconceptions = []
        if rng.random() < 0.5:
            misconceptions = [
                {
                    "bug_id": "B",
                    "name": "x",
                    "confidence": round(rng.uniform(0.5, 0.9), 2),
                    "tp_ids": [rng.choice(weak)],
                }
            ]
        states.append(
            {
                "mastery": mastery,
                "weakness_ranking": [{"tp_id": t, "blame": rng.uniform(0.3, 1.0)} for t in weak],
                "misconceptions": misconceptions,
                "transfer": {},
            }
        )
    return states


def test_future_top1_has_higher_exam_value():
    kg, tps = _batch_kg()
    states = _gen_states(tps, n=40)
    cur_ev, fut_ev = [], []
    for st in states:
        cur_top = rank("current", st, kg, tps)[0][1]
        fut_top = rank("future", st, kg, tps)[0][1]
        cur_ev.append(exam_value(kg, cur_top))
        fut_ev.append(exam_value(kg, fut_top))
    avg_cur = sum(cur_ev) / len(cur_ev)
    avg_fut = sum(fut_ev) / len(fut_ev)
    print(f"\n[sim] avg exam_value of chosen node: current={avg_cur:.3f} future={avg_fut:.3f}")
    assert avg_fut > avg_cur, (
        f"future model should prefer higher exam-value nodes "
        f"(current={avg_cur:.3f} <= future={avg_fut:.3f})"
    )


def test_future_suppresses_zero_transfer_low_value():
    kg, tps = _batch_kg()
    # A state where the only weak node with high transfer is also low-ev (hub),
    # and a high-ev node exists with lower transfer.
    st = {
        "mastery": {"TPh1": 0.2, "TPm2": 0.2, "TPz1": 0.1},
        "weakness_ranking": [
            {"tp_id": "TPh1", "blame": 0.9},
            {"tp_id": "TPm2", "blame": 0.6},
            {"tp_id": "TPz1", "blame": 0.4},
        ],
        "misconceptions": [],
        "transfer": {},
    }
    cur_top = rank("current", st, kg, tps)[0][1]
    fut_top = rank("future", st, kg, tps)[0][1]
    # current may pick the zero-ev hub (high transfer); future must not pick zero-ev TPz1
    assert fut_top != "TPz1", "future must never top-rank a zero-exam-value node"
    print(f"\n[sim] suppression case: current={cur_top} future={fut_top}")


if __name__ == "__main__":
    # quick manual summary when run directly
    kg, tps = _batch_kg()
    states = _gen_states(tps, n=40)
    cur_ev, fut_ev = [], []
    for st in states:
        cur_ev.append(exam_value(kg, rank("current", st, kg, tps)[0][1]))
        fut_ev.append(exam_value(kg, rank("future", st, kg, tps)[0][1]))
    print("avg exam_value chosen | current:", round(sum(cur_ev) / len(cur_ev), 3),
          "future:", round(sum(fut_ev) / len(fut_ev), 3))
