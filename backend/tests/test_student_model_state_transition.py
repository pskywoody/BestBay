"""test_student_model_state_transition.py — W6-SM2 验收：五态迁移可解释（V7.1 §5）。

覆盖：
  * 掌握度跨越阈值时记录迁移 + 可读原因（learning→mastered）
  * 记忆维度（at-risk）触发迁移 + 原因标注「易遗忘阈值」
  * 状态未变时不产生多余迁移记录（无噪声）
  * state_transition_explanations 形状 / 持久化往返保留迁移日志
  * 反馈链路 LearningStepResult.state_changes 透出本次 step 触发的迁移
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 与 W6-POL1 / W6-SM1 测试一致：backend/src 与 backend 置于 sys.path。
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from student_model.models import StudentModel, StudentState5, _explain_state_transition
from student_model.profile import MasteryPoint
from feedback_loop.learning_loop import LearningLoop
from feedback_loop.attempt import Attempt


# ---------------------------------------------------------------------------
# 掌握度跨阈值 → 迁移记录 + 原因
# ---------------------------------------------------------------------------
def test_state_transition_recorded_on_threshold_cross():
    m = StudentModel(user_id="sm_t1")
    # 精确置初始掌握度到 LEARNING 区间（0.50），避免依赖冷启动种子值
    m.knowledge_mastery["tense"] = MasteryPoint(
        mastery=0.50, first_seen="2026-01-01", last_practiced="2026-01-01"
    )
    before_state = m.state_of("tense", today="2026-08-14")
    m.update("tense", "correct", today="2026-08-14")
    after_state = m.state_of("tense", today="2026-08-14")
    assert before_state != after_state

    trans = m.recent_state_transitions()
    assert trans, "应记录至少一条五态迁移"
    t = trans[-1]
    assert t.topic == "tense"
    assert t.from_state == before_state.value
    assert t.to_state == after_state.value
    # 原因解释「为什么」：引用掌握度方向 + 状态迁移
    assert "掌握度" in t.reason
    assert "状态" in t.reason and "→" in t.reason


# ---------------------------------------------------------------------------
# 记忆维度 at-risk 触发迁移 → 原因标注易遗忘阈值
# ---------------------------------------------------------------------------
def test_state_transition_at_risk_branch_reason():
    m = StudentModel(user_id="sm_t2")
    # 先练到 mastered（同时建立遗忘 strength）
    for _ in range(12):
        m.update("tense", "correct", today="2026-08-14")
    assert m.state_of("tense", today="2026-08-14") in (
        StudentState5.MASTERED, StudentState5.FLUENT
    )
    # 很久没练 → 留存率跌破阈值 → at-risk（记忆维度，与 knowledge 正交）
    m.forgetting_curve["tense"].last_practiced = "2026-01-01"
    assert m.state_of("tense", today="2026-08-14") == StudentState5.AT_RISK
    # 再练一次 → 解除 at-risk
    m.update("tense", "correct", today="2026-08-14")

    trans = m.recent_state_transitions()
    assert trans and trans[-1].from_state == StudentState5.AT_RISK.value
    r = trans[-1].reason
    # 恢复方向：由 at-risk 恢复（留存率回升），原因引用记忆维度
    assert "at_risk" in r
    assert "留存率" in r and "回升" in r


# ---------------------------------------------------------------------------
# 进入 at-risk 的原因显式标注易遗忘阈值（直接单测解释器）
# ---------------------------------------------------------------------------
def test_explain_transition_enters_at_risk_mentions_threshold():
    r = _explain_state_transition(
        "tense", "mastered", StudentState5.AT_RISK.value,
        is_correct=False, mastery_before=0.90, mastery_after=0.85,
        retr_before=0.55, retr_after=0.30,
    )
    assert "at-risk" in r
    assert "易遗忘阈值" in r
    assert "状态 mastered→at_risk" in r


# ---------------------------------------------------------------------------
# 状态未变 → 不产生迁移噪声
# ---------------------------------------------------------------------------
def test_no_transition_when_state_unchanged():
    m = StudentModel(user_id="sm_t3")
    # 已 fluent 且高留存
    m.knowledge_mastery["tense"] = MasteryPoint(
        mastery=0.99, first_seen="2026-08-10", last_practiced="2026-08-10"
    )
    assert m.state_of("tense", today="2026-08-14") == StudentState5.FLUENT
    before = m.recent_state_transitions()
    m.update("tense", "correct", today="2026-08-14")  # fluent→fluent
    after = m.recent_state_transitions()
    assert m.state_of("tense", today="2026-08-14") == StudentState5.FLUENT
    assert len(after) == len(before), "状态未变不应新增迁移记录"


# ---------------------------------------------------------------------------
# state_transition_explanations 形状
# ---------------------------------------------------------------------------
def test_state_transition_explanations_shape():
    m = StudentModel(user_id="sm_t4")
    m.knowledge_mastery["tense"] = MasteryPoint(
        mastery=0.50, first_seen="2026-01-01", last_practiced="2026-01-01"
    )
    m.update("tense", "correct", today="2026-08-14")
    expl = m.state_transition_explanations()
    assert expl and isinstance(expl[0], dict)
    assert {"topic", "from_state", "to_state", "reason", "at"}.issubset(expl[0].keys())


# ---------------------------------------------------------------------------
# 持久化往返保留迁移日志（不丢字段）
# ---------------------------------------------------------------------------
def test_state_transition_log_persists(tmp_path: Path):
    m = StudentModel(user_id="sm_t5")
    m.update("tense", "correct", today="2026-08-14")
    assert m.recent_state_transitions()
    p = tmp_path / "m.json"
    m.save(str(p))
    loaded = StudentModel.load(str(p))
    assert len(loaded.recent_state_transitions()) == len(m.recent_state_transitions())
    assert loaded.recent_state_transitions()[-1].to_dict() == m.recent_state_transitions()[-1].to_dict()


# ---------------------------------------------------------------------------
# 反馈链路透出本次 step 触发的迁移（供 PO/反馈解释「为什么认为学生会/不会」）
# ---------------------------------------------------------------------------
def test_learning_loop_surfaces_state_changes():
    m = StudentModel(user_id="sm_t6")
    m.knowledge_mastery["tense"] = MasteryPoint(
        mastery=0.50, first_seen="2026-01-01", last_practiced="2026-01-01"
    )
    attempts = [
        Attempt(
            student_id="sm_t6", lesson_id="L1", question="q", answer="a",
            correct=True, error=None, timestamp="2026-08-14",
        )
    ]
    res = LearningLoop(today="2026-08-14").step(m, "tense", attempts)
    assert res.state_changes, "step 应透出本次触发的五态迁移"
    assert res.state_changes[-1]["topic"] == "tense"
    assert "状态" in res.state_changes[-1]["reason"]
    # to_dict 也包含
    d = res.to_dict()
    assert d.get("state_changes") == res.state_changes
