# upgrade_knowledge_graph_v2.py — Phase 1.3.0-A 一次性升级编排
"""
把 knowledge_graph.json 从「考点依赖表」升级为「Cognitive OS 知识地图」(v2)。

唯一权威副本位于 backend/data/knowledge_graph.json（Phase 1.3.0-A freeze
hardening 后已删除 backend/src/data/ 下的重复副本）。

对唯一副本执行：
  1. seed_missing_dependencies —— 补齐 TP029~TP040 此前缺失的前置依赖边
     （这些节点原只在 nodes 中、未接入 dependencies，属孤立节点；按
      orphan 检测规则「禁止节点无关系」必须接入。每条 requires 指向既有
      核心节点，且均为终结节点的前置，不会成环）。
  2. build_v2_graph  —— 补齐 domain/sub_domain/skill_type、加权 exam_usage、
                        提升 requires、推导 unlocks、加权 transfer_targets。
  3. validator.validate_graph —— 结构验收（cycle/orphan/coverage）。

注意：本脚本不改动 transfer_engine / StudentModel / EventBus / core 目录，
也不扩充节点数量（仍为 40）。

用法：
  C:/Users/pskyw/.workbuddy/binaries/python/versions/3.13.12/python.exe \
      D:/bestbay/backend/scripts/upgrade_knowledge_graph_v2.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(HERE)
SRC_DIR = os.path.join(BACKEND_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import apply_domain_taxonomy as app  # build_v2_graph
from knowledge_graph.validator import validate_graph

# 唯一权威副本（freeze hardening：src/data/ 副本已删除，避免双源漂移）
DATA_PATHS = [
    os.path.join(BACKEND_DIR, "data", "knowledge_graph.json"),
]

# TP029~TP040 此前未接入 dependencies（孤立节点）。补前置依赖使其成为知识地图的一部分。
# 每条 requires 指向既有核心节点，且均为终结节点的前置，不会成环。
SEED_DEPS = {
    "TP029": {"requires": ["TP009"], "next_skills": []},  # 强调句 -> 定语从句
    "TP030": {"requires": ["TP002"], "next_skills": []},  # 倒装句 -> 谓语识别
    "TP031": {"requires": ["TP001"], "next_skills": []},  # 感叹句 -> 五大句型
    "TP032": {"requires": ["TP001"], "next_skills": []},  # 反意疑问 -> 五大句型
    "TP033": {"requires": ["TP001"], "next_skills": []},  # 祈使句 -> 五大句型
    "TP034": {"requires": ["TP005"], "next_skills": []},  # 分词短语 -> 非谓语
    "TP035": {"requires": ["TP005"], "next_skills": []},  # 不定式短语 -> 非谓语
    "TP036": {"requires": ["TP005"], "next_skills": []},  # 动名词短语 -> 非谓语
    "TP037": {"requires": ["TP010"], "next_skills": []},  # 同位语从句 -> 名词性从句
    "TP038": {"requires": ["TP009"], "next_skills": []},  # 非限制性定从 -> 定语从句
    "TP039": {"requires": ["TP010"], "next_skills": []},  # 省略句 -> 名词性从句
    "TP040": {"requires": ["TP009"], "next_skills": []},  # 分隔结构 -> 定语从句
}


def process(path: str) -> bool:
    if not os.path.exists(path):
        print(f"[skip] 不存在：{path}")
        return True
    with open(path, "r", encoding="utf-8") as f:
        graph = json.load(f)

    # (1) 补齐缺失的依赖边（幂等：仅当缺失时添加）
    deps = graph.setdefault("dependencies", {})
    for tp, d in SEED_DEPS.items():
        if tp not in deps:
            deps[tp] = dict(d)

    # (2) v2 字段构建
    graph = app.build_v2_graph(graph)

    # (3) 结构验收
    result = validate_graph(graph)
    ok = result.ok
    with open(path, "w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
        f.write("\n")

    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {path}")
    print(f"        metrics={result.metrics}")
    if not ok:
        for e in result.errors:
            print(f"        - {e}")
    return ok


def main() -> None:
    print("=" * 60)
    print("Phase 1.3.0-A  Knowledge Graph v2 升级")
    print("=" * 60)
    all_ok = True
    for p in DATA_PATHS:
        try:
            ok = process(p)
        except Exception as exc:  # noqa: BLE001
            all_ok = False
            print(f"[ERROR] {p}: {type(exc).__name__}: {exc}")
            continue
        all_ok = all_ok and ok
    print("=" * 60)
    if all_ok:
        print("总判定：PASS —— 两份副本均已升级并通过结构验收")
        sys.exit(0)
    else:
        print("总判定：FAIL —— 见上方错误")
        sys.exit(2)


if __name__ == "__main__":
    main()
