"""test_vocab_mvp_m7.py — Wave 2 M7 Targeted Drill 验收。

覆盖：
  * Stream B ask(item) -> user_answer（可注入 input_fn）。
  * question_validator.validate_vocab_question 自洽校验（OK / correct 不在 options）。
  * question_validator.classify_bank 区分 REAL 题库与破损 FIXTURE（exam_like/*.json）。
  * load_drill_questions 排除 FIXTURE、仅留 REAL 校验通过题目。
  * questions_for_words 按靶词（confusion_pair/answer 命中）筛选。
  * run_drill 端到端：复用既有 ProductLoop.run_step，正确/错答归因符合预期；
    不创建第二套 StudentModel、不新增状态字段。
  * 红线审计：M7 三个模块未提前接 ERR_VOCAB_* diagnosis（无 extract_evidence/vocab_expert/MisconceptionMemory）。
  * Fast Pass LOCKED 审计：study/demo/fast_pass.py/vocabulary_session.py 无真实 ask/user_answer/diagnosis/evidence。

运行：backend/src 与 backend 已在 sys.path，src 世界模块可直接导入。
"""
import inspect
import io
import os
import sys
import tempfile
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
REPO = os.path.dirname(BACKEND)  # D:\bestbay（真实 data/ 在仓库根）
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from student_model.repository import StudentRepository  # noqa: E402
from core.session import Session  # noqa: E402
from product_loop.product_loop import ProductLoop  # noqa: E402
from vocabulary_mvp.session_io import ask  # noqa: E402
from vocabulary_mvp.question_validator import (  # noqa: E402
    validate_vocab_question,
    classify_bank,
)
from vocabulary_mvp.targeted_drill import (  # noqa: E402
    load_drill_questions,
    questions_for_words,
    run_drill,
)
from vocabulary_mvp.cli import cmd_study, cmd_demo  # noqa: E402

from vocabulary_mvp import session_io, question_validator, targeted_drill  # noqa: E402

TODAY = "2026-08-14"
BANK_REAL = os.path.join(REPO, "data", "questions", "vocab_bank.json")
FIXTURE_DIR = os.path.join(REPO, "data", "questions", "exam_like")
FIXTURE_SAMPLE = os.path.join(FIXTURE_DIR, "vocab_ERR_VOCAB_ADAPT_ADOPT.json")


# ---------------------------------------------------------------------------
# session_io Stream B
# ---------------------------------------------------------------------------
def test_ask_returns_user_answer():
    item = {"stem": "The new policy will have a positive ___ on employment.",
            "options": ["affect", "effect"]}
    assert ask(item, input_fn=lambda *a, **k: "effect") == "effect"
    assert ask(item, input_fn=lambda *a, **k: "  Affect  ") == "Affect"  # 去空白


# ---------------------------------------------------------------------------
# question_validator
# ---------------------------------------------------------------------------
def test_validate_vocab_question_real_item_ok():
    import json
    bank = json.load(open(BANK_REAL, encoding="utf-8"))
    item = bank["vq_affect_effect_01"]
    ok, errors = validate_vocab_question(item)
    assert ok is True, errors
    assert errors == []


def test_validate_vocab_question_correct_not_in_options():
    bad = {
        "question_id": "q_bad",
        "question_type": "vocab_confusion",
        "stem": "Pick the right word.",
        "options": ["affect", "effect"],
        "correct_answer": "zzz",  # 不在 options 内
    }
    ok, errors = validate_vocab_question(bad)
    assert ok is False
    assert any("correct_answer" in e for e in errors)


def test_classify_bank_real():
    assert classify_bank(BANK_REAL) == "REAL"


def test_classify_bank_fixture():
    assert classify_bank(FIXTURE_SAMPLE) == "FIXTURE"


# ---------------------------------------------------------------------------
# targeted_drill 加载 / 筛选
# ---------------------------------------------------------------------------
def test_load_drill_questions_excludes_fixture():
    # 破损 FIXTURE 整体排除
    items, skipped = load_drill_questions(FIXTURE_SAMPLE)
    assert items == []
    assert any("FIXTURE" in s for s in skipped)
    # REAL 题库返回 >0 校验通过题目
    real_items, real_skipped = load_drill_questions(BANK_REAL)
    assert len(real_items) > 0
    # REAL 题库里的题目应全部通过校验
    assert all(validate_vocab_question(it)[0] for it in real_items)


def test_questions_for_words_filters():
    items, _ = load_drill_questions(BANK_REAL)
    eff = questions_for_words(["effect"], items)
    assert len(eff) > 0
    assert all("effect" in (it.get("confusion_pair", "").lower()
                            or (it.get("correct_answer") or "").lower()
                            or " ".join(map(str, it.get("options", []))).lower())
              for it in eff)
    # 不相关靶词无匹配
    assert questions_for_words(["zzznonexistent"], items) == []


