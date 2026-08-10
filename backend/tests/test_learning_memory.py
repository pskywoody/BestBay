# -*- coding: utf-8 -*-
"""Phase 1.3.1 Learning Memory Layer 验收（4 类）。

运行：python tests/test_learning_memory.py

核心原则：Raw Memory 是唯一事实来源，misconception / weakness_ranking 全部
由 analyze() 即时派生，绝不把推断结果当事实存储。
"""
import math
import os
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.memory_projection import LearningMemory
from core.misconception import DetectedMisconception, MisconceptionDetector, event_weight
from core.memory_event import MemoryEvent
from student_model.models import StudentModel, KnowledgeState
from student_model.repository import StudentRepository


def _run_case(name, cond):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")
        raise AssertionError(f"Case failed: {name}")


def _now() -> str:
    return datetime.now().isoformat()


def _wrong(tp_id: str, bug_id, days_ago=None, rt: int = 3000) -> dict:
    ts = (datetime.now() - timedelta(days=days_ago)).isoformat() if days_ago else _now()
    return {
        "tp_id": tp_id,
        "correct": False,
        "response_time_ms": rt,
        "bug_id": bug_id,
        "timestamp": ts,
        "root_cause_tp": None,
    }


print("== Case 1：10 事件 = 8×TP005错(BUG_SYN_001) + 2×TP013错(无bug) → top1 为 BUG_SYN_001 且 confidence>0.8 ==")
lm = LearningMemory()
for _ in range(8):
    lm.append_event(_wrong("TP005", "BUG_SYN_001"))
for _ in range(2):
    lm.append_event({"tp_id": "TP013", "correct": False, "response_time_ms": 3000,
                     "bug_id": None, "timestamp": _now(), "root_cause_tp": None})
top = lm.get_top_misconceptions(1)
_run_case("返回 1 条 top misconception", len(top) == 1)
_run_case("top1 的 bug_id 是 BUG_SYN_001", top[0].bug_id == "BUG_SYN_001")
_run_case("top1 confidence > 0.8", top[0].confidence > 0.8)
_run_case("concept 取 bug_library 的 name(非谓语误用)", top[0].concept == "非谓语误用")
print(f"    top1 -> bug_id={top[0].bug_id} concept={top[0].concept} "
      f"confidence={top[0].confidence:.4f} evidence={top[0].evidence_count}")
# 无 bug 的错（TP013）不应计入 misconception
_run_case("misconceptions 仅含 BUG_SYN_001", [m.bug_id for m in lm.get_top_misconceptions(5)] == ["BUG_SYN_001"])


print("\n== Case 2：时间衰减 —— 30 天前事件权重 e^-1≈0.368，明显低于近期≈1 ==")
# 2a: 直接验证 event_weight 衰减函数
w_recent = event_weight(_now())
w_old = event_weight((datetime.now() - timedelta(days=30)).isoformat())
_run_case("近期事件权重 ≈ 1.0", abs(w_recent - 1.0) < 1e-6)
_run_case("30 天前事件权重 ≈ e^-1 (0.368)", abs(w_old - math.exp(-1)) < 1e-6)
_run_case("30 天前权重明显低于近期", w_old < w_recent)
print(f"    w_recent={w_recent:.4f}  w_30d={w_old:.4f}")

# 2b: 在 analyze 中，近期错误应主导 misconception 排序（decay 已生效）
lm2 = LearningMemory()
lm2.append_event(_wrong("TP005", "BUG_SYN_001"))               # 近期
lm2.append_event(_wrong("TP009", "BUG_SYN_002", days_ago=30))  # 30 天前
ranked = lm2.get_top_misconceptions(2)
_run_case("近期 BUG_SYN_001 排在 30 天前 BUG_SYN_002 之前", ranked[0].bug_id == "BUG_SYN_001")
_run_case("BUG_SYN_001 decayed confidence 高于 BUG_SYN_002", ranked[0].confidence > ranked[1].confidence)
print(f"    BUG_SYN_001 conf={ranked[0].confidence:.4f}  BUG_SYN_002 conf={ranked[1].confidence:.4f}")


