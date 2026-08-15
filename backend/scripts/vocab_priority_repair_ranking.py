# -*- coding: utf-8 -*-
"""Verify ranking change before/after repairing 23 grammar-anchor words.

Reads REAL data only (no schema/contract/source changes):
  - backend/data/unified_kg.instance.v3.1.json  (triggers edges, TP exam_usage, confusion_pair)
  - data/word_clusters_extended.json            (cluster exam_frequency, writing_collocation, confusion_pairs)
  - data/vocab_exam_priority_repair_pilot.json  (the 23-word patch spec)

Formula (v1): Priority = frequency x exam_usage(E) x transfer_scope(T) x writing_value(W)
  frequency : A=1.0 B=0.6 unrated=0.35  (max over word's clusters)
  E         : mean over union-sections of max TP exam_usage weight
  T         : 1 + 0.2*(s-1), s = |sections| (+1 if word is core of a writing_collocation cluster)
  W         : 1.5 productive / 1.1 confusion-participant / 0.8 recognition-only
  band      : S>=1.30  A>=0.85  B>=0.45  C<0.45

Patch (repair): for the 23 grammar-anchor words only -> frequency 0.35->1.0, W 0.8->1.5
(E and T unchanged; priority multiplies by 5.357x, 0.287 -> 1.54).

Prints a structured summary for docs/vocab_priority_repair_ranking_report.md.
"""
import json
import os
from collections import defaultdict

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # D:/bestbay
INST = os.path.join(REPO, "backend", "data", "unified_kg.instance.v3.1.json")
CLUS = os.path.join(REPO, "data", "word_clusters_extended.json")
REPAIR = os.path.join(REPO, "data", "vocab_exam_priority_repair_pilot.json")

FREQ_MAP = {"A": 1.0, "B": 0.6}


def fval(s):
    return FREQ_MAP.get(s, 0.35)


def band(p):
    if p >= 1.30:
        return "S"
    if p >= 0.85:
        return "A"
    if p >= 0.45:
        return "B"
    return "C"


