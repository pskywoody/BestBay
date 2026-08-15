# -*- coding: utf-8 -*-
"""W6-CL1 独占测试：Goal Engine 的 GoalDecision 真正驱动 Orchestrator.next_action。

验证 §5.3.9 闭环契约：
  - feature-flag ON 时，Orchestrator.run 的 next_action 被 GoalDecision 覆盖：
    * ``goal_driven == True``
    * ``training_action_id`` 由 ``training_for_tp(GoalDecision.target_skill)`` 解析
    * ``target_tp`` / ``goal_target_skill`` 等于 GoalDecision.target_skill
    * 可解释字段 goal_reason / goal_type / goal_expected_impact 透传
  - feature-flag OFF 时，next_action 保持 decide_policy 原样（无 goal_driven 字段），
    行为与改前 100% 一致（守 ADR-007/009 冻结边界）。

作用域：本文件单跑（verify_task.py 独占），不触发全量 flake。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BACKEND_SRC = (HERE / ".." / "src").resolve()
BACKEND = HERE.parent.resolve()
for p in (str(BACKEND_SRC), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from student_model.models import StudentModel, KnowledgeState  # noqa: E402
from goal_engine.contracts import GoalDecision, ConfidenceBreakdown, ScoreBreakdown  # noqa: E402
from core.orchestrator import Orchestrator  # noqa: E402
from core.event_bus import EventBus  # noqa: E402
from core.goal_adapter import apply_goal_decision, select_goal_for  # noqa: E402
from learning_policy.training_registry import training_for_tp  # noqa: E402
from knowledge_graph.graph import KnowledgeGraph  # noqa: E402


class _Session:
    """Orchestrator 所需的最小 session 包装（不落盘，测试用）。"""

    def __init__(self, model: StudentModel):
        self.model = model

    def save(self):
        return None


def _build_model(graph: KnowledgeGraph, n: int = 6) -> StudentModel:
    """构造带候选池的模型：knowledge_state 填充 + 错答记录形成 weakness_ranking。"""
    nodes = list(graph.nodes.keys())[:n]
    model = StudentModel(user_id="w6cl1_test")
    for tp in nodes:
        model.knowledge_state[tp] = KnowledgeState(mastery=0.4)
    # 错答记录 -> learning_memory -> weakness_ranking（GoalSelector 候选池来源）
    for tp in nodes:
        model.record_attempt(
            tp_id=tp,
            question_id=f"base_{tp}",
            user_input="x",
            correct_answer="y",
            is_correct=False,
            error_type="concept_confusion",
            primary_bug=f"ERR_{tp}",
        )
    return model


def _fake_goal_decision(target_skill: str) -> GoalDecision:
    return GoalDecision(
        target_skill=target_skill,
        knowledge_path=[target_skill],
        reason=["root_cause: highest blame", "prereq: ready"],
        confidence=0.82,
        confidence_detail=ConfidenceBreakdown(0.9, 0.8, 0.82),
        horizon="short_term",
        goal_type="remediation",
        expected_impact=0.12,
        score_breakdown=ScoreBreakdown(),
        weights_used={"root_cause": 0.35},
    )


# ---------------------------------------------------------------------------
# 1) 单元：apply_goal_decision（单一适配 sink）确定性契约
# ---------------------------------------------------------------------------
def test_apply_goal_decision_drives_next_action():
    target = "TP001"
    next_action = {
        "target_tp": None,
        "training_action_id": "TA_DIAGNOSTIC",
        "reason": "legacy decide_policy reason",
    }
    gd = _fake_goal_decision(target)

    driven = apply_goal_decision(gd, next_action)

    # 目标技能经 training_for_tp 解析为训练动作，真正驱动 next_action
    assert driven["goal_driven"] is True
    assert driven["training_action_id"] == training_for_tp(target)
    assert driven["target_tp"] == target
    assert driven["goal_target_skill"] == target
    assert driven["goal_reason"] == list(gd.reason)
    assert driven["goal_type"] == "remediation"
    assert driven["goal_expected_impact"] == 0.12
    # 纯函数：入参未被原地修改（守 decide_policy 返回值不可变）
    assert next_action["training_action_id"] == "TA_DIAGNOSTIC"
    assert "goal_driven" not in next_action


def test_apply_goal_decision_none_returns_unchanged():
    next_action = {"training_action_id": "TA_DIAGNOSTIC", "target_tp": None}
    assert apply_goal_decision(None, next_action) is next_action


# ---------------------------------------------------------------------------
# 2) 集成：Orchestrator.run 在 flag ON/OFF 下行为正确
# ---------------------------------------------------------------------------
@pytest.fixture
def graph():
    return KnowledgeGraph()


def test_orchestrator_run_goal_driven_flag_on(graph, monkeypatch):
    monkeypatch.setenv("BESTBAY_GOAL_SELECTOR", "on")
    model = _build_model(graph)
    gd = select_goal_for(model, graph, None)
    assert gd is not None, "候选池非空时 GoalSelector 必须产出 GoalDecision"
    target = gd.target_skill

    orch = Orchestrator(graph)
    session = _Session(model)
    q = {
        "question_id": "q1",
        "question_type": "",  # 触发 _run_legacy（KG 路径）
        "tp_id": target,
        "user_input": "A",
        "correct_answer": "A",
        "response_time_ms": 1000,
    }
    out = orch.run(session, q)
    na = out["next_action"]

    # GoalDecision 真正驱动了 next_action
    assert na.get("goal_driven") is True
    assert na["training_action_id"] == training_for_tp(target)
    assert na["target_tp"] == target
    assert na["goal_target_skill"] == target
    # goal_decision 字段也作为可观测输出透传（不污染 diagnosis / root_cause / mastery）
    assert out["goal_decision"] is not None
    assert out["goal_decision"]["target_skill"] == target


def test_orchestrator_run_legacy_flag_off(graph, monkeypatch):
    monkeypatch.setenv("BESTBAY_GOAL_SELECTOR", "0")
    model = _build_model(graph)

    orch = Orchestrator(graph)
    session = _Session(model)
    tp = list(model.knowledge_state.keys())[0]
    q = {
        "question_id": "q1",
        "question_type": "",
        "tp_id": tp,
        "user_input": "A",
        "correct_answer": "A",
        "response_time_ms": 1000,
    }
    out = orch.run(session, q)
    na = out["next_action"]

    # flag OFF：next_action 不含 goal_driven（= decide_policy 原样）
    assert "goal_driven" not in na
    assert na.get("goal_driven") is not True
    # goal_decision 可观测字段为 None（绝不改动既有字段语义）
    assert out["goal_decision"] is None


# ---------------------------------------------------------------------------
# 3) 回归：事件总线发布的 policy_decided / training_ready 必须携带 goal-driven 动作
#    （发布须在 apply_goal_decision 覆盖 next_action 之后；W6-CL1 闭环 bug 修复）
# ---------------------------------------------------------------------------
class _RecordingBus(EventBus):
    """记录所有发布事件，供断言发布顺序 / 内容。"""

    def __init__(self):
        super().__init__()
        self.events = []

    def publish(self, event, payload):
        self.events.append((event, payload))
        super().publish(event, payload)


def test_orchestrator_publishes_goal_driven_event(graph, monkeypatch):
    """flag ON 时，事件总线发出的 policy_decided / training_ready 须与返回的
    goal-driven next_action 完全一致 —— 否则 backend training_runtime 会拿到
    decide_policy 旧值（W6-CL1 发布顺序 bug）。"""
    monkeypatch.setenv("BESTBAY_GOAL_SELECTOR", "on")
    model = _build_model(graph)
    gd = select_goal_for(model, graph, None)
    assert gd is not None, "候选池非空时 GoalSelector 必须产出 GoalDecision"
    target = gd.target_skill

    bus = _RecordingBus()
    orch = Orchestrator(graph, event_bus=bus)
    session = _Session(model)
    q = {
        "question_id": "q1",
        "question_type": "",  # 触发 _run_legacy（KG 路径）
        "tp_id": target,
        "user_input": "A",
        "correct_answer": "A",
        "response_time_ms": 1000,
    }
    out = orch.run(session, q)
    na = out["next_action"]

    # 返回值已 goal-driven（既有测试已覆盖），此处聚焦事件总线
    assert na.get("goal_driven") is True
    assert na["training_action_id"] == training_for_tp(target)

    policy_events = [p for (e, p) in bus.events if e == "policy_decided"]
    training_events = [p for (e, p) in bus.events if e == "training_ready"]
    assert policy_events, "必须发布 policy_decided 事件"
    assert training_events, "必须发布 training_ready 事件"

    # 最后发布的 policy_decided 须等于覆盖后的 goal-driven next_action
    last_policy = policy_events[-1]
    assert last_policy.get("goal_driven") is True
    assert last_policy["training_action_id"] == training_for_tp(target)
    assert last_policy["training_action_id"] == na["training_action_id"]
    # 最后发布的 training_ready（裸 TA_*）须等于 goal-driven 训练动作
    assert training_events[-1] == training_for_tp(target)
