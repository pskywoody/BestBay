from typing import Dict, Optional

from diagnosis_engine.service import DiagnosisService
from diagnosis_engine.models import DiagnosisInput
from diagnosis_engine.mastery_updater import MasteryUpdater
from knowledge_graph.graph import KnowledgeGraph
from student_model.models import KnowledgeState
from learning_policy.engine import decide_policy
from core.event_bus import EventBus


class Orchestrator:
    """v4 核心闭环：Question -> Evidence -> Diagnosis -> StudentModel -> Policy -> Response。

    不依赖旧 cascade_processor；旧引擎仅作为 legacy 入口保留。
    """

    def __init__(self, graph: KnowledgeGraph = None, event_bus: EventBus = None):
        self.graph = graph or KnowledgeGraph()
        self.diag = DiagnosisService(graph=self.graph)
        self.updater = MasteryUpdater()
        self.bus = event_bus or EventBus()

    def run(self, session, question: Dict) -> Dict:
        inp = DiagnosisInput(
            question_id=question.get("question_id", ""),
            user_input=question.get("user_input", ""),
            correct_answer=question.get("correct_answer", ""),
            response_time_ms=question.get("response_time_ms", 0),
            hint_used=question.get("hint_used", False),
            answer_changed=question.get("answer_changed", False),
        )
        tp_id = question.get("tp_id")
        mastery_matrix = {k: v.mastery for k, v in session.model.knowledge_state.items()}

        self.bus.publish("question_answered", question)
        result = self.diag.diagnose(inp, tp_id=tp_id, mastery_matrix=mastery_matrix, graph=self.graph)
        self.bus.publish("diagnosed", result)

        # 学习层：回写 StudentModel 掌握度（三维增量）
        if tp_id:
            st = session.model.knowledge_state.get(tp_id) or KnowledgeState()
            upd = self.updater.update(
                tp_id, st, correct=(result.error_type == "correct"), response_time_ms=inp.response_time_ms
            )
            st.mastery = upd.new_mastery
            st.confidence = max(0.0, min(1.0, st.confidence + upd.confidence_delta))
            st.stability = max(0.0, min(1.0, st.stability + upd.stability_delta))
            st.last_review = upd.updated_at
            st.total_attempts += 1
            if result.error_type == "correct":
                st.correct_count += 1
            if st.avg_response_time_ms == 0:
                st.avg_response_time_ms = float(inp.response_time_ms)
            else:
                st.avg_response_time_ms = (st.avg_response_time_ms + inp.response_time_ms) / 2.0
            session.model.knowledge_state[tp_id] = st

        # 记忆层（A2）：累积滚动日志 / 按 TP 认知历史 / 跨 TP 错误模式记忆
        session.model.record_attempt(
            tp_id=tp_id,
            question_id=question.get("question_id", ""),
            user_input=inp.user_input,
            correct_answer=inp.correct_answer,
            is_correct=(result.error_type == "correct"),
            error_type=result.error_type,
            primary_bug=result.primary_bug,
            response_time_ms=inp.response_time_ms,
            hint_used=inp.hint_used,
            answer_changed=inp.answer_changed,
        )

        session.save()
        self.bus.publish("model_updated", session.model)

        next_action = decide_policy(session.model, tp_id, result.root_cause_tp, self.graph)
        self.bus.publish("policy_decided", next_action)

        return {
            "diagnosis": {
                "primary_bug": result.primary_bug,
                "error_type": result.error_type,
                "confidence": result.confidence,
                "related_tp_ids": result.related_tp_ids,
                "recommended_strategy": result.recommended_strategy,
                "teaching_hint": result.teaching_hint,
            },
            "root_cause": {"tp_id": result.root_cause_tp},
            "mastery": {tp_id: round(st.mastery, 4)} if tp_id else {},
            "next_action": next_action,
        }
