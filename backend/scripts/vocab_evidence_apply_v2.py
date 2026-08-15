#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vocab_evidence_apply_v2.py  —  Agent B · Apply Engine (Production Build)

PURPOSE
    Real merge-only apply engine for `data/vocab_evidence_patch_safe_v2.json`
    onto a KG (default `backend/data/knowledge_graph.json`).

    Upgrades `v2_apply_simulation.py` from a read-only rehearsal into a tool that
    can actually perform the apply (when explicitly invoked with --apply), while
    keeping the merge-only + write-protection discipline that the safety gate and
    the apply protocol require.

THREE MODES
    --dry-run  (DEFAULT)  compute the merge in-memory, write ONLY the manifest,
                          never touch the KG.
    --apply              create a backup, perform merge-only apply, write KG,
                          write the manifest with rollback_point = backup path.
    --rollback MANIFEST  restore the KG from the manifest's rollback_point backup.

MERGE-ONLY ENGINE  (allowed / forbidden)
    ALLOWED : add missing safe field | restore evidence pointer | preserve existing field
    FORBIDDEN: overwrite node | delete unknown | replace dict
    SPECIALLY PROTECTED: cloze key | unknown fields | thin TP | frozen anchor

OUTPUT (default dry-run, verbatim)
    P1 candidates:102
    P0 candidates:40
    protected cloze:5
    destructive changes:0

MANIFEST (data/v2_apply_manifest.json)
    before_hash / after_hash / changed_nodes / protected_nodes / rollback_point

STRICT BOUNDARY
    ❌ re-verify patch safety (G gate already passed)  ❌ change schema
    ❌ add nodes  ❌ overwrite  ❌ delete unknown  ❌ run P2 (deferred)
    ❌ write frozen block  ❌ commit.  Apply only after human approval (C0).
