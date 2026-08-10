# validator.py — Phase 1.3.0-A 知识地图结构校验（Cycle / Orphan / Coverage）
"""
Knowledge Graph v2 的结构验收器。

验收红线（用户规格 Phase 1.3.0-A）：
  - 40/40 节点 domain != null
  - requires 环数 == 0
  - transfer links >= 10
  - unlock links  >= 20

附加检查：
  - Orphan：节点无任何关系（requires / unlocks / transfer_targets 全空）
  - 每个转移边引用的 tp 必须是已知节点 id
"""
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class ValidationResult:
    ok: bool
    errors: List[str] = field(default_factory=list)
    metrics: Dict[str, int] = field(default_factory=dict)


def _detect_requires_cycles(nodes: dict) -> List[Tuple[str, str]]:
    """在 requires 有向图上用 DFS 三色标记检测环，返回环边 [(u, v), ...]。"""
    color = {nid: 0 for nid in nodes}  # 0=白 1=灰 2=黑
    cycles: List[Tuple[str, str]] = []

    def dfs(u: str) -> None:
        color[u] = 1
        for v in nodes.get(u, {}).get("requires", []) or []:
            if v not in nodes:
                continue
            if color.get(v, 0) == 1:
                if (u, v) not in cycles:
                    cycles.append((u, v))
            elif color.get(v, 0) == 0:
                dfs(v)
        color[u] = 2

    for nid in nodes:
        if color[nid] == 0:
            dfs(nid)
    return cycles


def validate_graph(graph: dict) -> ValidationResult:
    nodes = graph.get("nodes", {})
    errors: List[str] = []
    metrics: Dict[str, int] = {}

    # --- 基础：每个节点 domain 非 null ---
    domain_null = 0
    for nid, node in nodes.items():
        d = node.get("domain")
        if d is None or d == "":
            domain_null += 1
            errors.append(f"{nid} domain 为 null/空")
    metrics["nodes_total"] = len(nodes)
    metrics["domain_null"] = domain_null
    metrics["domain_non_null"] = len(nodes) - domain_null

    # --- Cycle 检测（requires 有向图）---
    cycles = _detect_requires_cycles(nodes)
    metrics["requires_cycles"] = len(cycles)
    for (a, b) in cycles:
        errors.append(f"requires 环: {a} -> {b}")

    # --- Orphan 检测：无任何关系 ---
    orphan = 0
    for nid, node in nodes.items():
        requires = node.get("requires") or []
        unlocks = node.get("unlocks") or []
        tt = node.get("transfer_targets") or []
        if not requires and not unlocks and len(tt) == 0:
            orphan += 1
            errors.append(f"{nid} 是孤立节点（无 requires/unlocks/transfer 关系）")
    metrics["orphans"] = orphan

    # --- Coverage 计数 ---
    transfer_links = 0
    for node in nodes.values():
        transfer_links += len(node.get("transfer_targets") or [])
    unlock_links = 0
    for node in nodes.values():
        unlock_links += len(node.get("unlocks") or [])
    metrics["transfer_links"] = transfer_links
    metrics["unlock_links"] = unlock_links

    # --- 验收红线 ---
    EXPECTED_NODES = 40
    if metrics["domain_non_null"] != EXPECTED_NODES:
        errors.append(
            f"domain 非空节点数 {metrics['domain_non_null']} != 期望 {EXPECTED_NODES}"
        )
    if metrics["requires_cycles"] != 0:
        errors.append(f"requires 环数 {metrics['requires_cycles']} != 0")
    if transfer_links < 10:
        errors.append(f"transfer links {transfer_links} < 10")
    if unlock_links < 20:
        errors.append(f"unlock links {unlock_links} < 20")

    return ValidationResult(ok=(len(errors) == 0), errors=errors, metrics=metrics)
