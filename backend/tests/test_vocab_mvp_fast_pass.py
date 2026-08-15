"""test_vocab_mvp_fast_pass.py — Wave 1 Vocab MVP 验收 + 单测。

覆盖：
  * M1 content_index / M2 vocabulary_session / M3 fast_pass / M4 event+persistence /
    M5 candidate_selection_adapter 单测。
  * PO 指定【20 词 Fast Pass Product Test】：无键盘输入、无 ask、无诊断、无 evidence、
    无 ERR_VOCAB_*，20 词全部产生合法 LEARNING_EVENT（domain=vocab）。
  * 核心约束：Fast Pass 只经既有 StudentModel.update 唯一 sink 落 vocab:: topic，
    不新建第二模型、不新增 mastery/EMA/word_state/priority 平行字段。

运行：backend/src 与 backend 已在 sys.path，src 世界模块可直接导入。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from student_model.models import StudentModel  # noqa: E402
from vocabulary_mvp.content_index import load_highvalue  # noqa: E402
from vocabulary_mvp.vocabulary_session import VocabularySession  # noqa: E402
from vocabulary_mvp.fast_pass import FastPass, topic_for  # noqa: E402
from vocabulary_mvp.learning_event_emitter import LearningEventEmitter  # noqa: E402
from vocabulary_mvp.candidate_selection_adapter import (  # noqa: E402
    select_today_set,
    status_snapshot,
    word_status,
)


def _assessments(n, pattern=("known", "fuzzy", "unknown")):
    return [pattern[i % len(pattern)] for i in range(n)]


# ---------------------------------------------------------------------------
# M1
# ---------------------------------------------------------------------------
def test_content_index_loads_988_and_confusion():
    idx = load_highvalue()
    assert len(idx.words) >= 900  # PO 确认 988 真实资产
    # 易混对聚合 + partner
    cp = idx.by_confusion_pair("affect/effect")
    assert "affect" in cp and "effect" in cp
    assert idx.partner_of("affect") == "effect"
    assert idx.partner_of("effect") == "affect"


# ---------------------------------------------------------------------------
# M2
# ---------------------------------------------------------------------------
def test_session_state_machine_order():
    s = VocabularySession("u", "s1", ["apple", "banana"])
    assert s.state.value == "SHOW_WORD"
    s.present()
    assert s.state.value == "WAIT_RECALL"
    s.reveal()
    assert s.state.value == "REVEAL"
    rec = s.self_assess("known")
    assert rec.assessment == "known"
    assert s.state.value == "SELF_ASSESS"
    s.next()
    assert s.current_word() == "banana"
    # 顺序违例应报错
    s2 = VocabularySession("u", "s2", ["x"])
    try:
        s2.self_assess("known")
        assert False, "应在 REVEAL 前拒绝 self_assess"
    except RuntimeError:
        pass
    # 非法自评
    s3 = VocabularySession("u", "s3", ["x"])
    s3.present(); s3.reveal()
    try:
        s3.self_assess("maybe")
        assert False, "应拒绝非法自评"
    except ValueError:
        pass


# ---------------------------------------------------------------------------
# M3 + PO 指定 20 词 Fast Pass Product Test
# ---------------------------------------------------------------------------
def test_fast_pass_20_words_product_test(tmp_path):
    """20 词 Fast Pass：无键盘输入、无 ask、无诊断、无 evidence、无 ERR_VOCAB_*，
    20 词全部产合法 LEARNING_EVENT（domain=vocab）。"""
    idx = load_highvalue()
    words = idx.subset(20)
    assert len(words) == 20

    assessments = _assessments(20)
    model = StudentModel(user_id="fp_test")
    emitter = LearningEventEmitter(events_dir=str(tmp_path / "events"))

    fp = FastPass(emitter=emitter)
    out = fp.run(
        model, words, assessments,
        user_id="fp_test",
        session_id="sess_product",
    )

    events = out["events"]
    assert len(events) == 20  # 20 词全产事件
    for ev in events:
        assert ev["event"] == "LEARNING_EVENT"
        assert ev["version"] == "1.0"
        assert ev["domain"] == "vocab"  # 全部 vocab
        assert ev["result"]["outcome"] in ("correct", "hesitated", "wrong")

    # 事件流已 append-only 落盘
    ev_file = tmp_path / "events" / "vocab_fastpass_fp_test.jsonl"
    assert ev_file.exists()
    lines = [json.loads(l) for l in ev_file.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 20

    # Fast Pass 只经既有 StudentModel.update 落 vocab:: topic（不新建第二模型/无新字段）
    vocab_topics = [t for t in model.knowledge_mastery if t.startswith("vocab::")]
    assert len(vocab_topics) == 20
    # 不得出现 ERR_VOCAB_*（Fast Pass 不触发诊断）
    assert not any(k.startswith("ERR_VOCAB") for k in model._error_stats)
    assert not any(
        (e.error_id or "").startswith("ERR_VOCAB") for e in model.error_history
    )


def test_fast_pass_maps_assessment_to_model_sink():
    """known->correct / fuzzy|unknown->wrong，经 model.update 唯一 sink。"""
    model = StudentModel(user_id="map")
    fp = FastPass()
    fp.run(
        model, ["alpha", "beta", "gamma"],
        ["known", "fuzzy", "unknown"],
        user_id="map", session_id="s",
    )
    assert model.knowledge_mastery[topic_for("alpha")].attempts == 1
    assert model.knowledge_mastery[topic_for("beta")].attempts == 1
    assert model.knowledge_mastery[topic_for("gamma")].attempts == 1


# ---------------------------------------------------------------------------
# M4 事件契约
# ---------------------------------------------------------------------------
def test_event_schema_legal_and_vocab_only(tmp_path):
    em = LearningEventEmitter(events_dir=str(tmp_path))
    ev = em.emit(
        user_id="u", session_id="s", domain="vocab",
        tp_id="vocab::effect", outcome="hesitated",
        context={"word": "effect", "assessment": "fuzzy"},
    )
    em.validate(ev)  # 合法
    # 非 vocab 域应被拒绝
    try:
        em.emit(user_id="u", session_id="s", domain="grammar",
                tp_id="x", outcome="correct", context={})
        assert False, "应拒绝非 vocab 事件"
    except ValueError:
        pass


# ---------------------------------------------------------------------------
# M5 候选选择：只读既有模型，before/after 可见变化，确定性
# ---------------------------------------------------------------------------
def test_candidate_before_after_change_and_deterministic():
    idx = load_highvalue()
    # 用一个偏移子集做 Fast Pass，使 candidate 返回集前后明显不同
    words = idx.words[100:120]
    assert len(words) == 20

    model = StudentModel(user_id="cand")
    before = status_snapshot(model, idx)
    before_set = select_today_set(model, idx, 20)

    fp = FastPass()
    fp.run(model, words, _assessments(20), user_id="cand", session_id="s")

    after = status_snapshot(model, idx)
    after_set = select_today_set(model, idx, 20)

    # 状态变化：练过的词由 new -> 已学习（known/fuzzy/unknown 自评后均不再是 new）
    # BKT 单次更新：known->~0.84(known)，fuzzy/unknown->~0.22(weak)
    for w in words:
        assert before[w] == "new"
        assert after[w] != "new"

    weak_practiced = {w for w in words if after[w] in ("weak", "due")}
    known_practiced = {w for w in words if after[w] == "known"}
    # known 自评词掌握度高，被正确排除出下次复习候选（选择器只收 weak/due + 搭档 + new）
    assert weak_practiced  # 确有弱词进入候选
    assert known_practiced  # 确有已知词被跳过
    assert weak_practiced.issubset(set(after_set))  # 弱词进入候选
    # 候选返回集前后改变（之前取索引前部 new，之后收练过的 weak + 新词）
    assert before_set != after_set

    # 确定性：相同输入两次结果一致
    assert after_set == select_today_set(model, idx, 20)


def test_candidate_adapter_no_new_state_fields():
    """候选适配层只读既有模型，不修改模型（无第二套 state）。"""
    idx = load_highvalue()
    model = StudentModel(user_id="ro")
    vocab_topics_before = {t for t in model.knowledge_mastery if t.startswith("vocab::")}
    _ = select_today_set(model, idx, 10)
    vocab_topics_after = {t for t in model.knowledge_mastery if t.startswith("vocab::")}
    assert vocab_topics_before == vocab_topics_after  # 只读，未写入
