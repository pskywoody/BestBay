from core.orchestrator import Orchestrator
from core.session import Session
from core.event_bus import EventBus
from knowledge_graph.graph import KnowledgeGraph
from student_model.repository import StudentRepository


class Runtime:
    """每请求执行器：编排一次完整诊断 — 学习 — 决策闭环。

    - 不依赖旧 cascade_processor；
    - 旧入口 /api/v1/engine/judge 仍保留为 legacy，可随时被本 Runtime 替换。
    """

    def __init__(self, graph=None, event_bus=None, repository=None):
        self.graph = graph or KnowledgeGraph()
        self.bus = event_bus or EventBus()
        self.repository = repository or StudentRepository()
        self.orchestrator = Orchestrator(graph=self.graph, event_bus=self.bus)

    def process(self, user_id: str, question: dict) -> dict:
        session = Session(user_id, self.repository)
        return self.orchestrator.run(session, question)

    def summarize(self, user_id: str) -> dict:
        """回答：这个学生最主要的问题是什么？"""
        session = Session(user_id, self.repository)
        m = session.model
        top = m.misconception_memory.top_issue()
        lm = m.learning_memory.analyze()
        ranking = lm.get("weakness_ranking", [])
        return {
            "user_id": user_id,
            "total_attempts": m.attempt_history.total(),
            "wrong_count": m.attempt_history.wrong_count(),
            "tp_count": len(m.knowledge_state),
            "top_issue": m.top_issue_description(),
            "top_issue_bug": top.bug_id if top else None,
            "top_issue_confidence": round(top.confidence, 3) if top else None,
            "root_cause_tp": (ranking[0]["tp_id"] if ranking else None),
            "weakness_ranking": ranking,
            "misconceptions": [
                {
                    "bug_id": b.bug_id,
                    "name": b.name,
                    "frequency": b.frequency,
                    "confidence": round(b.confidence, 3),
                    "tp_ids": list(b.tp_ids),
                }
                for b in sorted(
                    m.misconception_memory.by_bug.values(),
                    key=lambda x: -x.frequency,
                )
            ],
        }
