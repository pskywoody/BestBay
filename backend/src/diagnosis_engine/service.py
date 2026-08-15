"""diagnosis_engine.service — MIG-01 合并后的认知诊断服务主入口。

流程：evidence/rule_engine -> v3.1 error_id -> root_cause(依赖图谱) -> DiagnosisResult。

MIG-01 变更要点：
  * 规则判定改为 ``rule_engine.RuleEngine``（移植自 A-R2 ``backend/diagnosis/rules/*`` +
    ``data/kg/error_patterns.json``），产出的 **v3.1 canonical error_id** 直接承载到
    ``DiagnosisResult.error_id``（= 兼容别名 ``primary_bug``）。**不再**使用 legacy
    ``bug_matcher``（bug_library.json 的 bug_id 空间）作为首要错误标识 —— 消除双 error_id 空间。
  * 保留权威能力：``root_cause_tp``（DependencyResolver 沿 KG 前置链）、``recommended_strategy``、
    ``evidence``、``teaching_hint``、``related_tp_ids``、``confidence``、``error_type``
    （由 orchestrator 消费驱动 mastery / policy）。
  * 掌握度三维增量由 Orchestrator 在学习层统一回写 StudentModel，本服务不持有状态。

契约冻结：``core/orchestrator`` 对 ``diagnose(...)`` 的调用签名与 ``result.primary_bug`` 等
读取方式保持不变（本文件未改其调用方式，仅切换 error_id 语义）。
"""
from typing import Any, Dict, List, Optional

from .models import DiagnosisInput, DiagnosisResult
from .rule_engine import RuleEngine, ERR_UNCLASSIFIED
from .mastery_updater import MasteryUpdater
from .target_resolver import target_of, fallback_error_id

_STRATEGY_BY_ERROR = {
    "rule_missing": "rule_first",
    "concept_confusion": "error_contrast",
    "careless_error": "practice_first",
}


