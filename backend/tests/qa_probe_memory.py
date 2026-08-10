# -*- coding: utf-8 -*-
"""Independent QA probe for Phase 1.3.1 Learning Memory Layer (cognitive model).

Verifies the COGNITIVE root-cause attribution with fresh eyes — does NOT trust
the engineer's self-report. Read-only on src/; only writes a temporary probe user
file under data/users/ that is cleaned up at the end.

Run:  python tests/qa_probe_memory.py
"""
import os
import sys
import math
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.memory_projection import LearningMemory
from core.misconception import event_weight
from core.runtime import Runtime

PROBE_UID = "qa_probe_uid_9f3a"
results = []  # (label, passed, detail)


def check(label, cond, detail=""):
    results.append((label, bool(cond), detail))
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  -- {detail}" if detail else ""))


def wrong(tp_id, days_ago=None, bug_id="BUG_PROBE"):
    ts = (datetime.now() - timedelta(days=days_ago)).isoformat() if days_ago else datetime.now().isoformat()
    return {"tp_id": tp_id, "correct": False, "response_time_ms": 3000,
            "bug_id": bug_id, "timestamp": ts, "root_cause_tp": None}


def correct(tp_id):
    return {"tp_id": tp_id, "correct": True, "response_time_ms": 2000,
            "bug_id": None, "timestamp": datetime.now().isoformat(), "root_cause_tp": None}


def build(events):
    lm = LearningMemory()
    for e in events:
        lm.append_event(e)
    return lm


print("\n===== (a) MAKE-OR-BREAK: 5x TP005 wrong + 8x TP002 wrong =====")
lm = build([wrong("TP005")] * 5 + [wrong("TP002")] * 8)
r = lm.analyze()
ranking = r["weakness_ranking"]
print("  full ranking:", ranking)
top = ranking[0]["tp_id"] if ranking else None
blame = {x["tp_id"]: x["blame"] for x in ranking}
check("root_cause_tp == TP002", top == "TP002", f"top={top}")
check("TP002 blame > TP005 blame", blame.get("TP002", 0) > blame.get("TP005", 0),
      f"TP002={blame.get('TP002')}  TP005={blame.get('TP005')}")
A_RANKING = ranking

print("\n===== (a2) DISCRIMINATING: 5x TP002 wrong + 8x TP005 wrong (statistical would pick TP005) =====")
lm2 = build([wrong("TP002")] * 5 + [wrong("TP005")] * 8)
r2 = lm2.analyze()
rank2 = r2["weakness_ranking"]
blame2 = {x["tp_id"]: x["blame"] for x in rank2}
raw = {"TP002": 5, "TP005": 8}
stat_pick = max(raw, key=raw.get)
cog_pick = rank2[0]["tp_id"]
print("  full ranking:", rank2)
print(f"  statistical(raw count) picks: {stat_pick};  cognitive model picks: {cog_pick}")
check("cognitive overrides statistical (picks TP002 despite fewer raw fails)",
      cog_pick == "TP002", f"stat={stat_pick} cog={cog_pick}  TP002blame={blame2.get('TP002')} TP005blame={blame2.get('TP005')}")

print("\n===== (b) REVERSE stress: 10x TP005 wrong + 1x TP002 wrong (REPORT only) =====")
lm3 = build([wrong("TP005")] * 10 + [wrong("TP002")] * 1)
r3 = lm3.analyze()
rank3 = r3["weakness_ranking"]
b3 = {x["tp_id"]: x["blame"] for x in rank3}
print("  full ranking:", rank3)
print(f"  [REPORT] root cause picked = {rank3[0]['tp_id']} (blame {rank3[0]['blame']}); "
      f"TP005={b3.get('TP005')} TP002={b3.get('TP002')} (downstream dominates as expected)")

print("\n===== (c) cold_start: 0 events =====")
lm0 = LearningMemory()
rc0 = lm0.analyze()
check("status == cold_start", rc0["status"] == "cold_start", f"status={rc0['status']}")
check("weakness_ranking empty", rc0["weakness_ranking"] == [], f"len={len(rc0['weakness_ranking'])}")
check("root_cause_tp None", (rc0["weakness_ranking"][0]["tp_id"] if rc0["weakness_ranking"] else None) is None)
print("  (2-event sanity skipped from PASS list; not a misdiagnosis criterion)")

