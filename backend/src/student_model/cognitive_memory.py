"""cognitive_memory.py —— 按知识点(TP)的认知历史聚合（Cognitive History）。

记录每个 TP 的尝试次数、首次/末次错误类型、错误类型分布等，是「系统越来越懂他」
的基础统计层。区别于 attempt_history（逐条日志），此处是按 TP 的聚合视图。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass
class TPCognitiveHistory:
    tp_id: str
    attempts: int = 0
    first_error: Optional[str] = None       # 首次作答错误类型（或 primary_bug）
    last_error: Optional[str] = None        # 最近一次错误类型（或 primary_bug）
    first_seen_at: Optional[str] = None
    last_seen_at: Optional[str] = None
    error_type_counts: Dict[str, int] = field(default_factory=dict)
    correct_count: int = 0
    wrong_count: int = 0

    def record(self, error_type: Optional[str], primary_bug: Optional[str],
               is_correct: bool, timestamp: str) -> None:
        self.attempts += 1
        if self.first_seen_at is None:
            self.first_seen_at = timestamp
        self.last_seen_at = timestamp
        if is_correct:
            self.correct_count += 1
        else:
            self.wrong_count += 1
            tag = primary_bug or error_type
            if self.first_error is None:
                self.first_error = tag
            self.last_error = tag
            if tag:
                self.error_type_counts[tag] = self.error_type_counts.get(tag, 0) + 1

    @property
    def error_rate(self) -> float:
        return (self.wrong_count / self.attempts) if self.attempts else 0.0


@dataclass
class CognitiveHistory:
    """全部 TP 的认知历史，key 为 tp_id。"""
    by_tp: Dict[str, TPCognitiveHistory] = field(default_factory=dict)

    def record(self, tp_id: str, error_type: Optional[str], primary_bug: Optional[str],
               is_correct: bool, timestamp: str) -> None:
        h = self.by_tp.get(tp_id)
        if h is None:
            h = TPCognitiveHistory(tp_id=tp_id)
            self.by_tp[tp_id] = h
        h.record(error_type, primary_bug, is_correct, timestamp)

    def for_tp(self, tp_id: str) -> Optional[TPCognitiveHistory]:
        return self.by_tp.get(tp_id)

    def weakest(self, top_n: int = 3) -> List[TPCognitiveHistory]:
        """按错误率 + 次数排序返回最薄弱的 TP 列表。"""
        ranked = sorted(
            self.by_tp.values(),
            key=lambda h: (h.error_rate, h.wrong_count),
            reverse=True,
        )
        return ranked[:top_n]
