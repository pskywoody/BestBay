# -*- coding: utf-8 -*-
"""demo_w6_cl1.py — W6-CL1 闭环 MVP 实证：Goal Engine → next_action 真实驱动。

W7.1 §5.3.9（integration-only，禁重写 Goal Engine）：翻 feature-flag 使
`select_goal_for()`（CognitiveGoalSelector）产出的 GoalDecision **真正驱动**
下一步训练动作，形成闭环：

    Diagnosis→StudentModel update→GoalSelector→GoalDecision
      →Training Action→Outcome(Bernoulli mastery)→StudentModel update

本脚本跑通真实链（非仅打印漂亮 GoalDecision）：
  * 实验状态以「教学点 TP」为单元（与 GoalSelector 的候选世界一致），
    `model.knowledge_state` 按 TP 记录掌握度，喂给 GoalSelector 真实排序；
  * 每轮用真实 `select_goal_for`（flag ON）选 target_skill(TP)，映射为训练动作；
  * 作答结果按 M5 Gate2/Gate3 协议 `Bernoulli(mastery)` 抽样（seed 可复现）；
  * 用真 BKT 回写 StudentModel 双视图 + learning_memory（供 weakness_ranking）；
  * 双 baseline 对照：A = BestBay Goal Policy（GoalSelector 驱动）/ B = Random（均匀随机选点）。

指标（复用 M5 测量口径，不另造体系）：score gain（平均掌握度增量）、
mastered 比例（MASTERED/FLUENT 占比，越高越好）、weak 剩余（NOVICE/LEARNING
占比，越低越好）、training efficiency（达 50% mastered 所需轮数）。多 seed
取均值 ± 95% CI（正态近似 z=1.96）。

用法：
    python backend/demo_w6_cl1.py                 # 默认 40 轮 × 5 seed，写 data/w6_cl1_report.{json,csv}
    python backend/demo_w6_cl1.py --iters 12 --seeds 3 --skills 30
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND_SRC = os.path.join(HERE, "src")
sys.path.insert(0, BACKEND_SRC)
sys.path.insert(0, HERE)

from student_model.models import StudentModel, StudentState5, MasteryPoint, KnowledgeState
from student_model.bkt import bkt_update, DEFAULT_BKT
from learning_policy.training_registry import training_for_tp, describe
from core.goal_adapter import select_goal_for
from knowledge_graph.graph import KnowledgeGraph


def _seed_state(model: StudentModel, tp_ids) -> None:
    """以 TP 为单元初始化实验状态（双视图同步），与 GoalSelector 候选世界对齐。"""
    for tp in tp_ids:
        model.knowledge_state[tp] = KnowledgeState(mastery=0.5)
        model.knowledge_mastery[tp] = MasteryPoint(mastery=0.5, first_seen="2026-08-14")


def _weakest(model: StudentModel, tp_ids) -> str:
    return min(tp_ids, key=lambda t: model.knowledge_state[t].mastery)


def _apply_outcome(model: StudentModel, tp: str, is_correct: bool) -> None:
    """真 BKT 回写双视图 + learning_memory（供 GoalSelector weakness_ranking）。"""
    mp = model.knowledge_mastery.setdefault(tp, MasteryPoint(mastery=0.5))
    mp.mastery = bkt_update(mp.mastery, is_correct, DEFAULT_BKT)
    ks = model.knowledge_state.setdefault(tp, KnowledgeState(mastery=0.5))
    ks.mastery = bkt_update(ks.mastery, is_correct, DEFAULT_BKT)
    model.learning_memory.append_event({
        "tp_id": tp, "correct": is_correct, "response_time_ms": 1000,
        "bug_id": None, "timestamp": "2026-08-14T00:00:00", "root_cause_tp": None,
    })


def _metrics(model: StudentModel, tp_ids) -> dict:
    if not tp_ids:
        return {"avg_mastery": 0.0, "mastered_frac": 0.0, "weak_remaining": 0}
    avg = sum(model.knowledge_state[t].mastery for t in tp_ids) / len(tp_ids)
    mastered = sum(
        1 for t in tp_ids
        if model.knowledge_state[t].mastery >= 0.6  # MASTERED/FLUENT 阈值
    )
    return {
        "avg_mastery": round(avg, 4),
        "mastered_frac": round(mastered / len(tp_ids), 4),
        "weak_remaining": len(tp_ids) - mastered,
    }


def run_closed_loop(baseline: str, tp_ids, n_iter: int, seed: int, kg: KnowledgeGraph) -> dict:
    """跑通单条闭环（单 seed）。baseline='goal' 用 GoalSelector 驱动；'random' 均匀随机。"""
    os.environ["BESTBAY_GOAL_SELECTOR"] = "on" if baseline == "goal" else "0"
    rng = random.Random(seed)

    model = StudentModel(user_id=f"cl1_{baseline}_{seed}")
    _seed_state(model, tp_ids)

    initial = _metrics(model, tp_ids)
    goal_driven_targets = 0
    iters_to_half = None

    for i in range(1, n_iter + 1):
        if baseline == "goal":
            gd = select_goal_for(model, kg, None)
            if gd is not None:
                goal_driven_targets += 1
                target = gd.target_skill if gd.target_skill in tp_ids else _weakest(model, tp_ids)
            else:
                target = _weakest(model, tp_ids)
        else:
            target = rng.choice(tp_ids)

        # 训练动作（闭环真实接线：GoalDecision.target_skill → training_for_tp）
        ta_id = training_for_tp(target)
        _ = describe(ta_id)  # 真实解析训练动作（供闭环 training 步骤消费）

        # 作答结果：M5 协议 Bernoulli(mastery) 抽样（可复现）
        p = model.knowledge_state[target].mastery
        is_correct = rng.random() < p
        _apply_outcome(model, target, is_correct)

        if iters_to_half is None and _metrics(model, tp_ids)["mastered_frac"] >= 0.5:
            iters_to_half = i

    final = _metrics(model, tp_ids)
    return {
        "baseline": baseline,
        "seed": seed,
        "n_iter": n_iter,
        "initial_avg_mastery": initial["avg_mastery"],
        "final_avg_mastery": final["avg_mastery"],
        "score_gain": round(final["avg_mastery"] - initial["avg_mastery"], 4),
        "mastered_frac": final["mastered_frac"],
        "weak_remaining": final["weak_remaining"],
        "goal_driven_targets": goal_driven_targets,
        "iters_to_half_mastery": iters_to_half if iters_to_half is not None else n_iter,
    }


def _ci_mean(values: list) -> tuple:
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0
    mean = sum(values) / n
    if n == 1:
        return mean, mean, mean
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    half = 1.96 * (var ** 0.5) / (n ** 0.5)
    return mean, mean - half, mean + half


def main(n_iter: int = 40, n_seeds: int = 5, n_skills: int = 40, out_dir: str = "data") -> dict:
    kg = KnowledgeGraph()
    tp_ids = list(kg.nodes.keys())[:n_skills] or ["TP001", "TP002", "TP003"]
    if len(tp_ids) < 2:
        tp_ids = tp_ids + [f"TP{i:03d}" for i in range(2, 6)]

    rows = []
    for baseline in ("goal", "random"):
        for seed in range(n_seeds):
            rows.append(run_closed_loop(baseline, tp_ids, n_iter, seed, kg))

    summary = {}
    for baseline in ("goal", "random"):
        sub = [r for r in rows if r["baseline"] == baseline]
        sg_m, sg_lo, sg_hi = _ci_mean([r["score_gain"] for r in sub])
        mf_m, mf_lo, mf_hi = _ci_mean([r["mastered_frac"] for r in sub])
        ef_m, ef_lo, ef_hi = _ci_mean([r["iters_to_half_mastery"] for r in sub])
        gd = sum(r["goal_driven_targets"] for r in sub)
        summary[baseline] = {
            "score_gain": {"mean": round(sg_m, 4), "ci95": [round(sg_lo, 4), round(sg_hi, 4)]},
            "mastered_frac": {"mean": round(mf_m, 4), "ci95": [round(mf_lo, 4), round(mf_hi, 4)]},
            "iters_to_half_mastery": {"mean": round(ef_m, 2), "ci95": [round(ef_lo, 2), round(ef_hi, 2)]},
            "goal_driven_targets_total": gd,
        }

    report = {
        "experiment": "W6-CL1 closed-loop MVP (Goal Engine -> next_action real drive)",
        "n_skills": len(tp_ids),
        "n_iter": n_iter,
        "n_seeds": n_seeds,
        "protocol": "Bernoulli(mastery) outcome sampling; real BKT update; real CognitiveGoalSelector (flag ON for A)",
        "summary": summary,
        "rows": rows,
    }

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "w6_cl1_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(out / "w6_cl1_report.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["baseline", "seed", "n_iter", "score_gain", "mastered_frac",
                    "weak_remaining", "goal_driven_targets", "iters_to_half_mastery"])
        for r in rows:
            w.writerow([r["baseline"], r["seed"], r["n_iter"], r["score_gain"],
                        r["mastered_frac"], r["weak_remaining"], r["goal_driven_targets"],
                        r["iters_to_half_mastery"]])

    print(f"[W6-CL1] skills={len(tp_ids)} iters={n_iter} seeds={n_seeds}")
    for b in ("goal", "random"):
        s = summary[b]
        print(f"  {b:6s} score_gain={s['score_gain']['mean']} (95%CI {s['score_gain']['ci95']}) | "
              f"mastered_frac={s['mastered_frac']['mean']} (95%CI {s['mastered_frac']['ci95']}) | "
              f"iters_to_half={s['iters_to_half_mastery']['mean']}")
    print(f"  goal-driven targets (A total): {summary['goal']['goal_driven_targets_total']}/{n_iter*n_seeds}")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=40)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--skills", type=int, default=40)
    ap.add_argument("--out", type=str, default="data")
    args = ap.parse_args()
    main(args.iters, args.seeds, args.skills, args.out)
