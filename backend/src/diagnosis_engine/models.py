from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class DiagnosisInput:
    question_id: str
    user_input: str
    correct_answer: str
    response_time_ms: int
    hint_used: bool = False
    answer_changed: bool = False
    question_type: str = "grammar_fill"


@dataclass
class DiagnosisResult:
    primary_bug: str
    confidence: float
    error_type: str  # "rule_missing" | "concept_confusion" | "careless_error"
    related_tp_ids: List[str] = field(default_factory=list)
    root_cause_tp: Optional[str] = None  # 根因（前置依赖缺失）
    evidence: Optional[dict] = None
    recommended_strategy: str = "error_contrast"
    teaching_hint: str = ""


@dataclass
class MasteryUpdate:
    tp_id: str
    old_mastery: float
    new_mastery: float
    delta: float
    confidence_delta: float
    stability_delta: float
    updated_at: str
