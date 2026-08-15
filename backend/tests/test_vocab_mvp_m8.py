# -*- coding: utf-8 -*-
"""test_vocab_mvp_m8.py — Wave 2 M8 Diagnosis 桥 验收。

覆盖：
  * diagnose_vocab：wrong -> 实例级 ERR_VOCAB_* -> canonical（id_resolver）-> 写 MisconceptionMemory；
    correct -> ERR_VOCAB_NONE，不写 MisconceptionMemory。
  * diagnose_vocab：canonical Evidence 富化（normalize_evidence + vocab_expert.extract_evidence）。
  * diagnose_vocab：不创建第二套 StudentModel；不调 model.update（避免双写 BKT）。
  * run_drill 端到端：M8 诊断桥接到 rec（m8_diagnosis / canonical_error_id /
    misconception_recorded）；run_step 既有字段不被覆盖。
  * 红线审计：diagnosis_bridge 只读消费 vocab_expert / id_resolver / evidence.normalize_evidence，
    不调用 model.update；Fast Pass（study/demo/fast_pass.py/vocabulary_session.py）保持 LOCKED。

运行：backend/src、backend 与仓库根均需在 sys.path（vocab_expert / product_loop 为 backend 世界）。
"""
import inspect
import io
import json
import os
import sys
import tempfile
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
REPO = os.path.dirname(BACKEND)  # D:\bestbay（真实 data/ 在仓库根）
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)
sys.path.insert(0, REPO)

from student_model.repository import StudentRepository  # noqa: E402
from student_model.models import StudentModel  # noqa: E402
from core.session import Session  # noqa: E402
from product_loop.product_loop import ProductLoop  # noqa: E402
from vocabulary_mvp.diagnosis_bridge import diagnose_vocab  # noqa: E402
from vocabulary_mvp.targeted_drill import (  # noqa: E402
    load_drill_questions,
    questions_for_words,
    run_drill,
)
from vocabulary_mvp import (  # noqa: E402
    diagnosis_bridge,
    targeted_drill,
    session_io,
    question_validator,
    cli,
)
from vocabulary_mvp.cli import cmd_study, cmd_demo  # noqa: E402

TODAY = "2026-08-14"
BANK_REAL = os.path.join(REPO, "data", "questions", "vocab_bank.json")


# ---------------------------------------------------------------------------
# diagnose_vocab 基础行为
# ---------------------------------------------------------------------------
def _affect_item():
    bank = json.load(open(BANK_REAL, encoding="utf-8"))
    return bank["vq_affect_effect_01"]  # confusion_pair=affect/effect, correct=effect


def test_diagnose_vocab_wrong_records_misconception():
    item = _affect_item()
    model = StudentModel(user_id="m8_wrong")
    m8 = diagnose_vocab(item, "affect", model, today=TODAY)

    assert m8["is_correct"] is False
    assert m8["error_id"] == "ERR_VOCAB_AFFECT_EFFECT"
    assert m8["canonical_error_id"] == "ERR_VOCAB_CONFUSION_PAIR"
    assert m8["misconception_recorded"] is True
    # 单一 MisconceptionMemory sink 命中 canonical 机制
    assert "ERR_VOCAB_CONFUSION_PAIR" in model.misconception_memory.by_bug
    bug = model.misconception_memory.by_bug["ERR_VOCAB_CONFUSION_PAIR"]
    assert bug.frequency == 1
    assert bug.tp_ids == [item.get("misconception_target")]


def test_diagnose_vocab_correct_no_misconception():
    item = _affect_item()
    model = StudentModel(user_id="m8_ok")
    m8 = diagnose_vocab(item, "effect", model, today=TODAY)

    assert m8["is_correct"] is True
    assert m8["error_id"] == "ERR_VOCAB_NONE"
    assert m8["misconception_recorded"] is False
    assert model.misconception_memory.by_bug == {}


def test_diagnose_vocab_repeat_wrong_increments_frequency():
    item = _affect_item()
    model = StudentModel(user_id="m8_repeat")
    diagnose_vocab(item, "affect", model, today=TODAY)
    diagnose_vocab(item, "affect", model, today=TODAY)
    bug = model.misconception_memory.by_bug["ERR_VOCAB_CONFUSION_PAIR"]
    assert bug.frequency == 2
    assert bug.confidence == 1.0 - 0.5 ** 2  # 0.75


def test_diagnose_vocab_evidence_enriched():
    item = _affect_item()
    model = StudentModel(user_id="m8_ev")
    m8 = diagnose_vocab(item, "affect", model, today=TODAY)

    ev = m8["evidence"]
    types = {e.get("type") for e in ev}
    # normalize_evidence + vocab_expert.extract_evidence 富化出 canonical 字段
    assert "confusion_pair" in types          # 来自 vocab_expert.extract_evidence
    assert "error_description" in types       # 来自 ERROR_LIBRARY
    assert "remediation" in types             # 来自 ERROR_LIBRARY
    # confusion_pair 取值应含易混词对
    cp = [e for e in ev if e.get("type") == "confusion_pair"]
    assert any("affect/effect" in (e.get("value") or "") for e in cp)


