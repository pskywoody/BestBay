# qa_verify_phase130.py — QA 独立验收脚本（不依赖工程师结论）
# 用托管 Python 运行；对 knowledge_graph.json 做 7 项独立核查（v2 形态）。
import json
import os
import subprocess
import sys

BACKEND_DIR = "D:/bestbay/backend"
SRC_DIR = os.path.join(BACKEND_DIR, "src")
DATA_PATH = os.path.join(BACKEND_DIR, "data", "knowledge_graph.json")
APPLY_SCRIPT = os.path.join(BACKEND_DIR, "scripts", "apply_domain_taxonomy.py")
PY = r"C:/Users/pskyw/.workbuddy/binaries/python/versions/3.13.12/python.exe"

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from knowledge_graph.validator import validate_graph

# ---- QA 独立白名单（不引用 domain_taxonomy 的常量，避免被其实现带偏）----
# v2：一级域已是 vocabulary（Phase 1.3.0-A 规格指定）
ALLOWED_DOMAINS = {"grammar", "reading", "writing", "vocabulary"}
ALLOWED_SUBDOMAINS = {
    "grammar": {"verb_system", "clause", "agreement", "tense", "sentence_pattern"},
    "reading": {"sentence_parsing", "inference", "attitude", "structure"},
    "writing": {"sentence_upgrade", "coherence", "argument", "expression"},
    "vocabulary": {"meaning", "collocation", "word_family"},
}
ALLOWED_SKILL_TYPES = {"recognition", "application", "production"}
REQUIRED_FIELDS = ("domain", "sub_domain", "skill_type", "exam_usage", "transfer_targets")

# 期望 domain 计数
EXPECTED_DIST = {"grammar": 25, "reading": 7, "writing": 4, "vocabulary": 4}
EXPECTED_NODES = 40

problems = []  # 收集所有违例


def load_graph():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def transfer_target_ids(node):
    """兼容 [{tp,weight}] 与 [tp_id] 两种形态，返回 tp id 列表。"""
    out = []
    for t in node.get("transfer_targets", []) or []:
        if isinstance(t, dict):
            tp = t.get("tp")
            if tp is not None:
                out.append(tp)
        elif isinstance(t, str):
            out.append(t)
    return out


print("=" * 60)
print("QA 独立验收：Phase 1.3.0-A Knowledge Graph v2")
print("=" * 60)

# ---------------------------------------------------------------
# 步骤 1 + 2：独立加载 + 逐节点字段校验
# ---------------------------------------------------------------
graph = load_graph()
nodes = graph.get("nodes", {})
print(f"\n[1] 节点数加载：实际 {len(nodes)} / 期望 {EXPECTED_NODES}")
if len(nodes) != EXPECTED_NODES:
    problems.append(f"节点数不符：实际 {len(nodes)}，期望 {EXPECTED_NODES}")

