"""fast_pass.py — M3 Fast Pass 锁定流（Wave 1，Vocab MVP）。

职责：实现 LOCKED Fast Pass 路径
    word -> recall -> reveal -> self_assess -> next
并把它接到**既有** StudentModel（唯一写入 sink）+ 事件发射器。

🔴 硬约束（PO LOCKED，全程不可违反）：
  * 不得出现 user_answer / ask() / 诊断 / evidence / ERR_VOCAB_*。
  * 不新建第二套 Student Model；不新增 mastery / EMA / word_state / priority 平行字段。
  * 自评 known|fuzzy|unknown 仅作为「回忆信号」，经现有 `StudentModel.update`
    （topic = "vocab::<word>"）落入既有 `knowledge_mastery`（BKT 主更新）。
    known -> correct；fuzzy/unknown -> wrong。零新增状态。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from .vocabulary_session import (
    VocabularySession,
    SelfAssessment,
    KNOWN,
    FUZZY,
    UNKNOWN,
)
from .learning_event_emitter import LearningEventEmitter


def outcome_for(assessment: str) -> str:
    """自评 -> 事件 outcome（契约：correct / hesitated / wrong）。"""
    a = (assessment or "").lower()
    if a == "known":
        return "correct"
    if a == "fuzzy":
        return "hesitated"
    return "wrong"  # unknown


def topic_for(word: str) -> str:
    """vocab 词在既有 StudentModel 中的 topic 键（复用 knowledge_mastery，不加新字段）。"""
    return f"vocab::{word}"


class FastPass:
    """Fast Pass 编排器：呈现 + 翻面 + 采集自评 + 写既有模型 + 发射事件。"""

    def __init__(self, emitter: Optional[LearningEventEmitter] = None):
        self.emitter = emitter or LearningEventEmitter()

    def run(
        self,
        model,
        words: List[str],
        assessments: Iterable[str],
        *,
        user_id: str,
        session_id: str,
        today: Optional[str] = None,
    ) -> Dict:
        """对 words 逐个跑 Fast Pass，assessments 与 words 一一对应（模拟用户点击，非键盘输入）。

        返回 {session, events}。每个词：present -> reveal -> self_assess -> 写模型 -> 发射 LE -> next。
        """
        assessments = list(assessments)
        if len(assessments) != len(words):
            raise ValueError("assessments 与 words 长度必须一致")

        session = VocabularySession(user_id=user_id, session_id=session_id, words=words)
        events: List[Dict] = []

        for word, assessment in zip(words, assessments):
            session.present()       # word
            session.reveal()        # recall -> reveal
            rec = session.self_assess(assessment)  # self_assess

            # ---- Fast Pass -> 现有 StudentModel（唯一写入 sink，无第二模型/无新字段） ----
            is_correct = assessment.lower() == "known"
            model.update(
                error_id=topic_for(word),
                result="correct" if is_correct else "wrong",
                today=today,
            )

            # ---- 发射合法 LEARNING_EVENT（domain=vocab） ----
            ev = self.emitter.emit(
                user_id=user_id,
                session_id=session_id,
                domain="vocab",
                tp_id=topic_for(word),
                outcome=outcome_for(assessment),
                context={
                    "app": "vocab_fast_pass",
                    "word": word,
                    "assessment": assessment,
                    "transfer": False,
                },
            )
            events.append(ev)

            session.next()          # next

        return {"session": session, "events": events}
