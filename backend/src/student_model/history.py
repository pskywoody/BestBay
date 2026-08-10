"""history.py —— 学生作答滚动日志（Attempt History）。

每次作答（无论对错、无论来自哪个 App）都作为一条 AttemptRecord 追加进来，
供认知历史聚合、错误模式挖掘与可解释性回溯使用。只追加、不修改历史，
保证「系统越来越懂他」的过程可被审计。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass
class AttemptRecord:
    tp_id: str
    question_id: str = ""
    user_input: str = ""
    correct_answer: str = ""
    is_correct: bool = False
    error_type: Optional[str] = None       # rule_missing / concept_confusion / careless_error / correct
    primary_bug: Optional[str] = None      # 命中的 bug_id（仅错误时）
    response_time_ms: int = 0
    hint_used: bool = False
    answer_changed: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class AttemptHistory:
    """滚动作答日志，仅保留最近 max_len 条（默认 100）以控制存储。"""
    records: List[AttemptRecord] = field(default_factory=list)
    max_len: int = 100

    def record(self, rec: AttemptRecord) -> None:
        self.records.append(rec)
        if len(self.records) > self.max_len:
            self.records = self.records[-self.max_len:]

    def recent(self, n: int) -> List[AttemptRecord]:
        return self.records[-n:]

    def wrong_records(self, n: Optional[int] = None) -> List[AttemptRecord]:
        src = self.records if n is None else self.recent(n)
        return [r for r in src if not r.is_correct]

    def count_by_error_type(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for r in self.records:
            if r.error_type and r.error_type != "correct":
                out[r.error_type] = out.get(r.error_type, 0) + 1
        return out

    def total(self) -> int:
        return len(self.records)

    def wrong_count(self) -> int:
        return sum(1 for r in self.records if not r.is_correct)