# ---------------------------------------------------------------------------
# run_drill 端到端（复用 run_step）
# ---------------------------------------------------------------------------
def test_run_drill_end_to_end_correct_and_wrong():
    import json
    with tempfile.TemporaryDirectory() as d:
        repo = StudentRepository(users_dir=d)
        sess = Session("m7_e2e", repo)
        loop = ProductLoop(today=TODAY)

        bank = json.load(open(BANK_REAL, encoding="utf-8"))
        items, _ = load_drill_questions(BANK_REAL)
        drill_items = questions_for_words(["effect"], items)[:2]
        assert len(drill_items) >= 1

        # 全部答对
        recs_ok = run_drill(
            sess, loop, drill_items,
            ask_fn=lambda it: it.get("correct_answer") or it.get("answer"),
        )
        assert all(r.get("domain") == "vocab" for r in recs_ok)
        assert all(r.get("is_correct") is True for r in recs_ok)

        # 全部答错（选第一个非 correct 的 option）
        def _wrong(it):
            opts = it.get("options") or []
            ca = it.get("correct_answer") or it.get("answer")
            return next((o for o in opts if o != ca), opts[0])

        recs_bad = run_drill(sess, loop, drill_items, ask_fn=_wrong)
        assert all(r.get("is_correct") is False for r in recs_bad)
        # 错答归因到 ERR_VOCAB_*（run_step 内部既有诊断链，非 M7 新增）
        assert all(str(r.get("error_id", "")).startswith("ERR_VOCAB") for r in recs_bad)


def test_run_drill_no_second_student_model():
    import json
    with tempfile.TemporaryDirectory() as d:
        repo = StudentRepository(users_dir=d)
        sess = Session("m7_nomodel", repo)
        loop = ProductLoop(today=TODAY)

        items, _ = load_drill_questions(BANK_REAL)
        drill_items = questions_for_words(["effect"], items)[:1]

        before_km_count = len(sess.model.knowledge_mastery)
        run_drill(sess, loop, drill_items,
                  ask_fn=lambda it: it.get("correct_answer") or it.get("answer"))

        # 单 StudentModel：仅经 canonical update 落库，无第二套状态 / 无新增字段
        assert not hasattr(sess.model, "vocab_mastery")
        assert not hasattr(sess.model, "word_state")
        assert not hasattr(sess.model, "priority")
        # canonical 模型确实被更新（单一 sink 生效）
        assert len(sess.model.knowledge_mastery) > before_km_count


# ---------------------------------------------------------------------------
# 红线审计：M7 不得提前接 ERR_VOCAB_* diagnosis（M8 才接线）
# ---------------------------------------------------------------------------
def _code_names(src: str):
    """仅抽取代码中的 NAME 标识符（忽略字符串 / 注释 / docstring）。"""
    names = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.NAME:
                names.append(tok.string)
    except Exception:
        return []
    return names


def _locked_hits(src: str, exact, substring):
    """返回代码中命中的禁用标识符。exact=精确匹配；substring=子串匹配。"""
    names = _code_names(src)
    hits = []
    for n in names:
        if n in exact or any(s in n for s in substring):
            hits.append(n)
    return hits


def test_m7_modules_do_not_prewire_err_vocab_diagnosis():
    exact = {"extract_evidence", "vocab_expert", "MisconceptionMemory"}
    for mod in (session_io, question_validator, targeted_drill):
        hits = _locked_hits(inspect.getsource(mod), exact, ())
        assert hits == [], f"{mod.__name__} 含 M8 前置标识符: {hits}"


# ---------------------------------------------------------------------------
# Fast Pass LOCKED 审计：study/demo 路径不得出现 ask/user_answer/diagnosis/evidence
# ---------------------------------------------------------------------------
def test_fast_pass_locked_not_polluted_by_m7():
    exact = {"ask", "user_answer", "extract_evidence", "diagnose"}
    substring = ("ERR_VOCAB",)
    fp_src = open(os.path.join(BACKEND, "src", "vocabulary_mvp", "fast_pass.py"),
                  encoding="utf-8").read()
    vs_src = open(os.path.join(BACKEND, "src", "vocabulary_mvp", "vocabulary_session.py"),
                  encoding="utf-8").read()
    assert _locked_hits(fp_src, exact, substring) == [], _locked_hits(fp_src, exact, substring)
    assert _locked_hits(vs_src, exact, substring) == [], _locked_hits(vs_src, exact, substring)
    # study / demo 函数体不得含上述标识符（drill 命令允许 ask）
    assert _locked_hits(inspect.getsource(cmd_study), exact, substring) == []
    assert _locked_hits(inspect.getsource(cmd_demo), exact, substring) == []