print("\n===== (d) correct answers add NO blame =====")
lm4 = build([wrong("TP005", bug_id="B1")] * 3 + [correct("TP005")] * 4)
r4 = lm4.analyze()
b4 = {x["tp_id"]: x["blame"] for x in r4["weakness_ranking"]}
check("TP005 blame == 3.0 (only wrong counted)", abs(b4.get("TP005", 0) - 3.0) < 1e-6, f"TP005={b4.get('TP005')}")
# also: a tp that is ONLY correct must not appear at all
lm4b = build([correct("TP009")] * 5)
r4b = lm4b.analyze()
check("all-correct tp absent from ranking", all(x["tp_id"] != "TP009" for x in r4b["weakness_ranking"]))

print("\n===== (e) time decay: 30d-ago event weighs ~0.368 vs recent ~1.0 =====")
w_recent = event_weight(datetime.now().isoformat(), datetime.now())
w_30 = event_weight((datetime.now() - timedelta(days=30)).isoformat(), datetime.now())
print(f"  event_weight recent={w_recent:.4f} 30d-ago={w_30:.4f}  expected~{math.exp(-1):.4f}")
check("recent weight ~1.0", abs(w_recent - 1.0) < 1e-6)
check("30d-ago weight ~e^-1 (0.368)", abs(w_30 - math.exp(-1)) < 1e-3)
# and via ranking: one recent + one 30d-ago TP005 wrong -> blame ~ 1.0 + 0.368
lm5 = build([wrong("TP005")] + [wrong("TP005", days_ago=30)])
r5 = lm5.analyze()
b5 = {x["tp_id"]: x["blame"] for x in r5["weakness_ranking"]}
check("decayed blame ~1.368 in ranking", abs(b5.get("TP005", 0) - (1.0 + math.exp(-1))) < 1e-3,
      f"TP005={b5.get('TP005'):.4f}")

print("\n===== (f) END-TO-END via Runtime =====")
rt = Runtime()
q = lambda tp: {"tp_id": tp, "user_input": "wrong_form", "correct_answer": "to do",
                "response_time_ms": 3000, "question_id": f"q_{tp}"}
for _ in range(5):
    rt.process(PROBE_UID, q("TP005"))
for _ in range(8):
    rt.process(PROBE_UID, q("TP002"))
summ = rt.summarize(PROBE_UID)
print("  summarize root_cause_tp:", summ["root_cause_tp"])
print("  weakness_ranking:", summ["weakness_ranking"][:4])
check("summarize root_cause_tp == TP002", summ["root_cause_tp"] == "TP002",
      f"root_cause_tp={summ['root_cause_tp']}")
# confirm learning_memory actually populated
from student_model.repository import StudentRepository
repo = StudentRepository()
ev_count = len(repo.load(PROBE_UID).learning_memory.events)
check("learning_memory populated (events > 0)", ev_count > 0, f"events={ev_count}")

print("\n===== (g) robustness: tp_id='' / correct=True do not crash analyze() =====")
crashed = False
try:
    lm6 = build([wrong("")] + [correct("TP003")] + [wrong("TP002")])
    _ = lm6.analyze()
    _ = lm6.get_recent_errors()
    _ = lm6.get_history("")
except Exception as ex:
    crashed = True
    print("  crashed:", repr(ex))
check("analyze robust to empty tp_id / correct events", not crashed)

# ---- cleanup probe user file ----
try:
    os.remove(os.path.join(BACKEND, "data", "users", f"{PROBE_UID}.json"))
except OSError:
    pass

print("\n===== SUMMARY =====")
passed = sum(1 for _, ok, _ in results if ok)
print(f"  {passed}/{len(results)} probe checks passed")
for label, ok, detail in results:
    if not ok:
        print(f"  FAILED: {label} -> {detail}")
print(f"\n  (a) ranking: {A_RANKING}")