# ---------------------------------------------------------------------------
# 单 StudentModel 约束
# ---------------------------------------------------------------------------
def test_diagnose_vocab_no_second_student_model_and_no_double_write():
    item = _affect_item()
    model = StudentModel(user_id="m8_nomodel")
    km_before = len(model.knowledge_mastery)

    # 不创建第二套状态字段
    assert not hasattr(model, "vocab_mastery")
    assert not hasattr(model, "word_state")
    assert not hasattr(model, "priority")
    assert not hasattr(model, "ema")

    m8 = diagnose_vocab(item, "affect", model, today=TODAY)
    # M8 只写 misconception_memory，不调 model.update -> 掌握度 sink 不被双写
    assert len(model.knowledge_mastery) == km_before
    assert m8["misconception_recorded"] is True


# ---------------------------------------------------------------------------
# run_drill 端到端接线
# ---------------------------------------------------------------------------
def test_run_drill_wires_m8_diagnosis():
    with tempfile.TemporaryDirectory() as d:
        repo = StudentRepository(users_dir=d)
        sess = Session("m8_e2e", repo)
        loop = ProductLoop(today=TODAY)

        items, _ = load_drill_questions(BANK_REAL)
        drill_items = questions_for_words(["effect"], items)[:1]
        assert len(drill_items) >= 1

        def _wrong(it):
            opts = it.get("options") or []
            ca = it.get("correct_answer") or it.get("answer")
            return next((o for o in opts if o != ca), opts[0])

        recs = run_drill(sess, loop, drill_items, ask_fn=_wrong)
        rec = recs[0]

        # run_step 既有字段不被覆盖（M7 契约保持）
        assert rec.get("domain") == "vocab"
        assert rec.get("is_correct") is False
        assert "error_id" in rec and "diagnosis" in rec and "evidence" in rec

        # M8 附加键已接线
        assert rec.get("m8_diagnosis") is not None
        assert rec.get("canonical_error_id") == "ERR_VOCAB_CONFUSION_PAIR"
        assert rec.get("misconception_recorded") is True
        # 单一 MisconceptionMemory 确实被写入（canonical 机制）
        assert "ERR_VOCAB_CONFUSION_PAIR" in sess.model.misconception_memory.by_bug


# ---------------------------------------------------------------------------
# 红线审计
# ---------------------------------------------------------------------------
def _code_names(src: str):
    names = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.NAME:
                names.append(tok.string)
    except Exception:
        return []
    return names


def _locked_hits(src: str, exact, substring):
    names = _code_names(src)
    hits = []
    for n in names:
        if n in exact or any(s in n for s in substring):
            hits.append(n)
    return hits


def test_m8_diagnosis_bridge_does_not_call_model_update():
    """M8 只读消费 vocab_expert / id_resolver / normalize_evidence；不双写 BKT。"""
    src = inspect.getsource(diagnosis_bridge)
    # 必须写 misconception_memory（单一记忆层 sink）
    assert "misconception_memory.record" in src
    # 禁止直接调 model.update（避免与 run_step 既有的 canonical update 双写）；
    # 用带括号的调用形态，避免命中 docstring 中的 ``model.update`` 说明文字。
    assert "model.update(" not in src
    # 禁止注入/修改 evidence.py 函数体（只读消费 normalize_evidence）
    assert "normalize_evidence" in src


def test_fast_pass_locked_not_polluted_by_m8():
    """M8 诊断仅在 drill 路径接线；Fast Pass（study/demo）保持 LOCKED。"""
    exact = {"diagnose_vocab", "extract_evidence", "MisconceptionMemory"}
    substring = ("ERR_VOCAB",)
    fp_src = open(os.path.join(BACKEND, "src", "vocabulary_mvp", "fast_pass.py"),
                  encoding="utf-8").read()
    vs_src = open(os.path.join(BACKEND, "src", "vocabulary_mvp", "vocabulary_session.py"),
                  encoding="utf-8").read()
    assert _locked_hits(fp_src, exact, substring) == [], _locked_hits(fp_src, exact, substring)
    assert _locked_hits(vs_src, exact, substring) == [], _locked_hits(vs_src, exact, substring)
    # study / demo 函数体不得含 diagnose_vocab / ERR_VOCAB（drill 命令允许）
    assert _locked_hits(inspect.getsource(cmd_study), exact, substring) == []
    assert _locked_hits(inspect.getsource(cmd_demo), exact, substring) == []
