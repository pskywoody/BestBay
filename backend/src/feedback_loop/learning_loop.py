"""F-R1 Learning Loop — close the Feedback Loop (BestBay Architecture Review R1).

This module wires the *practice result* back into the student's state and then
re-invokes the Teaching Policy, producing the next plan. It is the layer the
review flagged as missing (``Feedback Loop ❌``):

    Lesson (Training Engine)  ->  Attempt(s)  ->  Student Model  ->  Policy
                                       |                              ^
                                       +------------------------------+

Public API
----------
* ``LearningLoop.record_attempt(student, attempt, target_error_id)``
* ``LearningLoop.record_attempts(student, attempts, target_error_id)``
* ``LearningLoop.step(student, practice, attempts) -> LearningStepResult``
* ``LearningLoop.attempt_from_answer(diagnoser, ...) -> Attempt``  (A-R2 hook)

Design decisions
----------------
1. **Attribution.** A practice unit (``TrainingResult`` / ``Lesson``) trains one
   skill = ``target_error_id``. A *wrong* attempt uses its own diagnosed
   ``error`` when present, otherwise the practiced skill. A *correct* attempt
   attributes mastery gain to the practiced skill (``target_error_id``).

2. **Recovery rule (the "AI 调整" step).** In B-R1, a correct attempt only
   raised mastery. Here, a *correct* attempt on a skill that still has a
   recorded error count also **decrements that error's frequency** — the student
   has just demonstrated the skill, so its urgency drops. This is what lets the
   policy eventually *shift focus* away from a recovered skill. Still
   deterministic, no ML, no KG writes.

3. **Pluggable practice unit.** ``practice`` may be a ``TrainingResult``, a
   ``Lesson``, a bare ``error_id`` string, or ``None``; the loop extracts the
   practiced skill id from it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from student_model.models import StudentModel  # MIG-02: canonical StudentModel
from learning_policy.learning_policy import recommend, Plan  # canonical Policy (src world)
from .attempt import Attempt

_ERR_UNCLASSIFIED = "ERR_UNCLASSIFIED"
_ERROR_PATTERNS_PATH = Path(__file__).resolve().parents[2] / "data" / "kg" / "error_patterns.json"


def _load_error_targets() -> Dict[str, str]:
    """Map error_id -> diagnosis *skill* target (from the taxonomy, read-only).

    The diagnosis engine's rules match on a *skill* token (e.g. ``"tense"``,
    ``"non_finite"``), not on the error_id. ``error_patterns.json`` carries the
    canonical ``sub_category`` for each error, which is exactly that skill token.
    """
    if not _ERROR_PATTERNS_PATH.exists():
        return {}
    try:
        data = json.loads(_ERROR_PATTERNS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    errs = data.get("errors", data if isinstance(data, list) else [])
    return {e["id"]: (e.get("sub_category") or e.get("category")) for e in errs if "id" in e}


@dataclass
class LearningStepResult:
    """Output of one learning-loop step: the updated student + next plan."""
    student: StudentModel
    plan: Plan
    attempts_recorded: int
    target_error_id: Optional[str]
    state_changes: List[Dict] = field(default_factory=list)  # W6-SM2：本次 step 触发的五态迁移

    def to_dict(self) -> Dict:
        return {
            "student_state": self.student.to_dict(),
            "plan": self.plan.to_dict(),
            "attempts_recorded": self.attempts_recorded,
            "target_error_id": self.target_error_id,
            "state_changes": self.state_changes,  # 供反馈链路解释「为什么认为学生会/不会」
        }


class LearningLoop:
    def __init__(self, today: Optional[str] = None):
        self.today = today or date.today().isoformat()
        self._error_targets = _load_error_targets()

    # -- practice-unit helpers -------------------------------------------
    @staticmethod
    def _target_error(practice) -> Optional[str]:
        """Extract the practiced skill (error_id) from a practice unit."""
        if practice is None:
            return None
        if isinstance(practice, str):
            return practice
        return getattr(practice, "error", None) or getattr(practice, "error_id", None)

    @staticmethod
    def _lesson_id(practice) -> Optional[str]:
        """Extract a stable id for the practice unit (for traceability)."""
        if practice is None:
            return None
        if isinstance(practice, str):
            return practice
        return (
            getattr(practice, "training", None)
            or getattr(practice, "training_id", None)
            or getattr(practice, "error_id", None)
        )

    # -- core: fold one attempt into the student state ------------------
    def record_attempt(
        self,
        student: StudentModel,
        attempt: Attempt,
        target_error_id: Optional[str] = None,
    ) -> None:
        eid = attempt.error or target_error_id
        if eid is None:
            return  # nothing attributable — defensive no-op

        if attempt.correct:
            student.update(eid, "correct", today=self.today)
            # Recovery: a demonstrated-correct skill loses one unit of urgency.
            st = student.errors.get(eid)
            if st is not None and st.count > 0:
                st.count -= 1
        else:
            student.update(eid, "wrong", today=self.today)
            attempt.error = eid  # normalise: store the attributed error id

    def record_attempts(
        self,
        student: StudentModel,
        attempts: List[Attempt],
        target_error_id: Optional[str] = None,
    ) -> None:
        for a in attempts:
            self.record_attempt(student, a, target_error_id)

    # -- one full loop step ---------------------------------------------
    def step(
        self,
        student: StudentModel,
        practice,
        attempts: List[Attempt],
    ) -> LearningStepResult:
        """Apply a lesson's practice results, then recommend the next plan."""
        target = self._target_error(practice)
        lid = self._lesson_id(practice)
        before_n = len(student.state_transition_log)  # W6-SM2：快照迁移前日志长度
        for a in attempts:
            if not a.lesson_id:
                a.lesson_id = lid or ""
            self.record_attempt(student, a, target)
        # W6-SM2：本次 step 新触发的五态迁移（供反馈链路解释）
        changes = [t.to_dict() for t in student.state_transition_log[before_n:]]
        plan = recommend(student)
        return LearningStepResult(
            student=student,
            plan=plan,
            attempts_recorded=len(attempts),
            target_error_id=target,
            state_changes=changes,
        )

    # -- A-R2 integration: build an Attempt from a raw practice answer --
    def attempt_from_answer(
        self,
        diagnoser,
        *,
        student_id: str,
        practice,
        question: str,
        student_answer: str,
        correct_answer: str,
    ) -> Attempt:
        """Run the A-R2 diagnoser on a raw answer to produce a populated Attempt.

        Lets a raw practice answer flow through diagnosis into the student state:
        student answer -> Diagnoser -> error_id -> Attempt.
        """
        target = self._target_error(practice)
        lid = self._lesson_id(practice)
        # The diagnosis engine matches on a *skill* token, not the error_id;
        # resolve it from the taxonomy (error_id -> sub_category).
        target_skill = self._error_targets.get(target) or target or ""
        domain = getattr(practice, "domain", None) or ""
        # MIG-01: 统一 schema 后从 diagnosis_engine.models 取 canonical DiagnosisInput
        from diagnosis_engine.models import DiagnosisInput
        inp = DiagnosisInput(
            domain=domain,
            target=target_skill,
            student_answer=student_answer,
            correct_answer=correct_answer,
        )
        res = diagnoser.diagnose(inp)
        return Attempt(
            student_id=student_id,
            lesson_id=lid or "",
            question=question,
            answer=student_answer,
            correct=res.is_correct,
            error=res.error_id,
            timestamp=self.today,
        )


# Module-level convenience mirroring backend.src.learning_policy's `recommend`.
def run_step(student: StudentModel, practice, attempts: List[Attempt], today: Optional[str] = None) -> LearningStepResult:
    return LearningLoop(today=today).step(student, practice, attempts)
