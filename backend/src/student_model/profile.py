"""profile.py — S-R1 学生状态画像组件（MIG-02 自 backend/student/student_model.py 移植）。

包含 StudentProfile 的 6 个必保组件及其 dataclass：
    * knowledge_mastery  — per-topic skill estimate + attempt bookkeeping
    * error_history      — chronologically ordered error events
    * forgetting_curve   — Ebbinghaus-lite memory-stability per topic
    * confidence         — model-inferred student confidence (overall + by domain)
    * recent_performance — rolling window of recent attempts (accuracy/streak/trend)

本模块仅定义组件与常量，不依赖 KG，不引入 ML。统一后的唯一 StudentModel
位于 `models.py`，复用本模块的全部组件。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

# Canonical ERROR_TOPIC_MAP (MIG-06): error_id -> topic (sub_category), derived
# from data/kg/error_patterns.json. Imported here to replace the former LOCAL
# 15-entry duplicate in this module (production-readiness cleanup). This also
# reconciles the legacy `reading_*` topic naming (reading_main_idea /
# reading_detail / reading_inference) to the canonical `main_idea` / `detail` /
# `inference` sub_category namespace. (src-world import: backend/src on sys.path)
from knowledge_graph.error_topic_map import ERROR_TOPIC_MAP

# --- tuning constants (deterministic; no ML) --------------------------------
DEFAULT_MASTERY = 0.6       # cold-start prior before any signal
MASTERY_DECAY = 0.08        # mastery lost per wrong attempt on the topic
MASTERY_GAIN = 0.05         # mastery gained per correct attempt on the topic

# Forgetting curve (Ebbinghaus-lite memory stability, in days).
DEFAULT_STRENGTH = 2.0      # cold-start memory stability (days)
STRENGTH_GROWTH = 1.3       # multiplier applied to stability on a correct recall
STRENGTH_BASE = 0.5         # additive floor added to stability on correct recall
STRENGTH_DECAY = 0.6        # multiplier applied to stability on a wrong attempt
MIN_STRENGTH = 0.5          # floor so retrievability never collapses to 0 instantly
MAX_STRENGTH = 60.0         # ceiling (≈2 months stable)
FORGETTING_IMPACT = 0.5     # fraction of (1 - retrievability) subtracted from mastery
RETRIEVAL_RISK_THRESHOLD = 0.5  # retrievability below this == "at risk of forgetting"

# Confidence model.
CONF_BASE = 0.5
CONF_ACC_SCALE = 0.6         # weight of recent-window accuracy
CONF_STREAK_SCALE = 0.05     # weight of current streak
CONF_MIN = 0.05
CONF_MAX = 0.99

DEFAULT_WINDOW = 20         # recent_performance rolling window size

# error_id -> topic whose mastery is adjusted when that error occurs.
# UNIFIED to the canonical MIG-06 source: ERROR_TOPIC_MAP is imported from
# knowledge_graph.error_topic_map (180-entry map derived from
# data/kg/error_patterns.json). The former LOCAL 15-entry duplicate (which used
# the legacy `reading_*` topic naming) has been removed; canonical now covers all
# emitted error_ids (ERR_SPELLING was forward-compat only and is not emitted by
# the A-R2 rules, so it is intentionally absent from the canonical map).

# fine-grained question target -> canonical topic. A correct attempt carries no
# error_id, so its ``target`` (e.g. "present_perfect") must still resolve to the
# SAME canonical topic ("tense") that an ERR_TENSE_FORM wrong attempt uses.
TARGET_TOPIC_MAP: Dict[str, str] = {
    # grammar
    "present_perfect": "tense",
    "past_simple": "tense",
    "infinitive": "nonfinite",
    "gerund": "nonfinite",
    "voice": "voice",
    "agreement": "agreement",
    "relative_clause": "clause",
    "noun_clause": "clause",
    # vocabulary
    "collocation": "collocation",
    "word_sense": "word_sense",
    "pos": "pos",
    "word_unknown": "vocabulary",
    # reading
    "detail": "detail",
    "inference": "inference",
    "main_idea": "main_idea",
}

_ERR_UNCLASSIFIED = "ERR_UNCLASSIFIED"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _parse_day(d: Any) -> date:
    """Accept a ``date`` or an ISO ``str`` and return a ``date``."""
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d))


# ---------------------------------------------------------------------------
# component dataclasses
# ---------------------------------------------------------------------------
@dataclass
class MasteryPoint:
    """One knowledge point's mastery state (knowledge_mastery value)."""
    mastery: float = DEFAULT_MASTERY
    attempts: int = 0
    correct: int = 0
    wrong: int = 0
    first_seen: Optional[str] = None
    last_practiced: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mastery": round(self.mastery, 4),
            "attempts": self.attempts,
            "correct": self.correct,
            "wrong": self.wrong,
            "first_seen": self.first_seen,
            "last_practiced": self.last_practiced,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MasteryPoint":
        return cls(
            mastery=float(d.get("mastery", DEFAULT_MASTERY)),
            attempts=int(d.get("attempts", 0)),
            correct=int(d.get("correct", 0)),
            wrong=int(d.get("wrong", 0)),
            first_seen=d.get("first_seen"),
            last_practiced=d.get("last_practiced"),
        )


