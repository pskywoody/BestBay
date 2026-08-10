from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional


@dataclass
class StudentEvent:
    """学生行为事件：所有 App（阅读/写作/语法）统一通过事件进入系统，
    不直接修改 profile。"""
    user_id: str
    event: str                       # e.g. QUESTION_FAILED / QUESTION_ANSWERED
    source: str = "unknown"          # e.g. Reading_App / Writing_App / Grammar_App
    tp_id: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict = field(default_factory=dict)


class EventBus:
    """极简事件总线：多 App 架构下行为流的汇聚点。"""

    def __init__(self):
        self._subscribers: List[Callable[[StudentEvent], None]] = []

    def subscribe(self, fn: Callable[[StudentEvent], None]) -> None:
        self._subscribers.append(fn)

    def publish(self, event: StudentEvent) -> None:
        for fn in self._subscribers:
            fn(event)


class StudentEventProcessor:
    """事件路由：Event → Diagnosis → StudentModel → Policy。

    各 App 只负责 publish 事件；本处理器串联诊断服务、持久化画像、
    并（可选）把决策结果以新事件形式再次 publish，供 UI / 调度消费。
    """

    def __init__(self, diagnosis_service, policy_selector, repository, graph, event_bus: Optional[EventBus] = None):
        self.diagnosis = diagnosis_service
        self.policy = policy_selector
        self.repository = repository
        self.graph = graph
        self.event_bus = event_bus
        if event_bus is not None:
            event_bus.subscribe(self.handle)

    def handle(self, event: StudentEvent) -> dict:
        # 防止自引用回环：本处理器自己发布的决策事件(POLICY_DECIDED)不再二次诊断，
        # 否则会 publish→handle→publish…无限递归。
        if event.event == "POLICY_DECIDED":
            return {}

        # 1. 从事件构造诊断入参
        context = {
            "tp_id": event.tp_id,
            "source": event.source,
        }
        answer = event.metadata.get("answer", "")
        correct_answer = event.metadata.get("correct_answer", "")
        response_time_ms = int(event.metadata.get("time", 0) or 0)
        hint_used = bool(event.metadata.get("hint_used", False))
        answer_changed = bool(event.metadata.get("changed_answer", False))

        # 2. 诊断（内部已持久化学员画像）
        result = self.diagnosis.diagnose(
            student_id=event.user_id,
            question=event.metadata.get("question", ""),
            answer=answer,
            correct_answer=correct_answer,
            context=context,
            response_time_ms=response_time_ms,
            hint_used=hint_used,
            answer_changed=answer_changed,
        )

        # 3. 决策事件回灌（可选）
        if self.event_bus is not None:
            self.event_bus.publish(StudentEvent(
                user_id=event.user_id,
                event="POLICY_DECIDED",
                source="ExpertLoop",
                tp_id=result.get("next_action", {}).get("target"),
                metadata={"next_action": result.get("next_action", {})},
            ))

        return result
