from typing import Dict, Optional

from .models import DiagnosisInput, DiagnosisResult
from .evidence import EvidenceExtractor
from .bug_matcher import BugMatcher
from .mastery_updater import MasteryUpdater
from student_model.models import KnowledgeState

_STRATEGY_BY_ERROR = {
    "rule_missing": "rule_first",
    "concept_confusion": "error_contrast",
    "careless_error": "practice_first",
}


class DiagnosisService:
    """认知诊断服务主入口（Phase 1.2 已接通）。

    流程：evidence -> bug_matcher -> root_cause(依赖图谱) -> DiagnosisResult。
    掌握度三维增量由 Orchestrator 在学习层统一回写 StudentModel，本服务不持有状态。
    """

    def __init__(self, graph=None):
        self.evidence = EvidenceExtractor()
        self.bug_matcher = BugMatcher()
        self.mastery_updater = MasteryUpdater()
        self.graph = graph

    def _infer_error_type(self, inp: DiagnosisInput) -> Optional[str]:
        """从原始作答启发式推断错误类型（Phase 1.2 占位分类器）。

        TODO Phase 1.5: 接真实分类信号（S-Parser 句法证据 / 标注语料）替换此启发式，
        否则“错误归因准确率 >85%”无法成立。
        """
        if inp.user_input.strip().lower() == inp.correct_answer.strip().lower():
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
    ) -> DiagnosisResult:
        graph = graph or self.graph
        error_type = self._infer_error_type(inp)
        bug = self.bug_matcher.match(tp_id=tp_id, error_type=error_type) if error_type else None
        primary_bug = bug["bug_id"] if bug else None
        confidence = 0.7 if bug else 0.4
        related_tp_ids = bug.get("tp_ids", []) if bug else []

        # 根因：沿知识图谱前置链递归到最弱缺口
        root_cause_tp = None
        if graph is not None and tp_id:
            from knowledge_graph.resolver import DependencyResolver
            resolver = DependencyResolver(graph)
            root_cause_tp = resolver.resolve_root_cause(tp_id, mastery_matrix or {})

        recommended_strategy = (
            _STRATEGY_BY_ERROR.get(error_type, "error_contrast") if error_type else "practice_first"
        )
        return DiagnosisResult(
            primary_bug=primary_bug,
            confidence=confidence,
            error_type=error_type or "correct",
            related_tp_ids=related_tp_ids,
            root_cause_tp=root_cause_tp,
            evidence=self.evidence.extract_from_input(inp),
            recommended_strategy=recommended_strategy,
            teaching_hint=bug.get("teaching_hint", "") if bug else "",
        )
