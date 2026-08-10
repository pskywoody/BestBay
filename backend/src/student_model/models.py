from dataclasses import dataclass, field
from typing import Dict, Optional
from datetime import datetime

from .history import AttemptHistory, AttemptRecord
from .cognitive_memory import CognitiveHistory
from .misconception import MisconceptionMemory
# Phase 1.3.1 Learning Memory Layer（Raw Memory 唯一事实来源，绝对导入避免循环）
from core.memory_projection import LearningMemory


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
    concept_confusion: float = 0.0    # 概念混淆型错误
    careless_error: float = 0.0       # 粗心型错误


@dataclass
class StudentModel:
    user_id: str
    knowledge_state: Dict[str, KnowledgeState] = field(default_factory=dict)
    cognitive_profile: CognitiveProfile = field(default_factory=CognitiveProfile)
    error_profile: ErrorProfile = field(default_factory=ErrorProfile)
    behavior: Dict[str, float] = field(default_factory=dict)
    # —— A2: Student Memory Layer ——
    attempt_history: AttemptHistory = field(default_factory=AttemptHistory)
    cognitive_history: CognitiveHistory = field(default_factory=CognitiveHistory)
    misconception_memory: MisconceptionMemory = field(default_factory=MisconceptionMemory)
    # —— Phase 1.3.1 Learning Memory Layer（Raw Memory 唯一事实来源）——
    learning_memory: LearningMemory = field(default_factory=LearningMemory)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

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

        这是 A2 的核心写入入口，由 Orchestrator 在回写掌握度时同步调用。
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
        # 每次作答（无论对错）都追加一笔原始事件；misconception / weakness_ranking
        # 全部由 LearningMemory.analyze() 即时派生，绝不在事实层固化任何推断结果。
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