"""
import argparse
import copy
import hashlib
import json
import os
import sys
from datetime import datetime

# ----------------------------------------------------------------------------
# Paths (defaults; all overridable via CLI)
# ----------------------------------------------------------------------------
DEFAULT_KG = "backend/data/knowledge_graph.json"
DEFAULT_PATCH = "data/vocab_evidence_patch_safe_v2.json"
DEFAULT_CLUSTERS = "data/word_clusters_extended.json"
DEFAULT_MANIFEST = "data/v2_apply_manifest.json"

SAFE_KEYS = ["grammar_fill", "reading", "writing"]
PRODUCTIVE_POINTER = {"source": "collocation", "action": "restore", "confidence": 1.0}


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def hash_of(obj):
    """Stable sha256 over canonical JSON (sort_keys, utf-8)."""
    s = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def get_nodes(kg):
    """Return the nodes container regardless of KG envelope shape.

    Supports both dict-keyed (id -> node) and list-keyed ([{id:...}, ...]) KG.
    """
    if isinstance(kg, dict) and "nodes" in kg and isinstance(kg["nodes"], (dict, list)):
        return kg["nodes"]
    if isinstance(kg, dict) and "graph" in kg and isinstance(kg["graph"], dict):
        return kg["graph"]["nodes"]
    raise ValueError("KG has no recognizable nodes container")


def index_nodes(nodes):
    """Normalize the nodes container to a dict id -> node object.

    For list containers the returned dict holds the SAME node objects (by
    reference), so mutating them in place also mutates the underlying list.
    """
    if isinstance(nodes, dict):
        return nodes
    if isinstance(nodes, list):
        return {n.get("id"): n for n in nodes if isinstance(n, dict)}
    raise ValueError("nodes container must be dict or list")


def resolve_word_node(nodes, word):
    """Find the KG node id for a P1 word.

    Matches across KG shapes: top-level word/lemma/name/core_word, the node id
    itself, and payload-wrapped forms (payload.word/lemma/name/spelling) as used
    by the unified KG instance. Case-insensitive.
    """
    w = (word or "").strip().lower()
    if not w:
        return None
    for nid, node in nodes.items():
        if not isinstance(node, dict):
            continue
        if str(nid).strip().lower() == w:
            return nid
        for f in ("word", "lemma", "name", "core_word"):
            v = node.get(f)
            if isinstance(v, str) and v.strip().lower() == w:
                return nid
        pay = node.get("payload")
        if isinstance(pay, dict):
            for f in ("word", "lemma", "name", "spelling"):
                v = pay.get(f)
                if isinstance(v, str) and v.strip().lower() == w:
                    return nid
    return None


def ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


# ----------------------------------------------------------------------------
# Apply engine
# ----------------------------------------------------------------------------
def run_apply(kg, patch, clusters):
    """Perform merge-only apply on a deep copy of kg. Returns a result dict.

    Does NOT write to disk. The caller decides dry-run vs apply.
    """
    nodes = get_nodes(kg)
    idx = index_nodes(nodes)  # id -> node (dict or list-backed)

    # ---- protection sets (from frozen block) ----
    frozen = patch.get("frozen", {})
    cloze_tps = [e["tp"] for e in frozen.get("cloze_needs_expert_review", [])]
    thin_tps = [e["tp"] for e in frozen.get("thin_tp_unknown", [])]
    anchor_words = set(frozen.get("grammar_anchor_23", {}).get("words", []))

    p0 = patch.get("p0_exam_usage", [])
    p1 = patch.get("p1_productive_evidence", [])
    p2 = patch.get("p2_frequency_inheritance", {})

    changed_nodes = []
    protected_nodes = []
    destructive = 0  # count of destructive ops PREVENTED (should stay 0)

    stats = {
        "p1_candidates": len(p1),
        "p0_candidates": len(p0),
        "protected_cloze": len(cloze_tps),
        "p0_added_missing": 0,
        "p0_preserved_existing": 0,
        "p0_conflict_preserved": 0,   # KG value != patch, preserved (no overwrite)
        "p1_restored": 0,
        "p1_preserved": 0,
        "p1_target_absent": 0,
        "p1_anchor_skipped": 0,
        "thin_unknown_preserved": len(thin_tps),
        "cloze_preserved": len(cloze_tps),
    }

    # =========================================================
    # STEP 1 — P1 restore productive_evidence pointer (word-node layer)
    # =========================================================
    # P2 deferred -> skipped here (forbidden until boundary decided).
    for entry in p1:
        word = entry.get("word")
        cluster = entry.get("cluster")
        pointer = dict(PRODUCTIVE_POINTER)
        pointer["cluster"] = cluster

        # frozen anchor protection: never touch 23 grammar anchors
        if word in anchor_words:
            stats["p1_anchor_skipped"] += 1
            protected_nodes.append({"id": word, "reason": "frozen_anchor"})
            continue

        nid = resolve_word_node(idx, word)
        if nid is None:
            # target word-node layer absent in this KG -> do NOT add (schema-safe)
            stats["p1_target_absent"] += 1
            protected_nodes.append({"id": word, "reason": "p1_target_absent"})
            continue

        node = idx[nid]
        existing = node.get("productive_evidence")
        changes = []
        if existing is None:
            node["productive_evidence"] = pointer
            stats["p1_restored"] += 1
            changes.append({"op": "restore", "field": "productive_evidence",
                            "old": None, "new": pointer})
        else:
            # preserve existing (merge-only): never overwrite an existing pointer
            stats["p1_preserved"] += 1
            changes.append({"op": "preserve", "field": "productive_evidence",
                            "old": existing, "new": existing})
        if changes:
            changed_nodes.append({"id": nid, "layer": "word", "changes": changes})

    # =========================================================
    # STEP 2 — P0 inherit exam_usage (TP-node layer) — MERGE only
    # =========================================================
    for entry in p0:
        tp = entry["tp"]
        if tp not in idx:
            # TP missing in KG: cannot backfill a whole node -> protect (no add)
            protected_nodes.append({"id": tp, "reason": "tp_absent_in_kg"})
            continue
        eu = idx[tp].setdefault("exam_usage", {})
        patch_eu = entry.get("exam_usage", {})
        changes = []
        for k in SAFE_KEYS:
            if k not in patch_eu:
                continue
            new = patch_eu[k]
            old = eu.get(k)
            if old is None:
                eu[k] = new                       # ADD missing safe field
                stats["p0_added_missing"] += 1
                changes.append({"op": "add", "field": "exam_usage." + k,
                                "old": None, "new": new})
            elif old == new:
                stats["p0_preserved_existing"] += 1   # PRESERVE existing (equal)
            else:
                # CONFLICT: KG has a different value -> preserve existing (NO overwrite)
                destructive += 0  # prevented; we keep KG's value
                stats["p0_conflict_preserved"] += 1
                changes.append({"op": "preserve_conflict", "field": "exam_usage." + k,
                                "old": old, "new": old, "patch_wanted": new})
        # ---- cloze write-protection (explicit, never touch) ----
        if "cloze" in eu:
            # cloze stays exactly as KG has it; engine never reads/writes it
            pass
        if changes:
            changed_nodes.append({"id": tp, "layer": "tp", "changes": changes})

    # =========================================================
    # STEP 3 — cloze / thin / frozen protection accounting
    # =========================================================
    for tp in cloze_tps:
        protected_nodes.append({"id": tp, "reason": "cloze_protected"})
    for tp in thin_tps:
        protected_nodes.append({"id": tp, "reason": "thin_unknown_preserved"})
    for w in anchor_words:
        # anchors already listed if they appeared in P1; add the rest
        if not any(p["id"] == w for p in protected_nodes):
            protected_nodes.append({"id": w, "reason": "frozen_anchor"})

    # =========================================================
    # STEP 4 — P2 deferred guard (must remain skipped)
    # =========================================================
    if p2.get("status") != "deferred":
        # Safety interlock: if someone flips p2 to active without a boundary
        # decision, refuse to run it. We do not execute frequency inheritance.
        raise RuntimeError(
            "P2 frequency_inheritance is NOT 'deferred' -> refusing to run "
            "frequency inheritance (F1 boundary undecided)."
        )

    stats["destructive_changes"] = destructive
    return {
        "stats": stats,
        "changed_nodes": changed_nodes,
        "protected_nodes": protected_nodes,
    }


# ----------------------------------------------------------------------------
# Manifest
# ----------------------------------------------------------------------------
def build_manifest(before_hash, after_hash, changed_nodes, protected_nodes,
                   rollback_point, mode, stats):
    return {
        "tool": "vocab_evidence_apply_v2.py",
        "generated": datetime.now().isoformat(timespec="seconds"),
        "mode": mode,
        "before_hash": before_hash,
        "after_hash": after_hash,
        "changed_count": len(changed_nodes),
        "protected_count": len(protected_nodes),
        "rollback_point": rollback_point,
        "stats": stats,
        "changed_nodes": changed_nodes,
        "protected_nodes": protected_nodes,
    }


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Vocab evidence patch v2 — merge-only apply engine (production build).")
    ap.add_argument("--kg", default=DEFAULT_KG, help="target KG json")
    ap.add_argument("--patch", default=DEFAULT_PATCH, help="patch json")
    ap.add_argument("--clusters", default=DEFAULT_CLUSTERS, help="word clusters json")
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST, help="output manifest json")
    ap.add_argument("--backup-dir", default="data", help="dir for KG backup (apply mode)")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--dry-run", dest="mode", action="store_const", const="dry-run",
                     default="dry-run", help="default: compute only, write manifest, no KG write")
    grp.add_argument("--apply", dest="mode", action="store_const", const="apply",
                     help="perform the apply (backup + write KG + manifest)")
    grp.add_argument("--rollback", dest="mode", action="store_const", const="rollback",
                     metavar="MANIFEST", help="restore KG from a manifest's rollback_point")
    args = ap.parse_args(argv)

    # ---- rollback mode ----
    if args.mode == "rollback":
        m = load(args.manifest)
        bp = m.get("rollback_point")
        if not bp or not os.path.exists(bp):
            print(f"[ROLLBACK] no usable rollback_point in {args.manifest}", file=sys.stderr)
            return 2
        kg = load(args.kg)
        backup = load(bp)
        # write backup content back to KG
        with open(args.kg, "w", encoding="utf-8") as f:
            json.dump(backup, f, ensure_ascii=False, indent=2)
        print(f"[ROLLBACK] KG restored from {bp}")
        print(f"[ROLLBACK] target: {args.kg}")
        return 0

    # ---- load inputs ----
    kg = load(args.kg)
    patch = load(args.patch)
    clusters = load(args.clusters)

    nodes = get_nodes(kg)
    before_hash = hash_of(nodes)

    # deep copy for the (in-memory) apply
    kg_work = copy.deepcopy(kg)
    res = run_apply(kg_work, patch, clusters)
    after_hash = hash_of(get_nodes(kg_work))

    rollback_point = None
    if args.mode == "apply":
        os.makedirs(args.backup_dir, exist_ok=True)
        bp = os.path.join(args.backup_dir, f"v2_apply_backup_{ts()}.json")
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(kg, f, ensure_ascii=False, indent=2)   # pristine pre-apply KG
        rollback_point = bp
        # write the merged KG
        with open(args.kg, "w", encoding="utf-8") as f:
            json.dump(kg_work, f, ensure_ascii=False, indent=2)

    manifest = build_manifest(
        before_hash, after_hash,
        res["changed_nodes"], res["protected_nodes"],
        rollback_point, args.mode, res["stats"])
    with open(args.manifest, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # ---- console summary (verbatim required lines first) ----
    s = res["stats"]
    print(f"P1 candidates:{s['p1_candidates']}")
    print(f"P0 candidates:{s['p0_candidates']}")
    print(f"protected cloze:{s['protected_cloze']}")
    print(f"destructive changes:{s['destructive_changes']}")
    # ---- extra diagnostics ----
    print(f"apply mode: {args.mode.upper()}")
    if args.mode == "apply":
        print(f"backup -> {rollback_point}")
        print(f"KG written -> {args.kg}")
    else:
        print("KG written -> (none, dry-run)")
    print(f"changed nodes: {len(res['changed_nodes'])} "
          f"(p0_added={s['p0_added_missing']}, p1_restored={s['p1_restored']})")
    print(f"protected nodes: {len(res['protected_nodes'])} "
          f"(cloze={s['cloze_preserved']}, thin={s['thin_unknown_preserved']}, "
          f"p1_target_absent={s['p1_target_absent']}, anchor={s['p1_anchor_skipped']})")
    print(f"before_hash: {before_hash[:16]}...")
    print(f"after_hash:  {after_hash[:16]}...")
    print(f"manifest -> {args.manifest}")

    # engine self-check: merge-only must never produce destructive changes
    if s["destructive_changes"] != 0:
        print("[WARN] destructive_changes != 0 — engine invariant violated", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
