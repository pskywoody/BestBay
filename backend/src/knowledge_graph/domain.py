# domain.py — Phase 1.3.0 域名校验（委托至 domain_taxonomy 的权威分类）
"""
Phase 1.3.0 域级校验。

所有分类常量（ALLOWED_DOMAINS / ALLOWED_SUBDOMAINS / ALLOWED_SKILL_TYPES）
现统一来自 domain_taxonomy（v2 采用 `vocabulary` 作为一级域）。
本模块只保留「逐节点字段/格式校验」职责，结构层校验交由 validator.py。

注意：src 为扁平包、无 __init__.py 时尚不可用相对导入；现包装为包后仍
建议以绝对导入书写，例如 `from knowledge_graph.domain_taxonomy import ...`。
"""
from typing import List

from knowledge_graph.domain_taxonomy import (
    ALLOWED_DOMAINS,
    ALLOWED_SUBDOMAINS,
    ALLOWED_SKILL_TYPES,
    normalize_domain,
)

REQUIRED_FIELDS = ("domain", "sub_domain", "skill_type", "exam_usage", "transfer_targets")


def _transfer_target_ids(node: dict) -> List[str]:
    """兼容两种 transfer_targets 形态：[{tp, weight}] 或 [tp_id,...]。"""
    out: List[str] = []
    for t in node.get("transfer_targets", []) or []:
        if isinstance(t, dict):
            tp = t.get("tp")
            if tp is not None:
                out.append(tp)
        elif isinstance(t, str):
            out.append(t)
    return out


def validate_graph_domains(graph: dict) -> List[str]:
    """返回所有错误字符串列表；空列表表示通过。"""
    errors: List[str] = []
    nodes = graph.get("nodes", {})
    for tp_id, node in nodes.items():
        for f in REQUIRED_FIELDS:
            if f not in node:
                errors.append(f"{tp_id} missing field {f}")
        d = normalize_domain(node.get("domain"))
        if d not in ALLOWED_DOMAINS:
            errors.append(f"{tp_id} invalid domain {d!r}")
        sd = node.get("sub_domain")
        if d in ALLOWED_SUBDOMAINS and sd not in ALLOWED_SUBDOMAINS[d]:
            errors.append(f"{tp_id} invalid sub_domain {sd!r} for domain {d}")
        if node.get("skill_type") not in ALLOWED_SKILL_TYPES:
            errors.append(f"{tp_id} invalid skill_type {node.get('skill_type')!r}")
        for t in _transfer_target_ids(node):
            if t not in nodes:
                errors.append(f"{tp_id} transfer_target {t!r} is not a known node id")
    return errors


def domain_of(graph: dict, tp_id: str):
    return normalize_domain(graph.get("nodes", {}).get(tp_id, {}).get("domain"))


def domain_distribution(graph: dict) -> dict:
    """返回各一级域的节点计数，例如 {'grammar': 25, 'reading': 7, ...}。"""
    nodes = graph.get("nodes", {})
    dist: dict = {d: 0 for d in ALLOWED_DOMAINS}
    for node in nodes.values():
        d = normalize_domain(node.get("domain"))
        if d in dist:
            dist[d] += 1
    return dist
