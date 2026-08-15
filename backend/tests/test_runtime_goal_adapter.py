# -*- coding: utf-8 -*-
"""Phase 1 Runtime Adapter 集成测试（A-E 共 5 项）。

验证 Runtime -> GoalSelector 的 feature-flag 接线：
  A) mastery 抽取（R7 缺口）：build_student_state 正确抽取 knowledge_state.mastery。
  B) flag OFF 回归：goal_decision 为 None，next_action/diagnosis 完整无回归。
  C) flag ON 集成：经公开 API 填充 weakness，select_goal_for 返回非 None 的 GoalDecision。
  D) parity C2：CognitiveGoalSelector 与 reference_select 在真实 KG 上 target_skill 一致。
  E) KGReadable 边界：flag ON 下调 select_goal_for 不抛异常；若有决策则含 target_skill。

严格遵守：
  - 绝不写入 data/users（使用 tempfile.mkdtemp 临时目录）。
  - 绝不设置 CODEBUDDY_SAFE_DELETE_SANDBOX。
  - 不修改任何冻结契约 / KG schema / 入口。
"""
import os
import sys
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

import pytest  # noqa: E402

from student_model.models import StudentModel, KnowledgeState  # noqa: E402
from student_model.repository import StudentRepository  # noqa: E402
from core.runtime import Runtime  # noqa: E402
from core.goal_adapter import (  # noqa: E402
    is_goal_selector_enabled,
    build_student_state,
    select_goal_for,
)
from goal_engine.contracts import StudentState, reference_select  # noqa: E402
from goal_engine.selector import CognitiveGoalSelector  # noqa: E402
from knowledge_graph.graph import KnowledgeGraph  # noqa: E402


def _make_runtime_with_tmp_repo():
    """用临时 users 目录构造 Runtime，避免触碰 data/users。"""
    tmp = tempfile.mkdtemp(prefix="bestbay_adapter_users_")
    repo = StudentRepository(users_dir=tmp)
    rt = Runtime(repository=repo)
    return rt, tmp


def _teardown(tmp):
    try:
        shutil.rmtree(tmp)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# A) mastery 抽取（R7 缺口）
# ---------------------------------------------------------------------------
def test_a_mastery_extraction():
    """build_student_state 必须按 tp_id 抽取 knowledge_state 中的 mastery。"""
    model = StudentModel(user_id="uA")
    model.knowledge_state["TP001"] = KnowledgeState(mastery=0.35)
    model.knowledge_state["TP002"] = KnowledgeState(mastery=0.82)

    state = build_student_state(model)

    assert isinstance(state, StudentState)
    assert state.mastery == {"TP001": 0.35, "TP002": 0.82}
    assert state.mastery.get("TP001") == 0.35
    assert state.mastery.get("TP002") == 0.82
    # root_cause_tp 在无弱点时应回退为 None（未填充 weakness_ranking）
    assert state.root_cause_tp is None
    # Phase 1 transfer 留空（KG fallback，符合 M4 不变量）
    assert state.transfer == {}


# ---------------------------------------------------------------------------
# B) flag OFF 回归
# ---------------------------------------------------------------------------
def test_b_flag_off_no_regression(monkeypatch):
    """flag 未启用时 goal_decision 为 None，既有字段完整无回归。"""
    monkeypatch.delenv("BESTBAY_GOAL_SELECTOR", raising=False)
    assert is_goal_selector_enabled() is False

    rt, tmp = _make_runtime_with_tmp_repo()
    try:
        res = rt.process(
            "uB",
            {
                "tp_id": "TP001",
                "user_input": "wrong",
                "correct_answer": "right",
                "response_time_ms": 2000,
                "question_id": "qB",
            },
        )
        # 既有契约键必须存在
        for key in ("diagnosis", "root_cause", "mastery", "next_action"):
            assert key in res, f"回归：缺失既有键 {key}"
        assert res["diagnosis"], "diagnosis 不应为空"
        assert res["next_action"], "next_action 不应为空"
        # 新增键存在且为 None（flag OFF）
        assert "goal_decision" in res
        assert res["goal_decision"] is None
    finally:
        _teardown(tmp)


# ---------------------------------------------------------------------------
# C) flag ON 集成
# ---------------------------------------------------------------------------
def test_c_flag_on_select_goal_for_integration(monkeypatch):
    """flag ON 时，经原始事件填充 weakness，select_goal_for 返回 GoalDecision。"""
    monkeypatch.setenv("BESTBAY_GOAL_SELECTOR", "on")
    assert is_goal_selector_enabled() is True

    model = StudentModel(user_id="uC")
    # 写入一条错答事件，使 learning_memory.analyze() 产出 weakness_ranking
    model.learning_memory.append_event(
        {
            "tp_id": "TP001",
            "correct": False,
            "response_time_ms": 3000,
            "bug_id": "B001",
            "timestamp": "2026-08-11T00:00:00",
            "root_cause_tp": None,
        }
    )

    decision = select_goal_for(model, KnowledgeGraph())
    assert decision is not None
    assert isinstance(decision.target_skill, str)
    assert decision.target_skill.startswith("TP")


# ---------------------------------------------------------------------------
# D) parity C2：selector 与 reference_select 在真实 KG 上一致
# ---------------------------------------------------------------------------
def test_d_parity_c2_with_real_kg():
    """手动构造 StudentState，断言 CognitiveGoalSelector 与 reference_select
    在真实 KnowledgeGraph 上选出相同的 target_skill（且两者皆非 None）。"""
    kg = KnowledgeGraph()
    state = StudentState(
        mastery={"TP001": 0.9, "TP002": 0.4, "TP003": 0.2},
        root_cause_tp="TP001",
        weakness_ranking=[
            {"tp_id": "TP003", "blame": 0.8},
            {"tp_id": "TP002", "blame": 0.5},
        ],
        misconceptions=[
            {"bug_id": "B001", "name": "x", "confidence": 0.8, "tp_ids": ["TP003"]}
        ],
        transfer={},
    )

    new_gd = CognitiveGoalSelector().select(state, kg)
    ref_gd = reference_select(state, kg)

    assert new_gd is not None and ref_gd is not None
    assert new_gd.target_skill == ref_gd.target_skill


# ---------------------------------------------------------------------------
# E) KGReadable 边界：flag ON 不抛异常，有决策则含 target_skill
# ---------------------------------------------------------------------------
def test_e_kgreadable_boundary_no_exception(monkeypatch):
    """flag ON 下调用 select_goal_for 不应抛异常；若存在 goal_decision
    则必须包含 target_skill（selector 只消费 TP 级 KG 面）。"""
    monkeypatch.setenv("BESTBAY_GOAL_SELECTOR", "on")

    model = StudentModel(user_id="uE")
    model.knowledge_state["TP002"] = KnowledgeState(mastery=0.45)
    model.learning_memory.append_event(
        {
            "tp_id": "TP002",
            "correct": False,
            "response_time_ms": 2500,
            "bug_id": "B002",
            "timestamp": "2026-08-11T01:00:00",
            "root_cause_tp": None,
        }
    )

    kg = KnowledgeGraph()
    # 必须不抛异常（即使 KG 边界只读 TP 级面）
    decision = select_goal_for(model, kg)
    if decision is not None:
        assert hasattr(decision, "target_skill")
        assert isinstance(decision.target_skill, str)
