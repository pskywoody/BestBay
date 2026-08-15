from typing import Dict, Optional

from diagnosis_engine.service import DiagnosisService
from diagnosis_engine.models import DiagnosisInput, DiagnosisResult
from diagnosis_engine.mastery_updater import MasteryUpdater
from knowledge_graph.graph import KnowledgeGraph
from student_model.models import KnowledgeState
import dataclasses

from learning_policy.engine import decide_policy
from core.event_bus import EventBus
from core.goal_adapter import select_goal_for, apply_goal_decision
from core.transfer_runtime_adapter import build_transfer_results


class Orchestrator:
    """v4 核心闭环：Question -> Evidence -> Diagnosis -> StudentModel -> Policy -> Response。

    不依赖旧 cascade_processor；旧引擎仅作为 legacy 入口保留。
    """

    def __init__(self, graph: KnowledgeGraph = None, event_bus: EventBus = None):
        self.graph = graph or KnowledgeGraph()
        self.diag = DiagnosisService(graph=self.graph)
        self.updater = MasteryUpdater()
        self.bus = event_bus or EventBus()

    @staticmethod
    def _domain_of(question_type: str):
        """reading_*/writing_*/listening_*/tense_*/vocab_* -> 对应域名。

        tense_/vocab_ 已加入前缀表（Wave 4 Agent 6 路由扩展，仅路由不重写）：
        一旦对应 expert 经 Wave-3 注册表落地，run() 即自动改走 _run_domain；
        尚未注册时 _run_domain 回退到 legacy 闭环，绝不 KeyError。
        """
        qt = (question_type or "").strip().lower()
        for prefix in ("reading_", "writing_", "listening_", "tense_", "vocab_"):
            if qt.startswith(prefix):
                return prefix[:-1]
        return None

    def _run_domain(self, session, question, domain, question_type) -> Dict:
        """域专家调度分支（R2 集成）。

        经 ``DOMAIN_REGISTRY`` 调对应域 ``diagnose`` 产出 ``ERR_<DOMAIN>_*``，
        随后复用既有记忆层 / 策略 / 事件总线闭环（training / feedback 由 backend
        世界经 ``training_runtime`` 接线，此处仅发布裸 TA_* 信号）。

        红线：不平行实现 diagnosis_engine / training_layer（ADR-007）；
        Vocab+Tense 既有路径完全不被改动。

        韧性（Wave 4 Agent 6）：该域尚未经注册表接线时（如 vocab 落地前），
        ``DOMAIN_REGISTRY.get`` 返回 None，直接回退 legacy 闭环，避免 KeyError。
        """
        from domain_experts import DOMAIN_REGISTRY  # 延迟导入：打破 orchestrator ↔ domain_experts ↔ writing_expert 的循环 import（R3-6 服务启动期注册表构建）
        entry = DOMAIN_REGISTRY.get(domain)
        if entry is None:
            return self._run_legacy(session, question)
        student_answer = question.get("user_input", "")
        correct_answer = question.get("correct_answer", "")
        context = question.get("context")
        entry = DOMAIN_REGISTRY[domain]

        # 1) 注册表诊断：纯函数产出 canonical error_id（ERR_<DOMAIN>_*）
        error_id = entry["diagnose"](question_type, student_answer, correct_answer, context)
        is_correct = (
            str(student_answer).strip().lower() == str(correct_answer).strip().lower()
        )

        # 2) 与既有路径同构的 DiagnosisResult，使下游学习层/记忆层/策略完全复用
        if is_correct:
            err_type, strategy, confidence = "correct", "practice_first", 1.0
        else:
            err_type, strategy, confidence = "concept_confusion", "error_contrast", 0.6
        err_meta = entry["error_library"].get(error_id, {})
        result = DiagnosisResult(
            error_id=error_id,
            confidence=confidence,
            error_type=err_type,
            is_correct=is_correct,
            domain=domain,
            target=question_type,
            related_tp_ids=[],
            root_cause_tp=None,
            evidence=[err_meta.get("description", "") or f"域诊断：{error_id}"],
            recommended_strategy=strategy,
            teaching_hint=err_meta.get("remediation", ""),
        )

        # W6-DX1：消费历史 prior_evidence 中的 signal_detection（V7.1 §4.1）。
        # 注册表域（reading/writing/listening/vocab/tense）经专家 diagnose 产出
        # error_id，此处把 product_loop 注入的 prior_evidence 读入诊断 metadata，
        # 与 _run_legacy 路径共用同一消费逻辑（DiagnosisService 复用，不重写诊断）。
        prior_evidence = question.get("prior_evidence")
        if prior_evidence:
            result.consumed_signal_detection = (
                DiagnosisService._consume_prior_signals(prior_evidence, domain))
            if result.consumed_signal_detection and not is_correct:
                # 同域历史信号佐证：置信度轻量上浮（封顶 0.99），真实影响下游打分。
                result.confidence = min(0.99, round(confidence + 0.02 * len(result.consumed_signal_detection), 4))

        # 域题目无 KG tp_id：强制 None，避免污染 knowledge_state（保持 Vocab+Tense 路径纯净）
        tp_id = None

        self.bus.publish("question_answered", question)
        self.bus.publish("diagnosed", result)

        # 记忆层（与既有路径一致；tp_id=None 时仅写记忆层/历史，不写 knowledge_state）
        session.model.record_attempt(
            tp_id=None,
            question_id=question.get("question_id", ""),
            user_input=student_answer,
            correct_answer=correct_answer,
            is_correct=is_correct,
            error_type=err_type,
            primary_bug=result.primary_bug,
            response_time_ms=question.get("response_time_ms", 0),
            hint_used=question.get("hint_used", False),
            answer_changed=question.get("answer_changed", False),
        )

        session.save()
        self.bus.publish("model_updated", session.model)

        # 策略：复用既有 decide_policy（未知 error_id 回退 TA_DIAGNOSTIC，不崩）
        next_action = decide_policy(session.model, None, None, self.graph)

        # [Phase 1 Transfer Runtime Wiring] 运行时注入实时 TransferResult（M4 优先于 KG 兜底）
        transfer_results = build_transfer_results(session.model)
        # W6-CL1：GoalDecision 真正驱动 next_action（flag ON 时）；flag OFF 时
        # goal_decision 为 None，next_action 保持 decide_policy 原样（向后兼容）。
        # 驱动逻辑统一收敛到 core.goal_adapter.apply_goal_decision（单一适配 sink，
        # 不在此平行实现，守 ADR-007/009 冻结边界）。
        goal_decision = select_goal_for(session.model, self.graph, transfer_results)
        goal_decision_dict = dataclasses.asdict(goal_decision) if goal_decision else None
        if goal_decision is not None:
            next_action = apply_goal_decision(goal_decision, next_action)

        # 发布须在 apply_goal_decision 覆盖 next_action 之后，确保事件总线消费者
        # （backend training_runtime）拿到的是 goal-driven 动作，而非 decide_policy 旧值。
        self.bus.publish("policy_decided", next_action)
        # 透传训练信号（裸 TA_*）；backend 世界经 training_runtime 复用既有闭环。
        self.bus.publish("training_ready", next_action["training_action_id"])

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
            "mastery": {},
            "next_action": next_action,
            "goal_decision": goal_decision_dict,
        }

    def run(self, session, question: Dict) -> Dict:
        # ---- R2 域扩展调度接线：reading_*/writing_*/listening_*/tense_*/vocab_* 命名空间
        # 经注册表诊断；尚未注册的域由 _run_domain 内部回退 _run_legacy（绝不 KeyError）。 ----
        # Vocab+Tense（含 tp_id 的既有路径）完全走下方原逻辑，不被改动。
        qt = question.get("question_type", "") or ""
        dom = self._domain_of(qt)
        if dom:
            return self._run_domain(session, question, dom, qt)
        return self._run_legacy(session, question)

    def _run_legacy(self, session, question: Dict) -> Dict:
        """既有 KG 路径闭环（Vocab+Tense 等未注册域），自 run() 抽出，供 _run_domain 回退。

        逻辑与原 run() 完全一致，不改动任何诊断 / 学习层行为（仅结构抽取）。
        """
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
        # W6-DX1：把历史 Evidence（含 signal_detection）经 prior_evidence 注入诊断链。
        result = self.diag.diagnose(
            inp, tp_id=tp_id, mastery_matrix=mastery_matrix, graph=self.graph,
            prior_evidence=question.get("prior_evidence"),
        )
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

        # [Phase 1 Runtime Adapter] 经 feature-flag 接线 CognitiveGoalSelector，
        # 产出 GoalDecision 作为新增可观测字段。flag OFF 时返回 None，
        # 绝不改动既有 next_action / diagnosis / root_cause / mastery 任何字段。
        # [Phase 1 Transfer Runtime Wiring] 运行时注入实时 TransferResult（M4 优先于 KG 兜底）
        transfer_results = build_transfer_results(session.model)
        # W6-CL1：GoalDecision 真正驱动 next_action（flag ON 时）；flag OFF 时
        # goal_decision 为 None，next_action 保持 decide_policy 原样（向后兼容）。
        # 驱动逻辑统一收敛到 core.goal_adapter.apply_goal_decision（单一适配 sink）。
        goal_decision = select_goal_for(session.model, self.graph, transfer_results)
        goal_decision_dict = dataclasses.asdict(goal_decision) if goal_decision else None
        if goal_decision is not None:
            next_action = apply_goal_decision(goal_decision, next_action)

        # 发布须在 apply_goal_decision 覆盖 next_action 之后，确保事件总线消费者
        # （backend training_runtime）拿到的是 goal-driven 动作，而非 decide_policy 旧值。
        self.bus.publish("policy_decided", next_action)
        # [MIG-04] 关闭 RISK-002：经事件总线向 backend 世界暴露训练信号（裸 TA_* 字符串）。
        # 仅透传，src 世界绝不 import backend.training / backend.loop（硬约束 4）。
        self.bus.publish("training_ready", next_action["training_action_id"])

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
            "goal_decision": goal_decision_dict,
        }
