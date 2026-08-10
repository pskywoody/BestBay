from typing import Dict, List, Optional

from knowledge_graph.graph import KnowledgeGraph
from knowledge_graph.resolver import DependencyResolver


class LearningPolicySelector:
    """学习策略选择器：把诊断结果转成「下一步学什么、怎么学」。

    决策优先级：
      1. 答错且有根因（root_cause）→ 修主干：target=根因节点, strategy=backbone_repair
      2. 答错无根因           → 针对当前 tp 做对比纠错: strategy=error_contrast
      3. 答对                 → 向下游未掌握节点推进: strategy=advance
    """

    # 阅读/语篇类节点（layer 3 阅读 / layer 6 考试策略中的阅读相关）
    READING_SOURCES = {"TP013", "TP014", "TP015", "TP016", "TP026", "TP027"}

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph
        self.resolver = DependencyResolver(graph)

    def select(
        self,
        tp_id: Optional[str],
        root_cause: Optional[str],
        mastery_matrix: Dict[str, float],
        is_correct: bool,
    ) -> Dict[str, str]:
        # 阅读/语篇类节点失败：规则掌握 ≠ 应用掌握 → 进入阅读实验室
        if not is_correct and tp_id in self.READING_SOURCES:
            return {"target": tp_id, "strategy": "reading_lab"}

        if not is_correct and root_cause:
            strategy = "reading_lab" if root_cause in self.READING_SOURCES else "backbone_repair"
            return {"target": root_cause, "strategy": strategy}

        if not is_correct and tp_id:
            return {"target": tp_id, "strategy": "error_contrast"}

        if is_correct and tp_id:
            nxt = self.graph.get_next_skills(tp_id)
            for n in nxt:
                if mastery_matrix.get(n, 0.0) < 0.6:
                    return {"target": n, "strategy": "advance"}
            if nxt:
                return {"target": nxt[0], "strategy": "consolidate"}
            return {"target": tp_id, "strategy": "consolidate"}

        return {"target": tp_id or "", "strategy": "review"}

    def reachable_downstream(self, tp_id: str) -> List[str]:
        """返回 tp_id 的全部下游节点（含间接），用于「掌握后迁移」目标选择。"""
        seen: List[str] = []
        stack = list(self.graph.get_next_skills(tp_id))
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.append(cur)
            stack.extend(self.graph.get_next_skills(cur))
        return seen
