"""Learning Policy — decide "what to learn next" (B-R1 MVP, rule-based, no ML).

This is the "teacher" layer. It reads a StudentModel (per-student mastery +
error frequency) and emits *Today's Plan*: the single most urgent thing to
practice next.

Decision rule (V7.1 §6.1 — the only authoritative Priority formula, ADR-009)
----------------------------------------------------------------------------
WAVE 6 / W6-POL1 replaced the original first-version heuristic (highest-frequency
error) with the spec's single, canonical Priority model (Ch10 §10.3):

    Priority     = ExamWeight × Weakness × Recoverability × Confidence ÷ TrainingCost
    WordPriority = ExamFrequency × ForgetProbability × ErrorImpact      # vocabulary domain

All five factors (plus the three WordPriority components) are derived from *real
runtime* signals on the StudentModel — no invented numbers, no mock, no KG writes:

    ExamWeight      = canonical taxonomy membership (exam-relevant) + KG teaching-point
                      centrality of the matched training action; unclassified → lower.
    Weakness        = student_gap = 1 - mastery(topic)   (1 - domain_mastery for vocab).
    Recoverability   = 1.0 if a targeted TrainingAction exists, else 0.5 (DIAGNOSTIC only).
    Confidence       = diagnosis confidence (cause_probability) =
                       misconception_memory.confidence = 1 - 0.5**frequency
                       (grows with repeated, stable observations of the same bug).
    TrainingCost     = matched TrainingAction duration (min) / 15 (DIAGNOSTIC baseline);
                      always > 0 (it is the denominator).

WordPriority (vocab only):
    ExamFrequency    = 1 + 0.1·error.count  (how often this vocab item recurs for the student).
    ForgetProbability= 1 - retrievability(topic) from the forgetting curve; moderate baseline.
    ErrorImpact      = 1.0 baseline; per-error severity is a V2 (historical-data) calibration.

Selection: the formula score is computed for every candidate error; the max wins.
Tie-break is deterministic (higher score → higher count → more recent seen → error_id asc).
Vocabulary errors are scored with WordPriority; every other error with Priority. Both reduce
to a single comparable monotone score, so the single sink (``recommend``) can rank them together.

⚠️ ADR-009 single sink: this module is the *only* Priority implementation. No parallel
priority function exists here. (``learning_policy/selector.py`` is a *strategy* selector, not a
priority ranker; ``backend/scripts/teaching_policy_engine.py`` is a separate legacy module
outside the canonical src-world pipeline and is intentionally untouched by this task.)

Output Plan (serialized via ``to_dict``)::

    {
      "priority": "ERR_ARTICLE_THE",            # error_id of the focus (best by formula)
      "reason":   "错误 ERR_ARTICLE_THE 优先级最高（Score=0.596）：薄弱度=0.80、诊断置信度=0.50、累计 2 次",
      "training": "TA_ARTICLE_THE",
      "topic":    "article",
      "is_fallback": false,
      "priority_score": 0.596,
      "priority_breakdown": {"formula": "Priority", "exam_weight": 1.1, "weakness": 0.8,
                              "recoverability": 1.0, "confidence": 0.5, "training_cost": 0.73,
                              "stars": 2},
      "stars": 2
    }

Constraints: NO KG writes, NO ML, simple deterministic rules, single canonical Priority.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from student_model.models import StudentModel, ErrorStat, DEFAULT_MASTERY  # MIG-02: canonical StudentModel (src world)
from .training_registry import (
    ERROR_TOPIC_MAP,
    TOPIC_REP_ERROR,
    training_for_error,
    training_for_topic,
    DIAGNOSTIC_ACTION,
    domain_of_error,
    describe,
)


@dataclass
class Plan:
    priority: str                 # error_id of the focus
    reason: str                   # human-readable rationale
    training: str                 # training action id (TA_*)
    topic: Optional[str] = None   # topic of the focus (None for diagnostic)
    is_fallback: bool = False     # True if chosen via weakest-topic, not errors
    # --- W6-POL1: V7.1 §6.1 explainability (additive; backward-compatible) ---
    priority_score: float = 0.0          # the Priority / WordPriority value used for ordering
    priority_breakdown: Dict = field(default_factory=dict)  # factor trace for auditability
    # --- W6-POL2: V7.1 §6.2 星级（★★★★★）---
    stars: int = 1                        # 1–5★ 训练紧迫度指示；绝不表示「预计 +N 分」(§6.2 红线)

    def to_dict(self) -> Dict:
        return {
            "priority": self.priority,
            "reason": self.reason,
            "training": self.training,
            "topic": self.topic,
            "is_fallback": self.is_fallback,
            "priority_score": self.priority_score,
            "priority_breakdown": self.priority_breakdown,
            "stars": self.stars,
        }


# ===========================================================================
# V7.1 §6.1 — Priority factor functions (real-runtime, monotone, no mock)
# ===========================================================================
def _exam_weight(eid: str) -> float:
    """ExamWeight = 考试重要度 + 出现频率.

    Real runtime signal: canonical taxonomy membership (the error is exam-relevant)
    plus how many KG teaching points the matched training action targets (curriculum
    centrality). Unclassified errors weigh less. Always > 0.
    """
    if eid in ERROR_TOPIC_MAP:
        ta = describe(training_for_error(eid))
        return 1.0 + 0.1 * len(ta.get("kg_tps") or [])
    return 0.5


def _weakness(student: StudentModel, eid: str) -> float:
    """Weakness = student_gap = 1 - mastery(topic).

    Vocabulary / general errors without a topic fall back to domain mastery.
    Clamped to [0, 1]; higher when the student is weaker.
    """
    topic = ERROR_TOPIC_MAP.get(eid)
    if topic is not None:
        m = student.mastery_of(topic)
    else:
        dom = domain_of_error(eid)
        dmp = student.domain_mastery.get(dom)
        m = dmp.mastery if dmp is not None else DEFAULT_MASTERY
    return max(0.0, min(1.0, 1.0 - m))


def _recoverability(eid: str) -> float:
    """Recoverability = fixability.

    An error with a *targeted* TrainingAction is recoverable (1.0); one that can only
    fall back to generic DIAGNOSTIC is less so (0.5).
    """
    return 1.0 if training_for_error(eid) != DIAGNOSTIC_ACTION else 0.5


def _diagnosis_confidence(student: StudentModel, eid: str) -> float:
    """Confidence = 诊断可信度 (cause_probability).

    Real runtime signal: misconception_memory.confidence = 1 - 0.5**frequency
    (grows with repeated, stable observations of the same bug). Neutral 0.5 when the
    error is present in stats but not yet a stable misconception. In [0, 1].
    """
    mc = student.misconception_memory.by_bug.get(eid)
    if mc is not None:
        return float(mc.confidence)
    return 0.5


def _training_cost(eid: str) -> float:
    """TrainingCost = training cost.

    Real runtime signal: the matched TrainingAction's duration (minutes), normalized to
    the DIAGNOSTIC baseline of 15 min. Always > 0 (it is the denominator of Priority).
    """
    dur = describe(training_for_error(eid)).get("duration") or 15
    return max(0.5, dur / 15.0)


# ===========================================================================
# V7.1 §6.1 — WordPriority (vocabulary domain)
# ===========================================================================
def _exam_frequency(student: StudentModel, eid: str) -> float:
    """ExamFrequency of a vocab item.

    Real proxy: how often this vocab error recurs in the student's record
    (more recurrences -> appears more often in this student's exams). Capped [1, 5].
    """
    cnt = student.errors.get(eid, ErrorStat()).count
    return min(5.0, 1.0 + 0.1 * cnt)


def _forget_probability(student: StudentModel, eid: str, today: Optional[str] = None) -> float:
    """ForgetProbability = 1 - retrievability(topic) from the forgetting curve.

    No curve yet -> moderate 0.3 baseline. In [0, 1].
    """
    topic = ERROR_TOPIC_MAP.get(eid)
    if topic is not None:
        fp = student.forgetting_curve.get(topic)
        if fp is not None:
            retr = fp.retrievability(today or date.today().isoformat())
            return max(0.0, 1.0 - retr)
    return 0.3


def _error_impact(eid: str) -> float:
    """ErrorImpact.

    Baseline 1.0; per-error severity calibration is a V2 (historical-data) task.
    """
    return 1.0


# ===========================================================================
# V7.1 §6.1 — the two authoritative formulas (single sink via recommend)
# ===========================================================================
def _priority(student: StudentModel, eid: str, today: Optional[str] = None) -> float:
    """Priority = ExamWeight × Weakness × Recoverability × Confidence ÷ TrainingCost."""
    return (
        _exam_weight(eid)
        * _weakness(student, eid)
        * _recoverability(eid)
        * _diagnosis_confidence(student, eid)
        / _training_cost(eid)
    )


def _word_priority(student: StudentModel, eid: str, today: Optional[str] = None) -> float:
    """WordPriority = ExamFrequency × ForgetProbability × ErrorImpact (vocab only)."""
    return _exam_frequency(student, eid) * _forget_probability(student, eid, today) * _error_impact(eid)


def _score_for(student: StudentModel, eid: str, today: Optional[str] = None) -> float:
    """Dispatch to the vocabulary-specific or general formula by domain."""
    if domain_of_error(eid) == "vocab":
        return _word_priority(student, eid, today)
    return _priority(student, eid, today)


def _breakdown(student: StudentModel, eid: str, today: Optional[str] = None) -> Dict:
    """Factor trace for auditability / explainability."""
    if domain_of_error(eid) == "vocab":
        return {
            "formula": "WordPriority",
            "exam_frequency": round(_exam_frequency(student, eid), 4),
            "forget_probability": round(_forget_probability(student, eid, today), 4),
            "error_impact": _error_impact(eid),
        }
    return {
        "formula": "Priority",
        "exam_weight": round(_exam_weight(eid), 4),
        "weakness": round(_weakness(student, eid), 4),
        "recoverability": _recoverability(eid),
        "confidence": round(_diagnosis_confidence(student, eid), 4),
        "training_cost": round(_training_cost(eid), 4),
    }


# ---------------------------------------------------------------------------
# V7.1 §6.2 — 星级（★★★★★）口径（单 sink 复用 _score_for）
# ---------------------------------------------------------------------------
# 星级仅表示「训练紧迫度 / 推荐强度」，由权威 Priority / WordPriority 分值映射而来；
# 绝不表示「预计 +N 分」（§6.2 红线：Score Benefit Model 仅在积累真实训练→复测→考试数据
# 后才成立，属 V2/V3）。阈值为本阶段（V1）固定启发式，V2 用真实 delta 数据重新标定。
STAR_RUBRIC = [
    (2.5, 5, "极高优先级：弱项且考试高频，强烈建议立即训练"),
    (1.3, 4, "高优先级：明显薄弱或高频考点"),
    (0.7, 3, "中优先级：可安排常规训练"),
    (0.3, 2, "低优先级：轻微薄弱，可延后"),
    (0.0, 1, "极低优先级：暂非重点"),
]


def priority_stars(score: float) -> int:
    """将权威 Priority / WordPriority 分值映射到 1–5 星（确定性、单调、可解释）。

    与 `recommend` 共用同一 `_score_for` 单公式源（ADR-009），星级只是其 UI 呈现，
    不引入任何平行评分。
    """
    s = max(0.0, float(score))
    for threshold, stars, _rationale in STAR_RUBRIC:
        if s >= threshold:
            return stars
    return 1


# ---------------------------------------------------------------------------
def _weakest_topic(student: StudentModel):
    """Return the topic with the lowest mastery (None if no mastery signal)."""
    if not student.mastery:
        return None
    # default mastery for unseen topics is handled by StudentModel.mastery_of,
    # but for "weakest" we only consider topics that have a recorded value.
    weakest = min(student.mastery.items(), key=lambda kv: (kv[1], kv[0]))
    return weakest[0]


def recommend(student: StudentModel, today: Optional[str] = None) -> Plan:
    """Produce Today's Plan for a student.

    Pure function of the StudentModel state — deterministic, no ML, no KG writes.
    Ranks every candidate error by the V7.1 §6.1 Priority / WordPriority formula and
    returns the highest-priority one (ADR-009 single sink).
    """
    today = today or date.today().isoformat()

    # --- candidate pool: every error the student has actually made (count > 0) ---
    candidates = [(eid, st) for eid, st in student.errors.items() if st.count > 0]
    if candidates:
        scored = []
        for eid, st in candidates:
            s = _score_for(student, eid, today)
            # (score desc, count desc, last_seen desc, eid asc) -> deterministic max
            scored.append((s, st.count, st.last_seen or "", eid))
        scored.sort(key=lambda t: (t[0], t[1], t[2], t[3]), reverse=True)
        best_score, best_count, best_seen, best_eid = scored[0]
        topic = ERROR_TOPIC_MAP.get(best_eid)
        bd = _breakdown(student, best_eid, today)
        bd["stars"] = priority_stars(best_score)
        return Plan(
            priority=best_eid,
            reason=(
                f"错误 {best_eid} 优先级最高（Score={best_score:.3f}，{bd['stars']}★）："
                f"薄弱度={_weakness(student, best_eid):.2f}、"
                f"诊断置信度={_diagnosis_confidence(student, best_eid):.2f}、"
                f"累计 {best_count} 次"
            ),
            training=training_for_error(best_eid),
            topic=topic,
            is_fallback=False,
            priority_score=round(best_score, 4),
            priority_breakdown=bd,
            stars=bd["stars"],
        )

    # --- path 2: weakest topic (no errors recorded yet) -----------------
    topic = _weakest_topic(student)
    if topic is not None:
        mastery = student.mastery_of(topic)
        rep_err = TOPIC_REP_ERROR.get(topic, "ERR_UNCLASSIFIED")
        return Plan(
            priority=rep_err,
            reason=(
                f"尚无错误记录；掌握度最低的主题为 {topic}（{mastery:.2f}），"
                f"建议优先巩固"
            ),
            training=training_for_topic(topic),
            topic=topic,
            is_fallback=True,
            priority_score=round(1.0 - mastery, 4),
            priority_breakdown={"formula": "weakness", "weakness": round(1.0 - mastery, 4)},
        )

    # --- path 3: brand-new student, no signal ---------------------------
    return Plan(
        priority="ERR_UNCLASSIFIED",
        reason="新学生无历史信号，建议先做综合诊断以定位薄弱技能",
        training=DIAGNOSTIC_ACTION,
        topic=None,
        is_fallback=True,
        priority_score=0.0,
        priority_breakdown={"formula": "diagnostic"},
    )


def rank(student: StudentModel, today: Optional[str] = None) -> List["Plan"]:
    """V7.1 §6.2 排序输出：返回全部候选错误的**确定性有序** Plan 列表（同输入同序）。

    每个 Plan 携带 `stars`（1–5★ 紧迫度，由权威 Priority / WordPriority 映射）。复用
    `_score_for` 单公式源（ADR-009），与 `recommend` 排序完全一致；`rank()[0]` 即
    `recommend()` 的焦点项。`rank` 不引入任何平行评分，星级仅为 Priority 的 UI 呈现。
    """
    today = today or date.today().isoformat()
    candidates = [(eid, st) for eid, st in student.errors.items() if st.count > 0]
    if not candidates:
        return []
    scored = []
    for eid, st in candidates:
        s = _score_for(student, eid, today)
        # (score desc, count desc, last_seen desc, eid asc) -> 全序、确定性
        scored.append((s, st.count, st.last_seen or "", eid))
    scored.sort(key=lambda t: (t[0], t[1], t[2], t[3]), reverse=True)
    plans: List["Plan"] = []
    for s, cnt, seen, eid in scored:
        topic = ERROR_TOPIC_MAP.get(eid)
        bd = _breakdown(student, eid, today)
        bd["stars"] = priority_stars(s)
        plans.append(Plan(
            priority=eid,
            reason=(
                f"错误 {eid}（Score={s:.3f}，{bd['stars']}★）："
                f"薄弱度={_weakness(student, eid):.2f}、"
                f"诊断置信度={_diagnosis_confidence(student, eid):.2f}、累计 {cnt} 次"
            ),
            training=training_for_error(eid),
            topic=topic,
            is_fallback=False,
            priority_score=round(s, 4),
            priority_breakdown=bd,
            stars=bd["stars"],
        ))
    return plans
