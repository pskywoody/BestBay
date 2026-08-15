"""vocabulary_session.py — M2 会话状态机（Wave 1，Vocab MVP）。

职责：编排「看词 → 回忆 → 翻面 → 自评 → 续接」的呈现状态机。
**不含任何诊断 / 证据 / 校验逻辑**，也不写 Student Model（写入由 fast_pass 负责）。

设计约束（PO LOCKED）：
  * 仅做呈现与自评采集；`self_assess` 接收调用方传来的 known|fuzzy|unknown，
    自身不调用 ask() / 不读 stdin / 不触发 diagnosis / 不碰 evidence / 不碰 ERR_VOCAB_*。
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class VocabSessionState(enum.Enum):
    SHOW_WORD = "SHOW_WORD"      # 展示词，等待主动回忆
    WAIT_RECALL = "WAIT_RECALL"  # 学生回忆中
    REVEAL = "REVEAL"            # 翻面，展示答案侧
    SELF_ASSESS = "SELF_ASSESS"  # 学生自评中
    NEXT = "NEXT"                # 准备下一个
    DONE = "DONE"                # 全部完成


# 自评三态（仅作为「回忆信号」，不在此新建任何掌握度/word_state 字段）
SelfAssessment = enum.Enum("SelfAssessment", ["KNOWN", "FUZZY", "UNKNOWN"])
KNOWN = SelfAssessment.KNOWN
FUZZY = SelfAssessment.FUZZY
UNKNOWN = SelfAssessment.UNKNOWN


@dataclass
class WordRecord:
    """单个词在会话中的呈现 + 自评记录（纯展示层数据，非模型状态）。"""

    word: str
    recalled: bool = False          # 是否进入回忆阶段
    revealed: bool = False          # 是否翻面
    assessment: Optional[str] = None  # known|fuzzy|unknown


class VocabularySession:
    """Fast Pass 会话状态机。"""

    def __init__(self, user_id: str, session_id: str, words: List[str]):
        self.user_id = user_id
        self.session_id = session_id
        self.words: List[str] = list(words)
        self.idx: int = 0
        self.state: VocabSessionState = VocabSessionState.SHOW_WORD
        self.records: List[WordRecord] = []

    # -- 查询 --
    def current_word(self) -> Optional[str]:
        if 0 <= self.idx < len(self.words):
            return self.words[self.idx]
        return None

    def is_done(self) -> bool:
        return self.state == VocabSessionState.DONE

    # -- 状态迁移（呈现 + 采集，无写入模型） --
    def present(self) -> str:
        """展示当前词，进入回忆等待。返回被展示的词。"""
        w = self.current_word()
        if w is None:
            self.state = VocabSessionState.DONE
            raise StopIteration("no more words")
        # 确保有对应 record
        if len(self.records) <= self.idx:
            self.records.append(WordRecord(word=w))
        self.state = VocabSessionState.WAIT_RECALL
        return w

    def reveal(self) -> str:
        """翻面：进入展示答案侧。返回当前词（由调用方取答案侧内容）。"""
        if self.state not in (VocabSessionState.WAIT_RECALL, VocabSessionState.REVEAL):
            raise RuntimeError(f"reveal() 只能在 WAIT_RECALL 后调用，当前 {self.state}")
        self.records[self.idx].recalled = True
        self.records[self.idx].revealed = True
        self.state = VocabSessionState.REVEAL
        return self.current_word()

    def self_assess(self, assessment: str) -> WordRecord:
        """采集自评（known|fuzzy|unknown）。不写模型、不诊断。"""
        if self.state != VocabSessionState.REVEAL:
            raise RuntimeError(f"self_assess() 只能在 REVEAL 后调用，当前 {self.state}")
        assessment = (assessment or "").lower()
        if assessment not in ("known", "fuzzy", "unknown"):
            raise ValueError(f"assessment 必须是 known|fuzzy|unknown，收到 {assessment!r}")
        rec = self.records[self.idx]
        rec.assessment = assessment
        self.state = VocabSessionState.SELF_ASSESS
        return rec

    def next(self) -> Optional[str]:
        """续接到下一个词。返回下一个词或 None（完成）。"""
        if self.state != VocabSessionState.SELF_ASSESS:
            raise RuntimeError(f"next() 只能在 SELF_ASSESS 后调用，当前 {self.state}")
        self.idx += 1
        if self.idx >= len(self.words):
            self.state = VocabSessionState.DONE
            return None
        self.state = VocabSessionState.SHOW_WORD
        return self.current_word()

    def summary(self) -> Dict:
        return {
            "user_id": self.user_id,
            "session_id": self.session_id,
            "total": len(self.words),
            "assessments": {r.word: r.assessment for r in self.records},
        }
