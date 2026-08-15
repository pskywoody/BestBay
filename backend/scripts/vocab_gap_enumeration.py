import json, os, collections

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KG_PATH = os.path.join(REPO, "backend", "data", "unified_kg.instance.v3.1.json")
CLUSTER_PATH = os.path.join(REPO, "data", "word_clusters_extended.json")

with open(KG_PATH, encoding="utf-8") as f:
    kg = json.load(f)
with open(CLUSTER_PATH, encoding="utf-8") as f:
    clusters = json.load(f)

g = kg["graph"]
nodes = g["nodes"]
edges = g["edges"]
nmap = {n["id"]: n for n in nodes}

V2_SEGS = ["grammar_fill", "cloze", "reading", "writing"]
def primary_segments(tp):
    dom = tp["payload"].get("domain")
    eu = tp["payload"].get("exam_usage", {})
    if dom == "grammar": return ["grammar_fill"]
    if dom == "reading": return ["reading"] + (["cloze"] if "cloze" in eu else [])
    if dom == "writing": return ["writing"]
    if eu: return [max(eu, key=lambda k: eu[k])]
    return []

tp_nodes = [n for n in nodes if n["kind"] == "tp"]

# ============ P0: exam_usage incomplete ============
# (a) missing primary segment; (b) single-section-only (narrow profile) as soft gap.
p0_missing_primary = []
p0_narrow = []  # only 1 section present
for n in tp_nodes:
    p = n["payload"]; eu = p.get("exam_usage", {})
    prim = primary_segments(n)
    if any(s not in eu for s in prim):
        p0_missing_primary.append((n["id"], p.get("domain"), prim, eu))
    if len(eu) == 1:
        p0_narrow.append((n["id"], p.get("domain"), list(eu.keys()), eu))
print("=== P0 exam_usage incomplete ===")
print("  total TP:", len(tp_nodes))
print("  (a) missing primary segment:", len(p0_missing_primary), [r[0] for r in p0_missing_primary])
print("  (b) narrow (single-section) TP:", len(p0_narrow), [r[0] for r in p0_narrow])

# ============ P1: writing_value missing ============
# cluster.writing_collocation empty/None -> words in cluster cannot get W=1.5
p1 = [c["cluster_id"] for c in clusters
      if not c.get("writing_collocation") or (isinstance(c.get("writing_collocation"), str) and c["writing_collocation"].strip()=="")]
print("\n=== P1 writing_value missing (writing_collocation empty/None) ===")
print("  clusters total:", len(clusters), "missing:", len(p1), p1)

# ============ P2: frequency missing ============
p2 = [c["cluster_id"] for c in clusters
      if c.get("exam_frequency") in (None, "", 0, 0.0)]
print("\n=== P2 frequency missing (exam_frequency None/''/0) ===")
print("  clusters total:", len(clusters), "missing:", len(p2), p2)
# word-level frequency presence
word_nodes = [n for n in nodes if n["kind"] == "word"]
wf_present = sum(1 for n in word_nodes if (n.get("payload") or {}).get("exam_frequency") not in (None, "", 0, 0.0))
print("  word nodes total:", len(word_nodes), "with exam_frequency:", wf_present, "missing:", len(word_nodes)-wf_present)

# ============ P3: thin TP ============
trig = [e for e in edges if e.get("type") == "triggers"]
tp_trig = collections.Counter()
for e in trig:
    t = e.get("to") or e.get("target")
    if isinstance(t, str) and t.startswith("TP"):
        tp_trig[t] += 1
    s = e.get("from") or e.get("source")
    if isinstance(s, str) and s.startswith("TP"):
        tp_trig[s] += 1
print("\n=== P3 thin TP (triggers edges word->TP) ===")
print("  trigger edges:", len(trig))
counts = sorted(tp_trig.items(), key=lambda kv: kv[1])
print("  min counts:", counts[:12])
thin = [k for k, v in tp_trig.items() if v < 10]
print("  thin TP (<10 triggers):", len(thin), sorted(thin, key=lambda x: int(x[2:])))
print("  TP with 0 triggers:", [t for t in tp_trig if tp_trig[t]==0])

# ============ Cross-priority: do P1/P2 converge on same 6 anchors? ============
print("\n=== cross-priority overlap ===")
print("  P1 == P2 (cluster-level)?", set(p1) == set(p2), "set:", set(p1))
# which TPs do the 6 anchor clusters map to? (from word trigger words)
anchor_clusters = set(p1)
# find word nodes whose cluster membership is an anchor (family_nodes / cluster link)
# anchors are concept carriers; the 23 trigger words link to TPs via triggers edges.
# Determine TPs reached by trigger words that belong to anchor clusters.
# Heuristic: anchor cluster core_word is Chinese; the 23 english words are orphans.
# Use known mapping from prior turn: TP004/008/009/035/036.
# Here just report anchor cluster ids and note mapping needs Expert confirmation.
print("  anchor clusters (P1&P2):", sorted(anchor_clusters))

# ============ Save result ============
result = {
    "P0_missing_primary": [r[0] for r in p0_missing_primary],
    "P0_narrow": [{"id": r[0], "domain": r[1], "segs": r[2], "eu": r[3]} for r in p0_narrow],
    "P1_missing_clusters": p1,
    "P2_missing_clusters": p2,
    "P2_word_missing": len(word_nodes) - wf_present,
    "P3_thin": sorted(thin, key=lambda x: int(x[2:])),
    "tp_trigger_counts": dict(tp_trig),
}
out = os.path.join(REPO, "backend", "scripts", "_gap_enum_result.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("\nWrote", out)
