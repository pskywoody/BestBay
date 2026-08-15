# -*- coding: utf-8 -*-
"""W6-CL1 实证验收（pytest）：真实闭环跑通 + Goal Engine ≥ Random（固定种子）。

复用 demo_closed_loop 的真实 runtime（Orchestrator.run 每步实更新 StudentModel +
Goal Engine 实决 next_action），仅断言验收 Gate ②/⑤：
  - 真实闭环（非仅打印 GoalDecision）：goal-driven 在 Goal Engine 选中的高价值弱项
    T* 上掌握度显著提升，且有限步内达精通；
  - 2 baseline 对照：固定种子下，goal-driven 增益显著优于 Random 基线。

作用域：单跑（verify_task.py 独占），不触发全量 flake。
"""
from __future__ import annotations

import os
import sys
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent.resolve()
REPO = BACKEND.parent.resolve()
for p in (str(BACKEND), str(REPO), str(BACKEND / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import demo_closed_loop as cl  # noqa: E402
from knowledge_graph.graph import KnowledgeGraph  # noqa: E402


def test_closed_loop_real_runtime_goal_beats_random():
    # 隔离：保存并恢复 feature-flag 环境变量，避免污染/被污染于全集顺序下的全局态。
    _env_key = "BESTBAY_GOAL_SELECTOR"
    _env_saved = os.environ.get(_env_key)
    try:
        os.environ[_env_key] = "1"
        graph = KnowledgeGraph()
        nodes = list(graph.nodes.keys())
        rng = random.Random(cl.SEED_BASE)
        treat, rand = [], []
        for _ in range(cl.STUDENTS):
            os.environ[_env_key] = "1"  # run_control 会改回 "0"，每轮 treatment 前再显式置位
            tr = cl.run_treatment(graph, nodes, cl.STEPS, rng)
            rc = cl.run_control("random", graph, nodes, cl.STEPS, rng, tr["t_star"])
            treat.append(tr)
            rand.append(rc)

        goal_gain = sum(r["gain"] for r in treat) / len(treat)
        rand_gain = sum(r["gain"] for r in rand) / len(rand)

        # 验收 Gate ②：真实闭环——Goal Engine 选中弱项增益必须显著优于随机基线
        assert goal_gain > rand_gain, (
            f"goal-driven 增益 {goal_gain:+.4f} 应 > 随机基线 {rand_gain:+.4f}")
        # 真实闭环：goal-driven 在 STEPS 内把 T* 练到达精通阈值
        assert max(r["steps_to_master"] for r in treat) <= cl.STEPS
        # 增益明显为正（与已生成报告一致，~+0.75）
        assert goal_gain > 0.5, f"goal 增益应明显为正，实测 {goal_gain:+.4f}"
        # 随机基线在 T* 命中极少（设计使然），故增益远低
        assert rand_gain < goal_gain
    finally:
        # 还原环境变量，避免把 "0"（run_control 末尾设置）泄漏给后续测试。
        if _env_saved is None:
            os.environ.pop(_env_key, None)
        else:
            os.environ[_env_key] = _env_saved
