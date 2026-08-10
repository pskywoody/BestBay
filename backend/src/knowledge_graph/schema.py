# schema.py — Phase 1.3.0-A Knowledge Graph v2 节点模型
"""
Node 是 Cognitive OS 知识地图的最小语义单元。

字段（与用户规格一致）：
  id, name, domain, sub_domain, skill_type, layer,
  requires[], unlocks[], exam_usage{section:weight}, transfer_targets[{tp,weight}]

score_weight / description 为历史字段，升级时原样保留（extra 兜底）。
"""
from dataclasses import dataclass, field
from typing import Dict, List

from knowledge_graph.domain_taxonomy import (
    ALLOWED_DOMAINS,
    ALLOWED_SUBDOMAINS,
    ALLOWED_SKILL_TYPES,
    normalize_domain,
)

_KNOWN_KEYS = {
    "id", "name", "domain", "sub_domain", "skill_type", "layer",
    "requires", "unlocks", "exam_usage", "transfer_targets",
    "score_weight", "description",
}


@dataclass
class Node:
    id: str
    name: str
    domain: str
    sub_domain: str
    skill_type: str
    layer: int
    requires: List[str] = field(default_factory=list)
    unlocks: List[str] = field(default_factory=list)
    exam_usage: Dict[str, float] = field(default_factory=dict)
    transfer_targets: List[dict] = field(default_factory=list)
    score_weight: float = 0.0
    description: str = ""
    # 兜底：保留任何未列在 KNOWN_KEYS 中的原始字段
    extra: Dict = field(default_factory=dict)

    def validated(self) -> List[str]:
        errors: List[str] = []
        if self.domain not in ALLOWED_DOMAINS:
            errors.append(f"{self.id} invalid domain {self.domain!r}")
        if self.domain in ALLOWED_SUBDOMAINS and \
                self.sub_domain not in ALLOWED_SUBDOMAINS[self.domain]:
            errors.append(
                f"{self.id} invalid sub_domain {self.sub_domain!r} for {self.domain}"
            )
        if self.skill_type not in ALLOWED_SKILL_TYPES:
            errors.append(f"{self.id} invalid skill_type {self.skill_type!r}")
        return errors


def parse_node(node_id: str, raw: dict) -> Node:
    """从原始节点 dict 解析为 Node；对可选字段做容错，未知字段进 extra。"""
    extra = {k: v for k, v in raw.items() if k not in _KNOWN_KEYS}
    requires = raw.get("requires") or []
    unlocks = raw.get("unlocks") or []
    exam_usage = raw.get("exam_usage")
    transfer_targets = raw.get("transfer_targets") or []
    return Node(
        id=node_id,
        name=raw.get("name", ""),
        domain=normalize_domain(raw.get("domain", "")),
        sub_domain=raw.get("sub_domain", ""),
        skill_type=raw.get("skill_type", ""),
        layer=raw.get("layer", 0),
        requires=list(requires),
        unlocks=list(unlocks),
        exam_usage=dict(exam_usage) if isinstance(exam_usage, dict) else {},
        transfer_targets=list(transfer_targets),
        score_weight=raw.get("score_weight", 0.0),
        description=raw.get("description", ""),
        extra=extra,
    )


def to_dict(node: Node) -> dict:
    """还原为可被 json 序列化的节点 dict（含 extra 原始字段）。"""
    out: Dict = dict(node.extra)
    out.update({
        "name": node.name,
        "layer": node.layer,
        "domain": node.domain,
        "sub_domain": node.sub_domain,
        "skill_type": node.skill_type,
        "requires": list(node.requires),
        "unlocks": list(node.unlocks),
        "exam_usage": dict(node.exam_usage),
        "transfer_targets": list(node.transfer_targets),
        "score_weight": node.score_weight,
        "description": node.description,
    })
    return out
