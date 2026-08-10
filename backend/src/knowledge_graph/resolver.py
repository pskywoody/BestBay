from typing import Dict, List, Optional
from .graph import KnowledgeGraph

# 前置依赖达标阈值，与 graph.is_prereq_satisfied 保持一致
_SATISFIED_THRESHOLD = 0.6


class DependencyResolver:
    """依赖解析：结合知识图谱与掌握度矩阵，定位「根因」前置知识缺口。"""

    def __init__(self, graph: KnowledgeGraph):
        self.graph = graph

    def missing_prerequisites(self, tp_id: str, mastery_matrix: Dict[str, float]) -> List[str]:
        """返回 tp_id 所有未达标（mastery < 阈值）的直接前置依赖。"""
        return [
            p for p in self.graph.get_prerequisites(tp_id)
            if mastery_matrix.get(p, 0.0) < _SATISFIED_THRESHOLD
        ]

    def resolve_root_cause(self, tp_id: str, mastery_matrix: Dict[str, float]) -> Optional[str]:
        """沿前置链定位根因：返回最深层、掌握度最低的前置 tp_id；无缺口则返回 None。

        关键约束：仅对「已有诊断数据」的前置节点继续向下递归。未评估过的节点
        默认掌握度为 0.0，若把它们当作「真正薄弱」会一路递归到最底层基础节点
        （如 TP001 五大句型），导致任何错误都被误判为根因。只有确实评估过且
        未达标的节点才值得继续深挖，否则停在直接前置（最可执行的修复点）。
        """
        weakest = self.graph.get_weakest_prereq(tp_id, mastery_matrix)
        if weakest is None:
            return None
        # 该前置尚未被诊断过（无数据）→ 不再递归，直接作为根因返回
        if weakest not in mastery_matrix:
            return weakest
        deeper = self.resolve_root_cause(weakest, mastery_matrix)
        return deeper if deeper is not None else weakest

    def is_unlocked(self, tp_id: str, mastery_matrix: Dict[str, float]) -> bool:
        """该知识点所有前置是否均已达标（可解锁学习）。"""
        return self.graph.is_prereq_satisfied(tp_id, mastery_matrix)
