"""test_vocab_mvp_wave2.py — Wave 2 Vocab MVP 验收（M6 起逐 M 扩展）。

本文件首段覆盖 M6 weak_signal_trigger：
  * 冷模型（无任何 vocab 状态）弱信号集为空。
  * 能检出 weak / due 弱信号词（确定性、按 index 词序）。
  * 只读：不写模型、不新增任何状态字段（无第二套 Student Model / 无新 mastery 字段）。
  * 排除 known / new 词。

运行：backend/src 与 backend 已在 sys.path，src 世界模块可直接导入。
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from student_model.models import StudentModel  # noqa: E402
from student_model.repository import StudentRepository  # noqa: E402
from vocabulary_mvp.content_index import load_highvalue  # noqa: E402
from vocabulary_mvp.fast_pass import topic_for  # noqa: E402
from vocabulary_mvp.candidate_selection_adapter import word_status  # noqa: E402
from vocabulary_mvp.weak_signal import weak_signal_trigger  # noqa: E402


TODAY = "2026-08-14"

# 选用 vocabulary_highvalue.json 中确定存在的易混词对 affect/effect 等做固定靶词
_WEAK_TARGET = "effect"      # 近期错答 -> weak
_DUE_TARGET = "affect"       # 远古错答 -> due（可提取性跌破阈值）
_KNOWN_TARGET = "principle"  # 近期对答 -> known（应被排除）


def _fresh_model(users_dir):
    repo = StudentRepository(users_dir=users_dir)
    model = StudentModel(user_id="m6_test")
    repo.save(model)
    return repo, model


def _practice(model, word, result, today):
    model.update(error_id=topic_for(word), result=result, today=today)


# ---------------------------------------------------------------------------
# M6 — weak_signal_trigger
# ---------------------------------------------------------------------------
def test_weak_signal_trigger_cold_model_empty():
    with tempfile.TemporaryDirectory() as d:
        _, model = _fresh_model(d)
        idx = load_highvalue()
        assert weak_signal_trigger(model, idx, TODAY) == []


def test_weak_signal_trigger_detects_weak_and_due():
    with tempfile.TemporaryDirectory() as d:
        _, model = _fresh_model(d)
        _practice(model, _WEAK_TARGET, "wrong", TODAY)        # 近期错答 -> weak
        _practice(model, _DUE_TARGET, "wrong", "2020-01-01")  # 远古错答 -> due

        idx = load_highvalue()
        sig = weak_signal_trigger(model, idx, TODAY)

        assert _WEAK_TARGET in sig
        assert _DUE_TARGET in sig
        # 二者状态确实为 weak / due（核对口径一致）
        assert word_status(model, _WEAK_TARGET, TODAY) == "weak"
        assert word_status(model, _DUE_TARGET, TODAY) == "due"


def test_weak_signal_trigger_excludes_known_and_new():
    with tempfile.TemporaryDirectory() as d:
        _, model = _fresh_model(d)
        _practice(model, _KNOWN_TARGET, "correct", TODAY)  # 近期对答 -> known

        idx = load_highvalue()
        sig = weak_signal_trigger(model, idx, TODAY)

        assert _KNOWN_TARGET not in sig          # known 排除
        assert _WEAK_TARGET not in sig           # 从未练过的 new 排除
        assert word_status(model, _KNOWN_TARGET, TODAY) == "known"
        assert word_status(model, _WEAK_TARGET, TODAY) == "new"


def test_weak_signal_trigger_deterministic():
    with tempfile.TemporaryDirectory() as d:
        _, model = _fresh_model(d)
        _practice(model, _WEAK_TARGET, "wrong", TODAY)
        _practice(model, _DUE_TARGET, "wrong", "2020-01-01")
        idx = load_highvalue()
        assert weak_signal_trigger(model, idx, TODAY) == weak_signal_trigger(model, idx, TODAY)


def test_weak_signal_trigger_readonly_no_new_fields():
    with tempfile.TemporaryDirectory() as d:
        _, model = _fresh_model(d)
        _practice(model, _WEAK_TARGET, "wrong", TODAY)
        _practice(model, _DUE_TARGET, "wrong", "2020-01-01")
        idx = load_highvalue()

        before_km = dict(model.knowledge_mastery)
        before_fc = dict(model.forgetting_curve)
        vocab_topics_before = {
            t for t in list(before_km) + list(before_fc) if t.startswith("vocab::")
        }

        _ = weak_signal_trigger(model, idx, TODAY)  # 只读调用

        # 调用前后既有状态完全一致（未写模型）
        assert dict(model.knowledge_mastery) == before_km
        assert dict(model.forgetting_curve) == before_fc
        vocab_topics_after = {
            t for t in list(model.knowledge_mastery) + list(model.forgetting_curve)
            if t.startswith("vocab::")
        }
        assert vocab_topics_after == vocab_topics_before
