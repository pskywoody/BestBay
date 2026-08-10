import json
import os
from typing import Dict, List, Optional, Set

from knowledge_graph.domain_taxonomy import normalize_domain

# graph.py 位于 backend/src/knowledge_graph/，向上三级得到 backend/，
# 再拼接 data/ 目录，使默认路径在任何 cwd 下都能命中 backend/data/knowledge_graph.json
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(_HERE))
_DEFAULT_GRAPH_PATH = os.path.join(_BACKEND_DIR, "data", "knowledge_graph.json")
# 与图谱同目录的溯源元数据（AI 生成边的 provenance），见 B3.1b。
_META_PATH = os.path.join(_BACKEND_DIR, "data", "knowledge_graph_meta.json")


class KnowledgeGraph:
    def __init__(self, graph_path: str = _DEFAULT_GRAPH_PATH):
        with open(graph_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.version = data.get('version', "1.0")
        self.nodes = data.get('nodes', {})
        self.dependencies = data.get('dependencies', {})
        self.layers = data.get('layers', {})

    def get_node(self, tp_id: str) -> Optional[dict]:
        return self.nodes.get(tp_id)

    def get_prerequisites(self, tp_id: str) -> List[str]:
        """获取前置依赖（必须先掌握）"""
        return self.dependencies.get(tp_id, {}).get('requires', [])

    def get_next_skills(self, tp_id: str) -> List[str]:
        """获取后置技能（掌握后可解锁）"""
        return self.dependencies.get(tp_id, {}).get('next_skills', [])

    def get_all_prereqs_chain(self, tp_id: str) -> List[str]:
        """递归获取完整前置依赖链"""
        visited = set()
        result = []

        def dfs(current: str):
            visited.add(current)
            for prereq in self.get_prerequisites(current):
                if prereq not in visited:
                    result.append(prereq)
                    dfs(prereq)

        dfs(tp_id)
        return result

    def is_prereq_satisfied(self, tp_id: str, mastery_matrix: Dict[str, float]) -> bool:
        """检查所有前置依赖是否达标（mastery >= 0.6）"""
        for prereq in self.get_prerequisites(tp_id):
            if mastery_matrix.get(prereq, 0.0) < 0.6:
                return False
        return True

    def get_weakest_prereq(self, tp_id: str, mastery_matrix: Dict[str, float]) -> Optional[str]:
        """返回未达标前置依赖中掌握度最低的一个"""
        weakest = None
        lowest = 1.0
        for prereq in self.get_prerequisites(tp_id):
            mastery = mastery_matrix.get(prereq, 0.0)
            if mastery < 0.6 and mastery < lowest:
                lowest = mastery
                weakest = prereq
        return weakest

    # ------------------------------------------------------------------
    # Phase 1.3.0-A：v2 语义 API（Cognitive OS 知识地图）
    # ------------------------------------------------------------------
    def get_domain(self, tp_id: str):
        """返回节点的 domain（一级域），未知节点返回 None。

        经过 normalize_domain() 处理，遗留的 "lexical" 会归一化为 "vocabulary"。
        """
        node = self.nodes.get(tp_id)
        return normalize_domain(node.get("domain")) if node else None

    def get_exam_weight(self, tp_id: str) -> Dict[str, float]:
        """返回节点的 exam_usage 权重映射 {题型: 权重}；缺失返回 {}。"""
        node = self.nodes.get(tp_id)
        eu = node.get("exam_usage", {}) if node else {}
        return eu if isinstance(eu, dict) else {}

    def get_transfer_targets(self, tp_id: str) -> List[dict]:
        """返回节点的加权迁移边列表 [{tp, weight}]；缺失返回 []。"""
        node = self.nodes.get(tp_id)
        tt = node.get("transfer_targets", []) if node else []
        return tt if isinstance(tt, list) else []

    def get_unlocks(self, tp_id: str) -> List[str]:
        """返回节点可解锁的下游 tp 列表（requires 的反向边）；缺失返回 []。"""
        node = self.nodes.get(tp_id)
        ul = node.get("unlocks", []) if node else []
        return ul if isinstance(ul, list) else []

    def get_generated_edges(self) -> List[dict]:
        """返回 AI 生成的「溯源边」列表（来自 knowledge_graph_meta.json）。

        Phase 1.3.0-A 升级时为消除孤立节点（TP029~TP040）而播种的 requires 边，
        并非来自人类专家知识图谱；此处记录其 provenance，供后续 Goal Engine 的
        ROI 计算区分「专家知识」与「AI 生成」，避免把 AI 边误当专家事实。

        文件缺失或损坏时返回 []（不影响主流程）。
        """
        if not os.path.exists(_META_PATH):
            return []
        try:
            with open(_META_PATH, "r", encoding="utf-8") as f:
                meta = json.load(f)
            return list(meta.get("generated_edges", []))
        except (json.JSONDecodeError, OSError):
            return []

    def validate(self):
        """对当前图谱做结构验收，返回 (ok: bool, errors: list, metrics: dict)。

        委托 knowledge_graph.validator.validate_graph 实现。
        """
        from knowledge_graph.validator import validate_graph
        raw = {
            "version": self.version,
            "layers": self.layers,
            "nodes": self.nodes,
            "dependencies": self.dependencies,
        }
        result = validate_graph(raw)
        return result.ok, result.errors, result.metrics
