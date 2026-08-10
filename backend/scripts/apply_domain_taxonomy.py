# apply_domain_taxonomy.py — Phase 1.3.0-A 知识地图 V2 可复现构建脚本
"""
为 knowledge_graph.json 的全部 40 个 TP 节点补齐/刷新 v2 字段，并做结构升级：

  - domain / sub_domain / skill_type   （来自 domain_taxonomy.SUBDOMAIN_MAP）
  - exam_usage  列表 -> 权重映射 {题型: 权重}
  - requires    从 dependencies.requires 提升（落到节点上）
  - unlocks     requires 的反向边（节点级）
  - transfer_targets  next_skills -> 加权边 [{tp, weight}]

保留原有 name / layer / score_weight / description 等字段不动。
脚本幂等：每次都按规格重算并覆盖这些字段。

用法（必须用托管 Python，且以绝对路径传入）：
  C:/Users/pskyw/.workbuddy/binaries/python/versions/3.13.12/python.exe \
      D:/bestbay/backend/scripts/apply_domain_taxonomy.py

校验：
  - domain.validate_graph_domains（域级）
  - knowledge_graph.validator.validate_graph（结构层：cycle/orphan/coverage）
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(HERE)  # backend/
SRC_DIR = os.path.join(BACKEND_DIR, "src")  # backend/src
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

# 绝对导入风格（src 为包，使用绝对导入）
from knowledge_graph.domain_taxonomy import (
    build_taxonomy_index,
    SKILL_TYPE_BY_DOMAIN,
    EXAM_USAGE_BY_DOMAIN,
    EXAM_USAGE_OVERRIDE,
    exam_usage_to_weights,
    transfer_to_weighted,
)
from knowledge_graph.domain import validate_graph_domains
from knowledge_graph.validator import validate_graph

GRAPH_PATH = os.path.join(BACKEND_DIR, "data", "knowledge_graph.json")
EXPECTED_NODE_COUNT = 40


def build_v2_graph(graph: dict) -> dict:
    """原地给每个节点补齐 v2 字段并返回 graph。

    幂等：所有派生字段都从 dependencies 与分类表重新计算，与历史值无关。
    """
    nodes = graph.setdefault("nodes", {})
    dependencies = graph.get("dependencies", {})
    index = build_taxonomy_index()

    for tp_id, node in nodes.items():
        if tp_id not in index:
            raise ValueError(
                f"{tp_id} 未在 SUBDOMAIN_MAP 中登记，无法分配 domain/sub_domain"
            )
        domain, sub_domain = index[tp_id]
        # domain / sub_domain / skill_type
        node["domain"] = domain
        node["sub_domain"] = sub_domain
        node["skill_type"] = SKILL_TYPE_BY_DOMAIN[domain]
        # exam_usage：列表 -> 权重映射
        sections = EXAM_USAGE_OVERRIDE.get(tp_id, EXAM_USAGE_BY_DOMAIN[domain])
        node["exam_usage"] = exam_usage_to_weights(sections)
        # requires：从 dependencies 提升
        node["requires"] = list(dependencies.get(tp_id, {}).get("requires", []))

    # unlocks：requires 的反向边（先建空壳，再统一推导，避免被上面的循环覆盖）
    unlocks = {tp_id: [] for tp_id in nodes}
    for tp_id, node in nodes.items():
        for req in node.get("requires", []):
            if req in unlocks:
                unlocks[req].append(tp_id)
    for tp_id, node in nodes.items():
        node["unlocks"] = unlocks[tp_id]
        # transfer_targets：next_skills -> 加权边
        next_skills = dependencies.get(tp_id, {}).get("next_skills", [])
        node["transfer_targets"] = transfer_to_weighted(next_skills)
    return graph


def main():
    with open(GRAPH_PATH, "r", encoding="utf-8") as f:
        graph = json.load(f)

    nodes = graph.get("nodes", {})
    if len(nodes) != EXPECTED_NODE_COUNT:
        raise SystemExit(
            f"节点数异常：期望 {EXPECTED_NODE_COUNT}，实际 {len(nodes)}"
        )
    print(f"[load] 加载 knowledge_graph.json：nodes={len(nodes)}")

    graph = build_v2_graph(graph)

    # 域级校验
    dom_errors = validate_graph_domains(graph)
    # 结构层校验
    result = validate_graph(graph)

    if dom_errors:
        print("[validate-domain] 失败：")
        for e in dom_errors:
            print("  -", e)
        raise SystemExit(f"validate_graph_domains 发现 {len(dom_errors)} 个错误，已中止写回")
    if not result.ok:
        print("[validate-graph] 失败：")
        for e in result.errors:
            print("  -", e)
        raise SystemExit(f"validator 发现 {len(result.errors)} 个错误，已中止写回")
    print(f"[validate] 通过：domain=0 错误, graph.ok={result.ok}, metrics={result.metrics}")

    with open(GRAPH_PATH, "w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # 回读校验：确认落盘文件本身通过校验
    with open(GRAPH_PATH, "r", encoding="utf-8") as f:
        reloaded = json.load(f)
    re_errors = validate_graph_domains(reloaded)
    re_result = validate_graph(reloaded)
    if re_errors or not re_result.ok:
        raise SystemExit("落盘文件校验失败")
    print(
        f"[recheck] 落盘文件回读通过：nodes={len(reloaded.get('nodes', {}))}, "
        f"errors={len(re_errors)}"
    )

    from knowledge_graph.domain import domain_distribution
    dist = domain_distribution(reloaded)
    total = sum(dist.values())
    print("[summary] 各 domain 节点计数：")
    for d in ("grammar", "reading", "writing", "vocabulary"):
        print(f"  {d:>10}: {dist.get(d, 0)}")
    print(f"  {'TOTAL':>10}: {total}")
    print(f"[done] 已写回 {GRAPH_PATH}")


if __name__ == "__main__":
    main()
