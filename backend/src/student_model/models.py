"""models.py — 唯一权威 StudentModel（MIG-02 收敛后）。

合并来源：
  * A. backend/src/student_model/models.py  —— Runtime canonical（knowledge_state + 记忆层 + record_attempt）
  * B. backend/student/student_model.py     —— S-R1 Learning Profile（6 必保组件 + apply_diagnosis/update）

合并后全仓仅此一个 StudentModel 类。下游：
  * core/orchestrator / session / runtime / goal_adapter / transfer_runtime_adapter / learning_policy/engine
    —— 使用 record_attempt + knowledge_state + 记忆层。
  * backend/loop/learning_loop / backend/policy/learning_policy
    —— 使用 update/apply_diagnosis + mastery/errors/mastery_of/error_count 兼容视图。

本文件不重写掌握度/遗忘/置信度算法（TECH-DEBT-MIG02 已记录，推迟）。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .history import AttemptHistory, AttemptRecord
from .cognitive_memory import CognitiveHistory, TPCognitiveHistory
from .misconception import MisconceptionMemory, Misconception
from .profile import (
    DEFAULT_MASTERY,
    DEFAULT_STRENGTH,
    CONF_BASE,
    MASTERY_DECAY,
    MASTERY_GAIN,
    STRENGTH_GROWTH,
    STRENGTH_BASE,
    STRENGTH_DECAY,
    MIN_STRENGTH,
    MAX_STRENGTH,
    FORGETTING_IMPACT,
    RETRIEVAL_RISK_THRESHOLD,
    CONF_ACC_SCALE,
    CONF_STREAK_SCALE,
    CONF_MIN,
    CONF_MAX,
    ERROR_TOPIC_MAP,
    TARGET_TOPIC_MAP,
    _ERR_UNCLASSIFIED,
    MasteryPoint,
    ErrorEvent,
    ForgettingPoint,
    ConfidenceState,
    PerformanceWindow,
    StateChange,
    ErrorStat,
)
# Phase 1.3.1 Learning Memory Layer（Raw Memory 唯一事实来源，绝对导入避免循环）
from core.memory_projection import LearningMemory
# R1-4 冷启动零配置（附录 D）：纯辅助函数（seed / EMA bootstrap / 阈值判定）
from . import cold_start
# V7.1 §5：真 BKT/PFA 掌握度估计器 + 五态枚举（W6-SM1，替换自创 EMA±gain/decay）
from .bkt import (
    bkt_update,
    state_of as _bkt_state_of,
    StudentState5,
    DEFAULT_BKT,
    STATE_NOVICE_MAX,
    STATE_LEARNING_MAX,
    STATE_MASTERED_MAX,
)

# W6-SM2：五态迁移可解释 —— 状态迁移日志保留上限（避免持久化无限增长）
MAX_STATE_TRANSITION_LOG = 500


@dataclass
class KnowledgeState:
    mastery: float = 0.0          # 综合掌握度 (0-1)
    confidence: float = 0.0       # 置信度 (0-1)
    stability: float = 0.0        # 稳固度 (0-1)
    last_review: Optional[str] = None
    total_attempts: int = 0
    correct_count: int = 0
    avg_response_time_ms: float = 0.0
    hint_count: int = 0


@dataclass
class CognitiveProfile:
    syntax_detection: float = 0.0     # 句法检测能力
    memory_retention: float = 0.0     # 记忆保持能力
    reading_speed: float = 0.0       # 阅读速度
    attention_control: float = 0.0    # 注意力控制


@dataclass
class ErrorProfile:
    rule_missing: float = 0.0         # 规则缺失型错误
    concept_confusion: float = 0.0     # 概念混淆型错误
    careless_error: float = 0.0        # 粗心型错误


@dataclass
class StateTransition:
    """V7.1 §5（W6-SM2）：一次五态迁移的可读记录。

    供 PO 与反馈链路解释「为什么认为学生会/不会」。每条记录一个 topic 从
    `from_state` 迁移到 `to_state` 的原因（`reason` 由真实信号生成：掌握度
    方向、记忆留存率方向、at-risk 阈值触发等）。
    """
    topic: str
    from_state: str          # StudentState5.value
    to_state: str            # StudentState5.value
    reason: str              # 人类可读迁移原因（中文）
    at: str                  # 触发时间戳 / today（ISO）

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "from_state": self.from_state,
            "to_state": self.to_state,
            "reason": self.reason,
            "at": self.at,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "StateTransition":
        return cls(
            topic=d.get("topic", ""),
            from_state=d.get("from_state", ""),
            to_state=d.get("to_state", ""),
            reason=d.get("reason", ""),
            at=d.get("at", ""),
        )


def _explain_state_transition(
    topic: str,
    before_state: str,
    after_state: str,
    is_correct: bool,
    mastery_before: float,
    mastery_after: float,
    retr_before: float,
    retr_after: float,
) -> str:
    """生成五态迁移的可读原因（V7.1 §5，W6-SM2）。

    解释「为什么认为学生会/不会」：引用真实信号——掌握度方向（p 已学会）、
    记忆留存率方向（可提取性）、at-risk 阈值触发（记忆维度，与 knowledge 正交）。
    """
    segs: List[str] = []
    segs.append(
        f"作答{'正确' if is_correct else '错误'}，掌握度 {mastery_before:.2f}→{mastery_after:.2f}"
    )
    if retr_after < retr_before:
        segs.append(f"记忆留存率 {retr_before:.2f}→{retr_after:.2f}（下降）")
    elif retr_after > retr_before:
        segs.append(f"记忆留存率 {retr_before:.2f}→{retr_after:.2f}（回升）")

    if after_state == StudentState5.AT_RISK.value:
        segs.append(
            f"留存率低于易遗忘阈值 {RETRIEVAL_RISK_THRESHOLD:.2f}，"
            f"判定「知道但快忘」(at-risk)"
        )
    elif after_state in (StudentState5.MASTERED.value, StudentState5.FLUENT.value):
        segs.append(
            f"掌握度达 {mastery_after:.2f}（≥{STATE_MASTERED_MAX:.2f}），"
            f"判定学生已掌握该考点"
        )
    elif after_state == StudentState5.LEARNING.value:
        segs.append(
            f"掌握度 {mastery_after:.2f} 处于学习中区间 "
            f"[{STATE_NOVICE_MAX:.2f},{STATE_LEARNING_MAX:.2f})"
        )
    elif after_state == StudentState5.NOVICE.value:
        segs.append(f"掌握度 {mastery_after:.2f} 低于 {STATE_NOVICE_MAX:.2f}，判定为初学者水平")

    segs.append(f"状态 {before_state}→{after_state}")
    return "；".join(segs)


class StudentModel:
    """唯一权威学生模型：整合 A 的记忆层 + B 的 6 必保组件。

    构造函数同时兼容两世界：
      * src 世界：user_id=..., knowledge_state=..., attempt_history=...
      * backend. 世界：student_id=..., mastery=dict, errors=dict（legacy 兼容）

    不重写掌握度/遗忘/置信度算法；双写（knowledge_state.mastery 与
    knowledge_mastery）属 TECH-DEBT-MIG02，推迟统一。
    """

    # R2 域扩展：error_id 前缀 -> 域（用于多域掌握度归类；
    # vocab/tense 等由诊断结果自身的 domain 字段直接给出，不在此映射）。
    _DOMAIN_PREFIX_MAP = {
        "READING": "reading",
        "WRITING": "writing",
        "LISTENING": "listening",
    }

    def __init__(
        self,
        user_id: Optional[str] = None,
        student_id: Optional[str] = None,
        *,
        # A 世界（Runtime）输入
        knowledge_state: Optional[Dict[str, Any]] = None,
        cognitive_profile: Optional[Dict[str, Any]] = None,
        error_profile: Optional[Dict[str, Any]] = None,
        behavior: Optional[Dict[str, float]] = None,
        attempt_history: Optional[Any] = None,
        cognitive_history: Optional[Any] = None,
        misconception_memory: Optional[Any] = None,
        learning_memory: Optional[Any] = None,
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None,
        # B 世界（Learning Profile）输入
        mastery: Optional[Dict[str, float]] = None,
        errors: Optional[Dict[str, Dict]] = None,
        knowledge_mastery: Optional[Dict[str, Any]] = None,
        domain_mastery: Optional[Dict[str, Any]] = None,
        error_history: Optional[List[Any]] = None,
        forgetting_curve: Optional[Dict[str, Any]] = None,
        state_transition_log: Optional[List[Any]] = None,  # W6-SM2：五态迁移日志
        confidence: Optional[Any] = None,
        recent_performance: Optional[Any] = None,
    ):
        self.user_id = user_id or student_id or ""
        self.student_id = self.user_id  # 兼容 backend. 世界读 .student_id

        # --- A: knowledge_state ---
        self.knowledge_state: Dict[str, KnowledgeState] = {
            k: (v if isinstance(v, KnowledgeState) else KnowledgeState(**v))
            for k, v in (knowledge_state or {}).items()
        }
        self.cognitive_profile = (
            cognitive_profile
            if isinstance(cognitive_profile, CognitiveProfile)
            else CognitiveProfile(**(cognitive_profile or {}))
        )
        self.error_profile = (
            error_profile
            if isinstance(error_profile, ErrorProfile)
            else ErrorProfile(**(error_profile or {}))
        )
        self.behavior = behavior or {}
        self.attempt_history = (
            attempt_history
            if isinstance(attempt_history, AttemptHistory)
            else AttemptHistory(**(attempt_history or {}))
        )
        self.cognitive_history = (
            cognitive_history
            if isinstance(cognitive_history, CognitiveHistory)
            else CognitiveHistory(**(cognitive_history or {}))
        )
        self.misconception_memory = (
            misconception_memory
            if isinstance(misconception_memory, MisconceptionMemory)
            else MisconceptionMemory(**(misconception_memory or {}))
        )
        self.learning_memory = (
            learning_memory
            if isinstance(learning_memory, LearningMemory)
            else LearningMemory(**(learning_memory or {}))
        )
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()

        # --- B: knowledge_mastery --- (legacy `mastery` 注入)
        self.knowledge_mastery: Dict[str, MasteryPoint] = {
            k: (v if isinstance(v, MasteryPoint) else MasteryPoint.from_dict(v))
            for k, v in (knowledge_mastery or {}).items()
        }
        if mastery and not knowledge_mastery:
            for k, m in mastery.items():
                self.knowledge_mastery[k] = MasteryPoint(
                    mastery=float(m), first_seen=None, last_practiced=None
                )

        # --- R2 多域掌握度（加法字段，向后兼容：只加不删既有字段）---
        # domain ("reading"/"writing"/"listening"/"vocabulary"/"grammar") -> MasteryPoint
        self.domain_mastery: Dict[str, MasteryPoint] = {
            k: (v if isinstance(v, MasteryPoint) else MasteryPoint.from_dict(v))
            for k, v in (domain_mastery or {}).items()
        }

        # --- R1-4 冷启动零配置（附录 D）：新用户（无 error_history / knowledge_mastery /
        #     legacy mastery）直接答题，零配置。所有已知知识点 mastery 置 0.5 中性先验，
        #     evidence 初始为空。既有的（加载/续训）model 不会触发 re-seed。
        if not error_history and not knowledge_mastery and not mastery:
            cold_start.seed_mastery(self)

        # --- B: error_history ---
        self.error_history: List[ErrorEvent] = [
            (e if isinstance(e, ErrorEvent) else ErrorEvent.from_dict(e))
            for e in (error_history or [])
        ]

        # --- B: forgetting_curve ---
        self.forgetting_curve: Dict[str, ForgettingPoint] = {
            k: (v if isinstance(v, ForgettingPoint) else ForgettingPoint.from_dict(v))
            for k, v in (forgetting_curve or {}).items()
        }

        # --- W6-SM2: 五态迁移日志（加法字段，向后兼容：只加不删）---
        self.state_transition_log: List[StateTransition] = [
            (t if isinstance(t, StateTransition) else StateTransition.from_dict(t))
            for t in (state_transition_log or [])
        ]

        # --- B: confidence ---
        self.confidence: ConfidenceState = (
            confidence
            if isinstance(confidence, ConfidenceState)
            else ConfidenceState.from_dict(confidence or {})
        )

        # --- B: recent_performance ---
        self.recent_performance: PerformanceWindow = (
            recent_performance
            if isinstance(recent_performance, PerformanceWindow)
            else PerformanceWindow.from_dict(recent_performance or {})
        )

        # --- B: legacy error stats (learning_loop / policy 兼容) ---
        self._error_stats: Dict[str, ErrorStat] = {
            k: (v if isinstance(v, ErrorStat) else ErrorStat(**v))
            for k, v in (errors or {}).items()
        }

        # transient: 最近一次 attempt 的 domain（供 confidence by_domain）
        self._last_domain: str = ""

    # =====================================================================
    # A 世界：Runtime 写入入口
    # =====================================================================
    def record_attempt(
        self,
        *,
        tp_id: Optional[str],
        question_id: str = "",
        user_input: str = "",
        correct_answer: str = "",
        is_correct: bool,
        error_type: Optional[str],
        primary_bug: Optional[str],
        response_time_ms: int = 0,
        hint_used: bool = False,
        answer_changed: bool = False,
    ) -> None:
        """一次作答后累积三层记忆：滚动日志 / 按 TP 聚合 / 跨 TP 错误模式。

        由 Orchestrator 在回写掌握度时同步调用（A2 核心写入入口）。
        """
        ts = datetime.now().isoformat()

        self.attempt_history.record(AttemptRecord(
            tp_id=tp_id or "",
            question_id=question_id,
            user_input=user_input,
            correct_answer=correct_answer,
            is_correct=is_correct,
            error_type=error_type,
            primary_bug=primary_bug,
            response_time_ms=response_time_ms,
            hint_used=hint_used,
            answer_changed=answer_changed,
            timestamp=ts,
        ))

        if tp_id:
            self.cognitive_history.record(
                tp_id, error_type, primary_bug, is_correct, ts
            )

        if (not is_correct) and primary_bug:
            self.misconception_memory.record(primary_bug, tp_id, ts)

        # —— Phase 1.3.1 Learning Memory Layer（Raw Memory 是唯一事实来源）——
        self.learning_memory.append_event({
            "tp_id": tp_id or "",
            "correct": is_correct,
            "response_time_ms": response_time_ms,
            "bug_id": primary_bug,
            "timestamp": ts,
            "root_cause_tp": None,
        })

        self.updated_at = ts

    def top_issue_description(self) -> Optional[str]:
        """一句话回答：这个学生最主要的问题是什么？"""
        return self.misconception_memory.describe_top_issue()

    # =====================================================================
    # B 世界：Learning Profile 写入入口（learning_loop / policy 依赖）
    # =====================================================================
    @property
    def mastery(self) -> Dict[str, float]:
        """Legacy view: topic -> mastery float（policy 读取）。"""
        return {k: round(v.mastery, 4) for k, v in self.knowledge_mastery.items()}

    @property
    def errors(self) -> Dict[str, ErrorStat]:
        """Legacy view: error_id -> ErrorStat（learning_loop 读取/写入）。"""
        return self._error_stats

    def mastery_of(self, topic: str) -> float:
        mp = self.knowledge_mastery.get(topic)
        if mp is None:
            return DEFAULT_MASTERY
        return mp.mastery

    def error_count(self, error_id: str) -> int:
        return self._error_stats.get(error_id, ErrorStat()).count

    def state_of(self, topic: str, today: Optional[str] = None) -> "StudentState5":
        """五态查询（V7.1 §5）：mastery(knowledge) + retrievability(memory) 共决。

        AT_RISK 由记忆维度（retrievability < 阈值）触发，与其 knowledge 正交 ——
        即「知道但快忘了」。未观测 topic 视为 NOVICE。
        """
        today = today or datetime.now().date().isoformat()
        mp = self.knowledge_mastery.get(topic)
        if mp is None:
            return StudentState5.NOVICE
        fp = self.forgetting_curve.get(topic)
        retr = fp.retrievability(today) if fp else 1.0
        return _bkt_state_of(mp.mastery, retr)

    def five_states(self, today: Optional[str] = None) -> Dict[str, str]:
        """全 topic 五态快照（供反馈链路 / W6-SM2 迁移解释）。"""
        today = today or datetime.now().date().isoformat()
        out: Dict[str, str] = {}
        for topic, mp in self.knowledge_mastery.items():
            fp = self.forgetting_curve.get(topic)
            retr = fp.retrievability(today) if fp else 1.0
            out[topic] = _bkt_state_of(mp.mastery, retr).value
        return out

    def recent_state_transitions(self, n: Optional[int] = None) -> List[StateTransition]:
        """W6-SM2：返回最近 n 条五态迁移记录（默认全部，按发生顺序）。"""
        log = self.state_transition_log
        if n is None:
            return list(log)
        return list(log[-n:])

    def state_transition_explanations(self, n: Optional[int] = None) -> List[Dict[str, Any]]:
        """W6-SM2：迁移原因的可读列表（供 PO / 反馈链路展示「为什么认为学生会/不会」）。"""
        return [t.to_dict() for t in self.recent_state_transitions(n)]

    def _domain_for_mastery(self, d) -> Optional[str]:
        """从诊断结果解析多域掌握度用的域键（优先显式 domain，回退 error_id 前缀）。"""
        dom = getattr(d, "domain", "") or ""
        if dom:
            return dom
        eid = getattr(d, "error_id", None) or None
        if eid and eid.startswith("ERR_"):
            prefix = eid[len("ERR_"):].split("_")[0]
            return self._DOMAIN_PREFIX_MAP.get(prefix)
        return None

    def _topic_of(self, error_id: Optional[str], target: str, domain: str) -> Optional[str]:
        if error_id and error_id != _ERR_UNCLASSIFIED and error_id in ERROR_TOPIC_MAP:
            return ERROR_TOPIC_MAP[error_id]
        if target:
            if target in ERROR_TOPIC_MAP.values():
                return target
            if target in TARGET_TOPIC_MAP:
                return TARGET_TOPIC_MAP[target]
            return target
        if domain:
            return domain
        return None

    def apply_diagnosis(self, d: Any, today: Optional[str] = None) -> StateChange:
        """Fold one DiagnosisResult into the profile（确定性，不写 KG）。"""
        today = today or datetime.now().date().isoformat()
        is_correct = bool(getattr(d, "is_correct", False))
        error_id = getattr(d, "error_id", None)
        domain = getattr(d, "domain", "") or ""
        target = getattr(d, "target", "") or ""
        confidence_in = float(getattr(d, "confidence", 0.0) or 0.0)
        question_id = str(getattr(d, "question_id", "") or "")
        evidence = list(getattr(d, "evidence", []) or [])

        self._last_domain = domain
        topic = self._topic_of(error_id, target, domain)

        mpoint = self.knowledge_mastery.setdefault(
            topic or domain or "unknown", MasteryPoint(first_seen=today)
        )
        fpoint = self.forgetting_curve.setdefault(
            topic or domain or "unknown", ForgettingPoint()
        )

        retr_before = fpoint.retrievability(today)
        mastery_before = mpoint.mastery
        conf_before = self.confidence.overall
        error_appended: Optional[ErrorEvent] = None

        # W6-SM2：状态迁移日志 —— 记录本次诊断前该 topic 的五态（供迁移解释）
        _state_key = topic or domain or "unknown"
        state_before = _bkt_state_of(mastery_before, retr_before)

        # V7.1 §5：掌握度 = p(已学会)，由真 BKT 主更新（替换原自创 EMA±gain/decay）。
        # 记忆/可提取性维度由 forgetting_curve 独立负责（守「Error ≠ Mastery Gap」：
        # 连续错不一定是 mastery 低，可能是 memory/信号维度问题，二者不再耦合到同一字段）。
        mpoint.mastery = bkt_update(mpoint.mastery, is_correct, DEFAULT_BKT)

        if is_correct:
            fpoint.strength = min(
                MAX_STRENGTH, fpoint.strength * STRENGTH_GROWTH + STRENGTH_BASE
            )
            self.recent_performance.push(domain, True)
        else:
            fpoint.strength = max(MIN_STRENGTH, fpoint.strength * STRENGTH_DECAY)
            self.recent_performance.push(domain, False)
            if error_id and error_id != _ERR_UNCLASSIFIED:
                error_appended = ErrorEvent(
                    ts=today,
                    error_id=error_id,
                    domain=domain,
                    target=target,
                    confidence=confidence_in,
                    question_id=question_id,
                    evidence=evidence,
                )
                self.error_history.append(error_appended)
                st = self._error_stats.setdefault(error_id, ErrorStat())
                st.count += 1
                st.last_seen = today

        mpoint.attempts += 1
        if is_correct:
            mpoint.correct += 1
        else:
            mpoint.wrong += 1
        mpoint.last_practiced = today
        if mpoint.first_seen is None:
            mpoint.first_seen = today
        fpoint.last_practiced = today

        # --- W6-SM2：五态迁移日志 — 对比诊断前后状态，有变化则记录可读原因 ---
        mastery_after = mpoint.mastery
        retr_after = fpoint.retrievability(today)
        state_after = _bkt_state_of(mastery_after, retr_after)
        if state_after != state_before:
            self.state_transition_log.append(StateTransition(
                topic=_state_key,
                from_state=state_before.value,
                to_state=state_after.value,
                reason=_explain_state_transition(
                    _state_key, state_before.value, state_after.value,
                    is_correct, mastery_before, mastery_after, retr_before, retr_after,
                ),
                at=today,
            ))
            if len(self.state_transition_log) > MAX_STATE_TRANSITION_LOG:
                self.state_transition_log = self.state_transition_log[-MAX_STATE_TRANSITION_LOG:]

        # --- R2 多域掌握度（同构 BKT 更新；向后兼容，仅替换内部估计器）---
        dom_key = self._domain_for_mastery(d)
        if dom_key:
            dmp = self.domain_mastery.setdefault(dom_key, MasteryPoint(first_seen=today))
            dmp.mastery = bkt_update(dmp.mastery, is_correct, DEFAULT_BKT)
            dmp.attempts += 1
            if is_correct:
                dmp.correct += 1
            else:
                dmp.wrong += 1
            dmp.last_practiced = today
            if dmp.first_seen is None:
                dmp.first_seen = today

        self._recompute_confidence()
        conf_after = self.confidence.overall

        at_risk = retr_before < RETRIEVAL_RISK_THRESHOLD

        return StateChange(
            student_id=self.user_id,
            applied=True,
            topic=topic,
            is_correct=is_correct,
            mastery_before=mastery_before,
            mastery_after=mpoint.mastery,
            forgetting_retrievability=retr_before,
            confidence_before=conf_before,
            confidence_after=conf_after,
            error_appended=error_appended.to_dict() if error_appended else None,
            performance_accuracy=self.recent_performance.accuracy(),
            at_risk=at_risk,
        )

    def _recompute_confidence(self) -> None:
        acc = self.recent_performance.accuracy()
        streak = self.recent_performance.streak()
        overall = CONF_BASE + (acc - 0.5) * CONF_ACC_SCALE + streak * CONF_STREAK_SCALE
        overall = max(CONF_MIN, min(CONF_MAX, overall))
        self.confidence.overall = round(overall, 4)
        if self._last_domain:
            self.confidence.by_domain[self._last_domain] = round(
                self.recent_performance.by_domain(self._last_domain), 4
            )

    def update(self, error_id: str, result: str, today: Optional[str] = None) -> "StudentModel":
        """B-R1 兼容入口：折叠一次 attempt 到状态。"""
        from diagnosis_engine.models import DiagnosisResult

        d = DiagnosisResult(
            error_id=error_id,
            confidence=1.0,
            evidence=[],
            is_correct=(result == "correct"),
            domain=ERROR_TOPIC_MAP.get(error_id, ""),
            target=error_id,
        )
        self.apply_diagnosis(d, today=today)
        return self

    def forgetting_report(self, today: Optional[str] = None) -> List[Dict[str, Any]]:
        today = today or datetime.now().date().isoformat()
        rows = []
        for topic, fp in self.forgetting_curve.items():
            retr = fp.retrievability(today)
            rows.append({
                "topic": topic,
                "strength": round(fp.strength, 4),
                "retrievability": round(retr, 4),
                "at_risk": retr < RETRIEVAL_RISK_THRESHOLD,
            })
        rows.sort(key=lambda r: r["retrievability"])
        return rows

    # =====================================================================
    # 序列化
    # =====================================================================
    def to_dict(self) -> Dict[str, Any]:
        """全量序列化（A + B 双视图），供 repository 持久化与 learning_loop.to_dict 使用。"""
        return {
            "user_id": self.user_id,
            "knowledge_state": {k: asdict(v) for k, v in self.knowledge_state.items()},
            "cognitive_profile": asdict(self.cognitive_profile),
            "error_profile": asdict(self.error_profile),
            "behavior": self.behavior,
            "attempt_history": {
                "records": [asdict(r) for r in self.attempt_history.records],
                "max_len": self.attempt_history.max_len,
            },
            "cognitive_history": {
                "by_tp": {k: asdict(v) for k, v in self.cognitive_history.by_tp.items()}
            },
            "misconception_memory": {
                "by_bug": {k: asdict(v) for k, v in self.misconception_memory.by_bug.items()}
            },
            "learning_memory": {"events": self.learning_memory.events},
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            # B 组件
            "knowledge_mastery": {k: v.to_dict() for k, v in self.knowledge_mastery.items()},
            "domain_mastery": {k: v.to_dict() for k, v in self.domain_mastery.items()},
            "error_history": [e.to_dict() for e in self.error_history],
            "forgetting_curve": {k: v.to_dict() for k, v in self.forgetting_curve.items()},
            "state_transition_log": [t.to_dict() for t in self.state_transition_log],  # W6-SM2
            "confidence": self.confidence.to_dict(),
            "recent_performance": self.recent_performance.to_dict(),
            # legacy 兼容视图
            "errors": {k: v.to_dict() for k, v in self._error_stats.items()},
            "mastery": self.mastery,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "StudentModel":
        knowledge_state = {
            k: KnowledgeState(**v) for k, v in d.get("knowledge_state", {}).items()
        }
        attempt_history = AttemptHistory(
            records=[AttemptRecord(**r) for r in d.get("attempt_history", {}).get("records", [])],
            max_len=d.get("attempt_history", {}).get("max_len", 100),
        )
        cognitive_history = CognitiveHistory(
            by_tp={
                k: TPCognitiveHistory(**v)
                for k, v in d.get("cognitive_history", {}).get("by_tp", {}).items()
            }
        )
        misconception_memory = MisconceptionMemory(
            by_bug={
                k: Misconception(**v)
                for k, v in d.get("misconception_memory", {}).get("by_bug", {}).items()
            }
        )
        learning_memory = LearningMemory(events=d.get("learning_memory", {}).get("events", []))
        return cls(
            user_id=d.get("user_id") or d.get("student_id", ""),
            knowledge_state=knowledge_state,
            cognitive_profile=d.get("cognitive_profile"),
            error_profile=d.get("error_profile"),
            behavior=d.get("behavior", {}),
            attempt_history=attempt_history,
            cognitive_history=cognitive_history,
            misconception_memory=misconception_memory,
            learning_memory=learning_memory,
            created_at=d.get("created_at", ""),
            updated_at=d.get("updated_at", ""),
            knowledge_mastery=d.get("knowledge_mastery"),
            domain_mastery=d.get("domain_mastery"),
            error_history=d.get("error_history"),
            forgetting_curve=d.get("forgetting_curve"),
            state_transition_log=d.get("state_transition_log"),  # W6-SM2
            confidence=d.get("confidence"),
            recent_performance=d.get("recent_performance"),
            errors=d.get("errors"),
        )

    # =====================================================================
    # 跨会话持久化（JSON）
    # ---------------------------------------------------------------------
    # 设计约束（MIG 任务包）：
    #   * 不新增任何模型字段（仅方法层封装）。
    #   * 不改动现有 update / record_attempt 写入入口；单一 sink 仍是
    #     StudentModel.update（run_full_loop 的 Feedback 段经此写入）。
    #   * 复用既有 to_dict / from_dict（已覆盖 A 世界 knowledge_state + 记忆层
    #     与 B 世界 knowledge_mastery / error_history / forgetting_curve /
    #     confidence / recent_performance / errors），保证往返一致、不丢字段。
    #   * 这使 run_full_loop 的 driver 可：model = StudentModel.load(path) 然后用
    #     该 model 构造 session 继续训练（session.save() 持久化回同一 path）。
    # =====================================================================
    def save(self, path: str) -> None:
        """将完整状态写入 JSON 文件（跨会话保存）。

        等价于 StudentRepository.save 的语义，但自包含于模型本身；经由
        to_dict() 序列化，不引入任何额外字段。单一 sink StudentModel.update
        与 record_attempt 入口均不受影响。
        """
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "StudentModel":
        """从 JSON 文件加载（跨会话加载 / 续训）。

        经由 from_dict() 还原，覆盖 A + B 全部组件，error_history / mastery
        与记忆层均不丢。可直接作为 run_full_loop 的 session.model 继续训练。
        """
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def summary(self) -> Dict[str, Any]:
        """Compact snapshot（A + B）。"""
        return {
            "user_id": self.user_id,
            "knowledge_state": {k: asdict(v) for k, v in self.knowledge_state.items()},
            "knowledge_mastery": {k: v.to_dict() for k, v in self.knowledge_mastery.items()},
            "error_history_len": len(self.error_history),
            "forgetting_curve": {k: v.to_dict() for k, v in self.forgetting_curve.items()},
            "confidence": self.confidence.to_dict(),
            "recent_performance": self.recent_performance.to_dict(),
        }


# Backward-compatible alias: 既有 `from student_model.models import StudentProfile` 仍可用。
StudentProfile = StudentModel
