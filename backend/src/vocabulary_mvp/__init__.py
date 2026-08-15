"""vocabulary_mvp — Wave 1 + Wave 2 Vocab MVP 薄层包（PO LOCKED，不碰核心模块）。

模块：
  content_index.py               M1 词汇内容索引（只读 vocabulary_highvalue.json）
  vocabulary_session.py         M2 会话状态机（呈现 + 自评采集，无诊断）
  fast_pass.py                  M3 Fast Pass 锁定流（写既有 StudentModel 唯一 sink）
  learning_event_emitter.py     M4 LEARNING_EVENT 发射（domain=vocab，append-only）
  persistence.py                M4 经 StudentRepository 落盘（替换 no-op）
  candidate_selection_adapter.py M5 候选选择（只读既有模型，零新增状态字段）
  weak_signal.py                M6 弱信号触发（只读既有单 StudentModel）
  session_io.py                 M7 Targeted Drill 真实 I/O（Stream B: ask）
  question_validator.py         M7 按需 vocab 题目校验 + 排除破损 FIXTURE
  targeted_drill.py             M7 Targeted Drill 编排（复用 ProductLoop.run_step）
  diagnosis_bridge.py           M8 Diagnosis 桥（vocab_expert.diagnose -> ERR_VOCAB_* ->
                                id_resolver canonical -> normalize_evidence -> MisconceptionMemory）
"""
from .content_index import VocabIndex, VocabEntry, load_highvalue
from .vocabulary_session import VocabularySession, VocabSessionState
from .fast_pass import FastPass, topic_for, outcome_for
from .learning_event_emitter import LearningEventEmitter
from .persistence import load_or_init, save_session
from .candidate_selection_adapter import select_today_set, word_status, status_snapshot
from .weak_signal import weak_signal_trigger
from .session_io import ask, present_question, present_feedback
from .question_validator import validate_vocab_question, classify_bank
from .targeted_drill import load_drill_questions, questions_for_words, run_drill
from .diagnosis_bridge import diagnose_vocab

__all__ = [
    "VocabIndex", "VocabEntry", "load_highvalue",
    "VocabularySession", "VocabSessionState",
    "FastPass", "topic_for", "outcome_for",
    "LearningEventEmitter",
    "load_or_init", "save_session",
    "select_today_set", "word_status", "status_snapshot",
    "weak_signal_trigger",
    "ask", "present_question", "present_feedback",
    "validate_vocab_question", "classify_bank",
    "load_drill_questions", "questions_for_words", "run_drill",
    "diagnose_vocab",
]