class DiagnosisService:
    """认知诊断服务主入口（MIG-01 合并后）。"""

    def __init__(self, graph=None):
        self.rule_engine = RuleEngine()
        self.mastery_updater = MasteryUpdater()
        self.graph = graph

    def _infer_error_type(self, inp: DiagnosisInput) -> Optional[str]:
        """从原始作答启发式推断错误类型（占位分类器，保留自合并前）。

        注意：这只决定 ``error_type``（驱动 mastery / policy），不决定 error_id。
        error_id 由 rule_engine 基于答案形态 + target 确定性判定。
        """
        answer = inp.effective_answer().strip().lower()
        correct = inp.correct_answer.strip().lower()
        if answer == correct:
            return None
        if inp.answer_changed:
            return "concept_confusion"
        if inp.hint_used:
            return "rule_missing"
        return "careless_error"

    def diagnose(
        self,
        inp: DiagnosisInput,
        tp_id: Optional[str] = None,
        mastery_matrix: Optional[Dict[str, float]] = None,
        graph=None,
        domain: Optional[str] = None,
        target: Optional[str] = None,
        prior_evidence: Optional[list] = None,
    ) -> DiagnosisResult:
        graph = graph or self.graph
        answer = inp.effective_answer()
        correct = inp.correct_answer

        is_correct = (answer.strip().lower() == correct.strip().lower())
        error_type = self._infer_error_type(inp)

        # --- domain / target 解析（Runtime 仅有 tp_id；learning_loop 直传 domain/target） ---
        dom = (
            domain
            or inp.effective_domain()
            or (graph.get_domain(tp_id) if (graph is not None and tp_id) else None)
        )
        tgt = (
            target
            or inp.effective_target()
            or (target_of(tp_id, graph)[1] if tp_id else None)
        )

        # --- 规则引擎判定 v3.1 error_id ---
        error_id: Optional[str] = None
        confidence = 0.0
        evidence: list = []
        teaching_hint = ""
        related_tp_ids: list = []

        if is_correct:
            error_id = None
            confidence = 1.0
            evidence = ["作答正确，无误判"]
        elif dom and tgt:
            re = self.rule_engine.diagnose(
                domain=dom, target=tgt,
                student_answer=answer, correct_answer=correct,
            )
            error_id = re.error_id
            confidence = re.confidence
            evidence = re.evidence
            teaching_hint = re.teaching_hint
            related_tp_ids = re.related_tp_ids
        elif tp_id:
            # 细粒度 target 无法解析：按 subdomain 兜底（仍是 v3.1 命名空间）
            fid = fallback_error_id(tp_id, graph)
            error_id = fid or ERR_UNCLASSIFIED
            confidence = 0.4
            evidence = [f"未命中细粒度规则；按知识点 {tp_id} 分类兜底：{error_id}"]
        else:
            error_id = ERR_UNCLASSIFIED
            confidence = 0.4
            evidence = ["未归类的错误（无匹配规则，且无 tp_id/domain/target）"]

        # --- 根因：沿知识图谱前置链递归到最弱缺口 ---
        root_cause_tp: Optional[str] = None
        if graph is not None and tp_id:
            from knowledge_graph.resolver import DependencyResolver
            resolver = DependencyResolver(graph)
            root_cause_tp = resolver.resolve_root_cause(tp_id, mastery_matrix or {})

        recommended_strategy = (
            _STRATEGY_BY_ERROR.get(error_type, "error_contrast") if error_type else "practice_first"
        )

        # --- W6-DX1：消费历史 prior_evidence 中的 signal_detection（V7.1 §4.1） ---
        # product_loop 在下一题诊断前把历史 Evidence（含 signal_detection）注入
        # question["prior_evidence"]；此处读取并：
        #   (a) 同域信号 → 置信度轻量校准（corroboration bump，真实影响打分），
        #   (b) 全部读入 diagnosed metadata（consumed_signal_detection），可观测。
        consumed_signal = self._consume_prior_signals(prior_evidence, dom)
        if consumed_signal and confidence and confidence < 1.0:
            # 同域历史信号佐证当前诊断：置信度上浮（封顶 0.99），真实影响下游路由/打分。
            confidence = min(0.99, round(confidence + 0.02 * len(consumed_signal), 4))

        return DiagnosisResult(
            error_id=error_id,
            confidence=confidence,
            error_type=error_type or "correct",
            is_correct=is_correct,
            domain=dom or "",
            target=tgt or "",
            related_tp_ids=related_tp_ids,
            root_cause_tp=root_cause_tp,
            evidence=evidence,
            recommended_strategy=recommended_strategy,
            teaching_hint=teaching_hint,
            consumed_signal_detection=consumed_signal,
        )

    @staticmethod
    def _consume_prior_signals(prior_evidence: Optional[list],
                               domain: Optional[str]) -> List[Dict[str, Any]]:
        """从 prior_evidence 抽取 signal_detection 并仅保留与当前域相关的（同域佐证）。

        返回被实际消费的 signal_detection dict 列表（可观测、可审计）。
        """
        # 域别名归一（KG 用 vocabulary/grammar…，product_loop 用 vocab/tense…）。
        _DOMAIN_ALIAS = {"vocabulary": "vocab", "grammar": "grammar"}
        canon = lambda d: _DOMAIN_ALIAS.get((d or "").lower(), (d or "").lower())

        consumed: List[Dict[str, Any]] = []
        if not prior_evidence or not domain:
            return consumed
        cur = canon(domain)
        for ev in prior_evidence:
            if not isinstance(ev, dict):
                continue
            sd = ev.get("signal_detection")
            if not isinstance(sd, dict):
                continue
            sd_domain = sd.get("domain")
            signals = sd.get("signals") or []
            if sd_domain and canon(sd_domain) == cur and signals:
                consumed.append(sd)
        return consumed
