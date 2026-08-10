"""knowledge_graph —— Cognitive OS 知识地图（Layer 0-6）、依赖解析与结构校验。"""

from knowledge_graph.graph import KnowledgeGraph
from knowledge_graph.resolver import DependencyResolver
from knowledge_graph.schema import Node, parse_node, to_dict
from knowledge_graph.validator import validate_graph, ValidationResult
from knowledge_graph.domain_taxonomy import (
    ALLOWED_DOMAINS,
    ALLOWED_SUBDOMAINS,
    ALLOWED_SKILL_TYPES,
    DOMAIN_ALIASES,
    normalize_domain,
    get_taxonomy_tree,
)

__all__ = [
    "KnowledgeGraph",
    "DependencyResolver",
    "Node",
    "parse_node",
    "to_dict",
    "validate_graph",
    "ValidationResult",
    "ALLOWED_DOMAINS",
    "ALLOWED_SUBDOMAINS",
    "ALLOWED_SKILL_TYPES",
    "DOMAIN_ALIASES",
    "normalize_domain",
    "get_taxonomy_tree",
]