@dataclass
class ErrorEvent:
    """A single diagnosed error (error_history element)."""
    ts: str
    error_id: str
    domain: str = ""
    target: str = ""
    confidence: float = 0.0
    question_id: str = ""
    evidence: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ts": self.ts,
            "error_id": self.error_id,
            "domain": self.domain,
            "target": self.target,
            "confidence": round(self.confidence, 4),
            "question_id": self.question_id,
            "evidence": list(self.evidence),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ErrorEvent":
        return cls(
            ts=d.get("ts", ""),
            error_id=d.get("error_id", ""),
            domain=d.get("domain", ""),
            target=d.get("target", ""),
            confidence=float(d.get("confidence", 0.0)),
            question_id=d.get("question_id", ""),
            evidence=list(d.get("evidence", [])),
        )


@dataclass
class ForgettingPoint:
    """Memory stability for one topic (forgetting_curve value)."""
    last_practiced: Optional[str] = None
    strength: float = DEFAULT_STRENGTH  # memory stability in days

    def retrievability(self, today: Any) -> float:
        """Probability the memory is still retrievable at ``today``."""
        if not self.last_practiced:
            return 1.0
        elapsed = (_parse_day(today) - _parse_day(self.last_practiced)).days
        if elapsed <= 0:
            return 1.0
        return math.exp(-elapsed / max(self.strength, 1e-6))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "last_practiced": self.last_practiced,
            "strength": round(self.strength, 4),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ForgettingPoint":
        return cls(
            last_practiced=d.get("last_practiced"),
            strength=float(d.get("strength", DEFAULT_STRENGTH)),
        )


@dataclass
class ConfidenceState:
    """Model-inferred student confidence (confidence component)."""
    overall: float = CONF_BASE
    by_domain: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall": round(self.overall, 4),
            "by_domain": {k: round(v, 4) for k, v in self.by_domain.items()},
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ConfidenceState":
        return cls(
            overall=float(d.get("overall", CONF_BASE)),
            by_domain={k: float(v) for k, v in (d.get("by_domain") or {}).items()},
        )


@dataclass
class PerfAttempt:
    domain: str = ""
    correct: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {"domain": self.domain, "correct": self.correct}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PerfAttempt":
        return cls(domain=d.get("domain", ""), correct=bool(d.get("correct", False)))


@dataclass
class PerformanceWindow:
    """Rolling window of recent attempts (recent_performance component)."""
    window_size: int = DEFAULT_WINDOW
    attempts: List[PerfAttempt] = field(default_factory=list)

    def push(self, domain: str, correct: bool) -> None:
        self.attempts.append(PerfAttempt(domain=domain, correct=correct))
        # keep only the most recent window_size attempts
        if len(self.attempts) > self.window_size:
            self.attempts = self.attempts[-self.window_size:]

    def accuracy(self) -> float:
        if not self.attempts:
            return 0.0
        return sum(1 for a in self.attempts if a.correct) / len(self.attempts)

    def by_domain(self, domain: str) -> float:
        sub = [a for a in self.attempts if a.domain == domain]
        if not sub:
            return 0.0
        return sum(1 for a in sub if a.correct) / len(sub)

    def streak(self) -> int:
        """Current consecutive-run length; + for correct, - for wrong."""
        if not self.attempts:
            return 0
        sign = 1 if self.attempts[-1].correct else -1
        n = 0
        for a in reversed(self.attempts):
            if (a.correct and sign > 0) or (not a.correct and sign < 0):
                n += 1
            else:
                break
        return sign * n

    def trend(self) -> float:
        """Accuracy of the second half minus the first half (recent - earlier)."""
        n = len(self.attempts)
        if n < 4:
            return 0.0
        half = n // 2
        first = self.attempts[:half]
        second = self.attempts[half:]
        a1 = sum(1 for x in first if x.correct) / len(first)
        a2 = sum(1 for x in second if x.correct) / len(second)
        return round(a2 - a1, 4)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "window_size": self.window_size,
            "accuracy": round(self.accuracy(), 4),
            "streak": self.streak(),
            "trend": self.trend(),
            "attempts": [a.to_dict() for a in self.attempts],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PerformanceWindow":
        return cls(
            window_size=int(d.get("window_size", DEFAULT_WINDOW)),
            attempts=[PerfAttempt.from_dict(a) for a in d.get("attempts", [])],
        )


@dataclass
class StateChange:
    """Output of ``apply_diagnosis`` — the delta describing student-state change."""
    student_id: str
    applied: bool
    topic: Optional[str]
    is_correct: bool
    mastery_before: float
    mastery_after: float
    forgetting_retrievability: float   # retrievability at update time (pre-refresh)
    confidence_before: float
    confidence_after: float
    error_appended: Optional[Dict[str, Any]]
    performance_accuracy: float
    at_risk: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "student_id": self.student_id,
            "applied": self.applied,
            "topic": self.topic,
            "is_correct": self.is_correct,
            "mastery_before": round(self.mastery_before, 4),
            "mastery_after": round(self.mastery_after, 4),
            "forgetting_retrievability": round(self.forgetting_retrievability, 4),
            "confidence_before": round(self.confidence_before, 4),
            "confidence_after": round(self.confidence_after, 4),
            "error_appended": self.error_appended,
            "performance_accuracy": round(self.performance_accuracy, 4),
            "at_risk": self.at_risk,
        }


# ---------------------------------------------------------------------------
# legacy ErrorStat (kept for 100% backward compatibility with learning_loop)
# ---------------------------------------------------------------------------
@dataclass
class ErrorStat:
    count: int = 0
    last_seen: Optional[str] = None

    def to_dict(self) -> Dict:
        return {"count": self.count, "last_seen": self.last_seen}
