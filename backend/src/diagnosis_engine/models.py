"""diagnosis_engine models — MIG-01 统一诊断 I/O 契约。

合并 A-R2（``backend/diagnosis/schema``）与权威 ``src/diagnosis_engine`` 的
两套 DiagnosisInput / DiagnosisResult，使：
  * ``core/orchestrator`` 仍用权威形态（user_input / correct_answer / ... + 读 result.primary_bug）；
  * ``student_model.apply_diagnosis`` / ``learning_loop`` 仍用 A-R2 形态
    （domain / target / student_answer / is_correct / error_id）；
  * 二者引用同一份 canonical 数据类，消除双实现 / 双 schema。

关键约定（MIG-01）：
  * ``error_id`` 是 v3.1 canonical 首要错误标识（如 ``ERR_TENSE_FORM``）。
  * ``primary_bug`` 是 **向后兼容的 property 别名**，永远等于 ``error_id``；
    字段名保留以满足 orchestrator 冻结契约，值语义已切换为 v3.1 error_id
    （不再承载 legacy bug_id）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class MasteryUpdate:
    tp_id: str
    old_mastery: float
    new_mastery: float
    delta: float
    confidence_delta: float
    stability_delta: float
    updated_at: str


@dataclass
class DiagnosisInput:
    # --- 权威形态（core/orchestrator 构造） ---
    question_id: str = ""
    user_input: str = ""
    correct_answer: str = ""
    response_time_ms: int = 0
    hint_used: bool = False
    answer_changed: bool = False
    question_type: str = ""          # 题型，可降级为 domain

    # --- A-R2 形态（learning_loop / student_model 构造） ---
    student_answer: str = ""         # == user_input（作答）
    domain: str = ""                 # grammar | vocabulary | reading | writing | listening
    target: str = ""                 # 细粒度技能点（present_perfect / voice / detail ...）
    knowledge_target: str = ""        # == target 的别名

    # --- 便捷访问 ---
    def effective_answer(self) -> str:
        """作答：优先 user_input，回退 student_answer。"""
        return self.user_input or self.student_answer

    def effective_domain(self) -> str:
        return self.domain or self.question_type

    def effective_target(self) -> str:
        return self.target or self.knowledge_target

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DiagnosisInput":
        return cls(
            question_id=d.get("question_id", ""),
            user_input=d.get("user_input", d.get("student_answer", "")),
            student_answer=d.get("student_answer", d.get("user_input", "")),
            correct_answer=d.get("correct_answer", ""),
            response_time_ms=d.get("response_time_ms", 0),
            hint_used=d.get("hint_used", False),
            answer_changed=d.get("answer_changed", False),
            question_type=d.get("question_type", d.get("domain", "")),
            domain=d.get("domain", d.get("question_type", "")),
            target=d.get("target", d.get("knowledge_target", "")),
            knowledge_target=d.get("knowledge_target", d.get("target", "")),
        )


@dataclass
class DiagnosisResult:
    # --- canonical 首要错误标识（v3.1 error_id） ---
    error_id: Optional[str] = None
    confidence: float = 0.0
    error_type: str = "correct"      # rule_missing | concept_confusion | careless_error | correct
    is_correct: bool = False
    domain: str = ""
    target: str = ""

    # --- orchestrator / 下游消费字段 ---
    related_tp_ids: List[str] = field(default_factory=list)
    root_cause_tp: Optional[str] = None   # 根因（前置依赖缺失），沿 KG 计算
    evidence: List[str] = field(default_factory=list)
    recommended_strategy: str = "error_contrast"
    teaching_hint: str = ""
    # W6-DX1：诊断链消费到的历史 signal_detection（来自 prior_evidence），可观测记录。
    # 由 DiagnosisService.diagnose 在「diagnose 链」入口读取 prior_evidence 后填充。
    consumed_signal_detection: List[Dict[str, Any]] = field(default_factory=list)

    # --- 向后兼容别名：primary_bug 永远等于 error_id（v3.1 canonical） ---
    @property
    def primary_bug(self) -> Optional[str]:
        return self.error_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_id": self.error_id,
            "primary_bug": self.error_id,
            "confidence": round(self.confidence, 4),
            "error_type": self.error_type,
            "is_correct": self.is_correct,
            "domain": self.domain,
            "target": self.target,
            "related_tp_ids": list(self.related_tp_ids),
            "root_cause_tp": self.root_cause_tp,
            "evidence": list(self.evidence),
            "recommended_strategy": self.recommended_strategy,
            "teaching_hint": self.teaching_hint,
            "consumed_signal_detection": list(self.consumed_signal_detection),
        }