print(f"\n[2] 逐节点字段校验（{len(nodes)} 个节点）")
for tp_id, node in nodes.items():
    # 2a 缺字段
    missing = [f for f in REQUIRED_FIELDS if f not in node]
    for f in missing:
        problems.append(f"{tp_id} 缺少字段 {f}")
    # 2b domain
    d = node.get("domain")
    if d not in ALLOWED_DOMAINS:
        problems.append(f"{tp_id} domain 非法：{d!r}（不在白名单）")
    # 2c sub_domain
    sd = node.get("sub_domain")
    if d in ALLOWED_SUBDOMAINS and sd not in ALLOWED_SUBDOMAINS[d]:
        problems.append(f"{tp_id} sub_domain 非法：{sd!r}（domain={d} 的合法二级域为 {sorted(ALLOWED_SUBDOMAINS[d])}）")
    elif d not in ALLOWED_SUBDOMAINS:
        problems.append(f"{tp_id} sub_domain 无法校验（domain={d!r} 无二级域白名单）")
    # 2d skill_type
    st = node.get("skill_type")
    if st not in ALLOWED_SKILL_TYPES:
        problems.append(f"{tp_id} skill_type 非法：{st!r}（不在白名单）")
    # 2e exam_usage：v2 为「非空权重映射」{题型: 0~1 float}
    eu = node.get("exam_usage")
    if not isinstance(eu, dict) or len(eu) == 0:
        problems.append(f"{tp_id} exam_usage 非法：应为非空权重映射，实际 {eu!r}")
    else:
        for k, v in eu.items():
            if not isinstance(k, str) or not isinstance(v, (int, float)):
                problems.append(f"{tp_id} exam_usage[{k!r}] 非法：应为 str->float，实际 {v!r}")
    # 2f transfer_targets：v2 为 [{tp, weight}]，tp 须为已知节点
    tt = node.get("transfer_targets")
    if not isinstance(tt, list):
        problems.append(f"{tp_id} transfer_targets 非法：应为数组，实际 {tt!r}")
    else:
        for t in tt:
            if not isinstance(t, dict) or "tp" not in t:
                problems.append(f"{tp_id} transfer_targets 元素非法（应为 {{tp,weight}}）：{t!r}")
                continue
            if t["tp"] not in nodes:
                problems.append(f"{tp_id} transfer_targets 含未知节点 {t['tp']!r}（非 40 节点之一）")

# ---------------------------------------------------------------
# 步骤 3：用 domain.validate_graph_domains 校验真实文件
# ---------------------------------------------------------------
from knowledge_graph.domain import validate_graph_domains, domain_distribution

mod_errors = validate_graph_domains(graph)
print(f"\n[3] domain.validate_graph_domains(graph) 返回错误数：{len(mod_errors)}")
for e in mod_errors:
    print("    -", e)

# ---------------------------------------------------------------
# 步骤 4：transfer_targets 一致性（tp 集合 == dependencies.next_skills 集合）
# ---------------------------------------------------------------
deps = graph.get("dependencies", {})
print(f"\n[4] transfer_targets 与 dependencies.next_skills 一致性校验")
for tp_id, node in nodes.items():
    actual = set(transfer_target_ids(node))
    expected = set(deps.get(tp_id, {}).get("next_skills", []))
    if actual != expected:
        problems.append(
            f"{tp_id} transfer_targets 不一致：实际 {sorted(actual)}，期望(来自 next_skills) {sorted(expected)}"
        )

# ---------------------------------------------------------------
# 步骤 5：回归 — 既有加载器实例化不报错
# ---------------------------------------------------------------
print(f"\n[5] 回归：import knowledge_graph.graph 并实例化 KnowledgeGraph()")
regression_ok = True
try:
    from knowledge_graph.graph import KnowledgeGraph
    kg = KnowledgeGraph()
    _ = (kg.nodes, kg.dependencies, kg.layers)
    print(f"    KnowledgeGraph() 实例化成功：nodes={len(kg.nodes)}")
except Exception as exc:  # noqa: BLE001
    regression_ok = False
    problems.append(f"既有加载器回归失败：{type(exc).__name__}: {exc}")
if not regression_ok:
    print("    ❌ KnowledgeGraph() 抛异常（见问题列表）")

# ---------------------------------------------------------------
# 步骤 7：domain 计数
# ---------------------------------------------------------------
dist = domain_distribution(graph)
print(f"\n[7] domain_distribution：{dist}")
dist_ok = True
for d, exp in EXPECTED_DIST.items():
    if dist.get(d) != exp:
        dist_ok = False
        problems.append(f"domain 计数不符：{d} 实际 {dist.get(d)}，期望 {exp}")
total = sum(dist.values())
if total != EXPECTED_NODES:
    dist_ok = False
    problems.append(f"domain 计数合计 {total} ≠ 节点数 {EXPECTED_NODES}")
if dist_ok:
    print("    分布符合预期（grammar=25, reading=7, writing=4, vocabulary=4, 合计 40）")