def main():
    inst = json.load(open(INST, encoding="utf-8"))["graph"]
    nodes = inst["nodes"]
    edges = inst["edges"]

    tp_eu = {}
    for n in nodes:
        if n["kind"] == "tp":
            tp_eu[n["id"]] = n["payload"].get("exam_usage", {})

    word_to_tps = defaultdict(list)
    for e in edges:
        if e["type"] == "triggers":
            word_to_tps[e["from"]].append(e["to"])

    conf_inst = set()
    for n in nodes:
        if n["kind"] == "confusion_pair":
            p = n["payload"]
            conf_inst.update([p.get("a"), p.get("b")])

    clusters = json.load(open(CLUS, encoding="utf-8"))
    word_clusters = defaultdict(list)
    conf_cl = set()
    for c in clusters:
        cid = c["cluster_id"]
        ef = c.get("exam_frequency")
        wc = c.get("writing_collocation")
        has_wc = bool(wc and str(wc).strip())
        members = set([c.get("core_word")])
        for fn in c.get("family_nodes", []) or []:
            if isinstance(fn, dict):
                members.add(fn.get("word"))
            elif isinstance(fn, str):
                members.add(fn)
        for m in members:
            word_clusters[m].append(
                {"cid": cid, "ef": ef, "has_wc": has_wc, "core": (m == c.get("core_word"))}
            )
        for cp in c.get("confusion_pairs", []) or []:
            if isinstance(cp, dict):
                conf_cl.update([cp.get("a"), cp.get("b")])
    conf_words = conf_inst | conf_cl

    repair = json.load(open(REPAIR, encoding="utf-8"))
    patch_words = {r["word"]: r for r in repair["repair"]}

    def compute(word, patch=False):
        tps = word_to_tps.get(word, [])
        if not tps:
            return None
        cl = word_clusters.get(word, [])
        f = max((fval(c["ef"]) for c in cl), default=0.35)
        secs = set()
        sec_w = {}
        for tp in tps:
            for sec, w in tp_eu.get(tp, {}).items():
                secs.add(sec)
                sec_w[sec] = max(sec_w.get(sec, 0), w)
        E = sum(sec_w.values()) / len(sec_w) if sec_w else 0.0
        has_wc_word = any(c["has_wc"] and c["core"] for c in cl)
        s = len(secs)
        if has_wc_word:
            s += 1
        T = 1 + 0.2 * (s - 1)
        if has_wc_word:
            W = 1.5
        elif word in conf_words:
            W = 1.1
        else:
            W = 0.8
        if patch:
            f = 1.0
            W = 1.5
        P = f * E * T * W
        return {
            "word": word,
            "f": round(f, 3),
            "E": round(E, 3),
            "T": round(T, 3),
            "W": W,
            "P": round(P, 3),
            "band": band(P),
            "n_tps": len(tps),
            "secs": sorted(secs),
            "core_wc": has_wc_word,
            "in_conf": word in conf_words,
        }

    # all trigger words (319)
    words = sorted(word_to_tps.keys())
    before = {}
    after = {}
    for w in words:
        b = compute(w, patch=False)
        a = compute(w, patch=(w in patch_words))
        before[w] = b
        after[w] = a

    # ---- validation against known calibration ----
    val = {}
    for probe in ["which", "attend", "effect", "affect"]:
        if probe in before:
            val[probe] = before[probe]["P"]
    # band distribution before/after
    def dist(d):
        from collections import Counter
        return dict(Counter(v["band"] for v in d.values()))

    bdist = dist(before)
    adist = dist(after)

    # ranking
    rank_b = sorted(before.items(), key=lambda kv: kv[1]["P"], reverse=True)
    rank_a = sorted(after.items(), key=lambda kv: kv[1]["P"], reverse=True)
    top50_b = [w for w, _ in rank_b[:50]]
    top50_a = [w for w, _ in rank_a[:50]]

    # grammar-anchor impact
    anchor_impact = []
    for w in patch_words:
        rb = [x[0] for x in rank_b].index(w) + 1
        ra = [x[0] for x in rank_a].index(w) + 1
        anchor_impact.append(
            {"word": w, "P_before": before[w]["P"], "P_after": after[w]["P"],
             "band_before": before[w]["band"], "band_after": after[w]["band"],
             "rank_before": rb, "rank_after": ra}
        )

    # new-bias probes
    # (1) uniform 1.54 among the 23
    patched_P = [after[w]["P"] for w in patch_words]
    uniform = len(set(round(p, 3) for p in patched_P)) == 1
    # (2) do repaired words slot below the S-top (1.89) tier?
    s_top_189 = [w for w, v in after.items() if v["P"] >= 1.89]
    repaired_in_top = [w for w in patch_words if after[w]["P"] >= 1.89]
    # (3) C band emptiness after
    c_after = [w for w, v in after.items() if v["band"] == "C"]

    result = {
        "n_trigger_words": len(words),
        "validation_probes": val,
        "band_dist_before": bdist,
        "band_dist_after": adist,
        "band_delta": {k: adist.get(k, 0) - bdist.get(k, 0) for k in set(bdist) | set(adist)},
        "top50_before": top50_b,
        "top50_after": top50_a,
        "top50_entered": [w for w in top50_a if w not in top50_b],
        "top50_exited": [w for w in top50_b if w not in top50_a],
        "anchor_impact": anchor_impact,
        "new_bias": {
            "patched_all_identical_1_54": uniform,
            "patched_P_sample": sorted(set(round(p, 3) for p in patched_P)),
            "s_top_189_count": len(s_top_189),
            "repaired_above_1_89": repaired_in_top,
            "C_band_after_count": len(c_after),
            "C_band_after_words": c_after[:10],
        },
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