print("\n== Case 3：冷启动 —— 无事件 → status=cold_start 且 top misconceptions 为空 ==")
lm3 = LearningMemory()
res = lm3.analyze()
_run_case("analyze status == cold_start", res["status"] == "cold_start")
_run_case("cold_start 下 misconceptions 为空", res["misconceptions"] == [])
_run_case("cold_start 下 weakness_ranking 为空", res["weakness_ranking"] == [])
_run_case("get_top_misconceptions() 返回空", lm3.get_top_misconceptions() == [])
_run_case("is_cold_start() == True", lm3.is_cold_start() is True)


print("\n== Case 4：与既有 StudentModel 对接，不破坏 asdict / 加载 ==")
REPO = StudentRepository()
UID = "lm_case4_student"
p = REPO._path(UID)
if os.path.exists(p):
    try: os.remove(p)
    except OSError: pass
sm = StudentModel(user_id=UID, knowledge_state={"TP005": KnowledgeState(mastery=0.52)})
sm.learning_memory.append_event(_wrong("TP005", "BUG_SYN_001"))
REPO.save(sm)
loaded = REPO.load(UID)
_run_case("learning_memory 字段随 StudentModel 持久化", loaded.learning_memory is not None)
_run_case("重载后事件数一致(1)", len(loaded.learning_memory.events) == 1)
_run_case("重载后事件内容正确(bug_id)", loaded.learning_memory.events[0]["bug_id"] == "BUG_SYN_001")
_run_case("重载后可正常 analyze(status=ok)", loaded.learning_memory.analyze()["status"] == "ok")
if os.path.exists(p):
    try: os.remove(p)
    except OSError: pass
print("    (注：test_expert_loop.py 由交付脚本单独运行，要求全 PASS)")


print("\n== Case 5：用户关键验收 —— 5×TP005错 + 8×TP002错 → root_cause_tp=TP002 ==")
# 5a: 直接验证 LearningMemory.analyze() 的 root-cause blame
lm5 = LearningMemory()
for _ in range(5):
    lm5.append_event(_wrong("TP005", "BUG_SYN_001"))
for _ in range(8):
    lm5.append_event(_wrong("TP002", "BUG_SYN_003"))
res5 = lm5.analyze()
ranking5 = res5["weakness_ranking"]
print("    weakness_ranking:", ranking5)
_run_case("weakness_ranking 非空", len(ranking5) > 0)
_run_case("root cause top1 是 TP002", ranking5[0]["tp_id"] == "TP002")
tp002_blame = next(r["blame"] for r in ranking5 if r["tp_id"] == "TP002")
tp005_blame = next(r["blame"] for r in ranking5 if r["tp_id"] == "TP005")
_run_case("TP002 blame > TP005 blame", tp002_blame > tp005_blame)

# 5b: 端到端经 Runtime 验证编排接线（证明 root_cause 透传到 summarize）
from core.runtime import Runtime
rt5 = Runtime()
UID5 = "lm_case5_student"
p5 = REPO._path(UID5)
if os.path.exists(p5):
    try: os.remove(p5)
    except OSError: pass
for _ in range(5):
    rt5.process(UID5, {"question_id": f"q5{_}", "user_input": "wrong_form",
                       "correct_answer": "to do", "response_time_ms": 3000,
                       "hint_used": False, "answer_changed": False, "tp_id": "TP005"})
for _ in range(8):
    rt5.process(UID5, {"question_id": f"q2{_}", "user_input": "wrong_form",
                       "correct_answer": "did", "response_time_ms": 3000,
                       "hint_used": False, "answer_changed": False, "tp_id": "TP002"})
s5 = rt5.summarize(UID5)
print("    summarize root_cause_tp:", s5["root_cause_tp"])
_run_case("端到端 summarize root_cause_tp == TP002", s5["root_cause_tp"] == "TP002")
_run_case("端到端 summarize 含 weakness_ranking", len(s5["weakness_ranking"]) > 0)
if os.path.exists(p5):
    try: os.remove(p5)
    except OSError: pass


print("\nALL PHASE 1.3.1 LEARNING-MEMORY ACCEPTANCE CASES PASSED ✅")