# ---------------------------------------------------------------
# 步骤 6：幂等性 — 运行 apply_domain_taxonomy.py，前后对比
# ---------------------------------------------------------------
print(f"\n[6] 幂等性：运行 apply_domain_taxonomy.py（托管 Python）")
before = load_graph()
before_nodes = before.get("nodes", {})
before_stats = {
    "count": len(before_nodes),
    "dist": domain_distribution(before),
    "validate_dom": validate_graph_domains(before),
    "validate_graph": validate_graph(before),
    "snapshot": json.dumps(before, sort_keys=True, ensure_ascii=False),
}
print(f"    运行前：nodes={before_stats['count']}, errors(dom)={len(before_stats['validate_dom'])}, ok(graph)={before_stats['validate_graph'].ok}")

r = subprocess.run([PY, APPLY_SCRIPT], capture_output=True, text=True)
print("    --- 脚本 stdout ---")
print("    " + r.stdout.replace("\n", "\n    "))
if r.returncode != 0:
    print("    --- 脚本 stderr ---")
    print("    " + r.stderr.replace("\n", "\n    "))
    problems.append(f"apply_domain_taxonomy.py 运行失败（returncode={r.returncode}）")

after = load_graph()
after_nodes = after.get("nodes", {})
after_stats = {
    "count": len(after_nodes),
    "dist": domain_distribution(after),
    "validate_dom": validate_graph_domains(after),
    "validate_graph": validate_graph(after),
    "snapshot": json.dumps(after, sort_keys=True, ensure_ascii=False),
}
print(f"    运行后：nodes={after_stats['count']}, errors(dom)={len(after_stats['validate_dom'])}, ok(graph)={after_stats['validate_graph'].ok}")

idem_ok = True
if after_stats["count"] != before_stats["count"]:
    idem_ok = False
    problems.append(f"幂等性失败：节点数变化 前{before_stats['count']}→后{after_stats['count']}")
if after_stats["validate_dom"] != []:
    idem_ok = False
    problems.append(f"幂等性失败：运行后 domain 校验仍有错误 {after_stats['validate_dom']}")
if not after_stats["validate_graph"].ok:
    idem_ok = False
    problems.append(f"幂等性失败：运行后 graph 校验未通过 {after_stats['validate_graph'].errors}")
if after_stats["snapshot"] != before_stats["snapshot"]:
    idem_ok = False
    problems.append("幂等性失败：运行前后图谱内容（结构+值）发生变化，非真正幂等")
if idem_ok:
    print("    幂等性 OK：节点数不变、domain/graph 校验通过、内容完全一致")

# ---------------------------------------------------------------
# 结论
# ---------------------------------------------------------------
print("\n" + "=" * 60)
print("QA 验收结论")
print("=" * 60)
print(f"节点数 == 40               : {'PASS' if len(nodes) == EXPECTED_NODES else 'FAIL'}")
print(f"字段校验违例数             : {len([p for p in problems if '缺少字段' in p or 'domain' in p or 'sub_domain' in p or 'skill_type' in p or 'exam_usage' in p or ('transfer_targets' in p and '一致' not in p)])}")
print(f"  -> 详见 problems 列表")
print(f"validate_graph_domains     : {'PASS ([])' if mod_errors == [] else 'FAIL'}")
print(f"transfer_targets 一致性    : {'PASS' if not [p for p in problems if 'transfer_targets 不一致' in p] else 'FAIL'}")
print(f"既有加载器回归             : {'PASS' if regression_ok else 'FAIL'}")
print(f"幂等性                     : {'PASS' if idem_ok else 'FAIL'}")
print(f"domain 计数                : {'PASS' if dist_ok else 'FAIL'}")

if problems:
    print(f"\n❌ 发现 {len(problems)} 处问题：")
    for p in problems:
        print("   -", p)
    print("\n总判定：FAIL")
    sys.exit(2)
else:
    print("\n✅ 全部检查通过，未发现问题")
    print("\n总判定：PASS")
    sys.exit(0)
