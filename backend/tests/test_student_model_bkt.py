"""test_student_model_bkt.py — W6-SM1 验收：真 BKT/PFA + 五态（V7.1 §5）。

覆盖：
  * 真 BKT 数学（方向 / 收敛 / 与旧 EMA±gain-decay 可量化差距）
  * 五态枚举阈值 + AT_RISK 由记忆维度独立触发（Error ≠ Mastery Gap）
  * 真 PFA（成功↑预测 / 失败↓预测）
  * StudentModel 集成：apply_diagnosis 走 BKT、state_of / five_states、domain_mastery、
    model.update 单 sink、持久化往返零破坏。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 与 W6-POL1 测试一致：backend/src 与 backend 置于 sys.path，使 src 世界模块可解析。
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from student_model.models import StudentModel
from student_model.bkt import (
    bkt_update,
    legacy_ema_update,
    pfa_predict,
    PFAFactors,
    state_of,
    StudentState5,
    MASTERY_GAIN as _PROFILE_GAIN,
)


# ---------------------------------------------------------------------------
# 真 BKT 数学
# ---------------------------------------------------------------------------
def test_bkt_direction_correct_raises_wrong_lowers():
    p_c = bkt_update(0.5, True)
    p_w = bkt_update(0.5, False)
    assert p_c > 0.5 > p_w


def test_bkt_repeated_correct_converges_high():
    p = 0.5
    for _ in range(15):
        p = bkt_update(p, True)
    assert p > 0.9


def test_bkt_repeated_wrong_converges_low():
    p = 0.9
    for _ in range(20):
        p = bkt_update(p, False)
    assert p < 0.3


def test_bkt_monotone_in_prior():
    lo = bkt_update(0.2, True)
    hi = bkt_update(0.8, True)
    assert lo < hi


# ---------------------------------------------------------------------------
# 五态阈值 + 记忆维度独立（Error ≠ Mastery Gap）
# ---------------------------------------------------------------------------
def test_state_of_thresholds():
    assert state_of(0.10, 1.0) == StudentState5.NOVICE
    assert state_of(0.40, 1.0) == StudentState5.LEARNING
    assert state_of(0.70, 1.0) == StudentState5.MASTERED
    assert state_of(0.95, 1.0) == StudentState5.FLUENT


def test_state_at_risk_from_memory_independent_of_knowledge():
    assert state_of(0.95, 0.20) == StudentState5.AT_RISK
    assert state_of(0.10, 0.20) == StudentState5.AT_RISK
    assert state_of(0.95, 0.90) == StudentState5.FLUENT


# ---------------------------------------------------------------------------
# 真 PFA
# ---------------------------------------------------------------------------
def test_pfa_successes_increase_prediction():
    p0 = pfa_predict(PFAFactors())
    f = PFAFactors()
    f.record(True)
    f.record(True)
    assert pfa_predict(f) > p0


def test_pfa_failures_decrease_prediction():
    ok = PFAFactors()
    ok.record(True)
    ok.record(True)
    bad = PFAFactors()
    bad.record(True)
    bad.record(True)
    bad.record(False)
    bad.record(False)
    assert pfa_predict(bad) < pfa_predict(ok)


# ---------------------------------------------------------------------------
# Gate②：BKT 与旧自创 EMA±gain-decay 可量化差距
# ---------------------------------------------------------------------------
def test_bkt_vs_legacy_ema_diverges():
    seq = [True, False, True, True, False, True, False, False, True, True]
    bkt = 0.5
    ema = 0.5
    max_gap = 0.0
    for c in seq:
        bkt = bkt_update(bkt, c)
        ema = legacy_ema_update(ema, c)
        max_gap = max(max_gap, abs(bkt - ema))
    assert max_gap > 0.05
    assert (bkt_update(0.5, True) - 0.5) > _PROFILE_GAIN


# ---------------------------------------------------------------------------
# StudentModel 集成（复用 model.update 单 sink + apply_diagnosis）
# ---------------------------------------------------------------------------
def test_apply_diagnosis_correct_raises_mastery():
    m = StudentModel(user_id="sm_c1")  # 冷启动：所有 topic 0.5 先验
    before = m.mastery_of("tense")
    m.update("tense", "correct", today="2026-08-14")
    assert m.mastery_of("tense") > before


def test_apply_diagnosis_wrong_lowers_mastery():
    m = StudentModel(user_id="sm_c2")
    before = m.mastery_of("tense")
    m.update("tense", "wrong", today="2026-08-14")
    after = m.mastery_of("tense")
    assert after < before


def test_model_state_of_reflects_bkt_and_memory():
    m = StudentModel(user_id="sm_c3")
    assert m.state_of("tense") == StudentState5.LEARNING
    for _ in range(12):
        m.update("tense", "correct", today="2026-08-14")
    assert m.state_of("tense") in (StudentState5.MASTERED, StudentState5.FLUENT)
    m.forgetting_curve["tense"].last_practiced = "2026-06-01"
    assert m.state_of("tense", today="2026-08-14") == StudentState5.AT_RISK


def test_model_five_states_snapshot():
    m = StudentModel(user_id="sm_c4")
    m.update("tense", "correct", today="2026-08-14")
    m.update("vocabulary", "wrong", today="2026-08-14")
    snap = m.five_states(today="2026-08-14")
    # 一次正确 BKT 更新：0.5 先验 → ~0.84（MASTERED 区间 0.6≤m<0.85）
    assert snap["tense"] == StudentState5.MASTERED.value
    assert isinstance(snap["vocabulary"], str)


def test_domain_mastery_bkt_update():
    from diagnosis_engine.models import DiagnosisResult

    m = StudentModel(user_id="sm_c5")
    d = DiagnosisResult(
        error_id="ERR_VOCAB_A",
        confidence=0.8,
        evidence=[],
        is_correct=True,
        domain="vocabulary",
        target="vocab_x",
    )
    m.apply_diagnosis(d, today="2026-08-14")
    assert "vocabulary" in m.domain_mastery
    assert m.domain_mastery["vocabulary"].mastery > 0.5


def test_persistence_roundtrip_bkt(tmp_path: Path):
    m = StudentModel(user_id="sm_c6")
    for _ in range(5):
        m.update("tense", "correct", today="2026-08-14")
    p = tmp_path / "m.json"
    m.save(str(p))
    loaded = StudentModel.load(str(p))
    # MasteryPoint.to_dict 按 4 位小数序列化（既有契约），故以 4 位精度比对往返一致
    assert round(loaded.knowledge_mastery["tense"].mastery, 4) == round(
        m.knowledge_mastery["tense"].mastery, 4
    )
    # mastery_of 返回原始 MasteryPoint.mastery；序列化契约为 4 位小数，故以 4 位精度比对
    assert round(loaded.mastery_of("tense"), 4) == round(m.mastery_of("tense"), 4)
    assert loaded.state_of("tense") == m.state_of("tense")
