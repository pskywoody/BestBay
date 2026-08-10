# -*- coding: utf-8 -*-
"""A2.5 Memory → Policy Bridge 验收：Memory 真的影响下一次决策。

这是 Cognitive OS 从「记录学生」升级到「改变教学决策」的关键一步：
闭环从  Policy → Memory  变为  Policy ⇄ Memory。

验收场景：
  学生 TP005 连错 6 次
    → MisconceptionMemory: BUG_SYN_001 frequency>=5, confidence>=0.9
    → 再次进入诊断（仍练 TP005）
    → 期望 next_action 不是普通 error_contrast / prerequisite_repair
        而是 misconception_repair，且 reason 含有 'misconception'

运行：python tests/test_memory_policy_bridge.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.runtime import Runtime
from student_model.models import StudentModel
from student_model.repository import StudentRepository

REPO = StudentRepository()
UID = "bridge_student"
UID2 = "bridge_control"
# 重置画像（用 save 覆盖，避免直接删除 data/users 触发沙箱 safe-delete）
REPO.save(StudentModel(user_id=UID))
REPO.save(StudentModel(user_id=UID2))


def _q(tp_id, correct, wrong="wrong_form", ca="to do", rt=3000):
    return {
        "question_id": f"q_{tp_id}_{correct}",
        "user_input": ca if correct else wrong,
        "correct_answer": ca,
        "response_time_ms": rt,
        "tp_id": tp_id,
    }


def _run_case(name, cond):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")
        raise AssertionError(f"Case failed: {name}")


print("== A2.5：Memory 影响下一次决策（misconception_repair 触发）==")
rt = Runtime()

# 1) 累积记忆：TP005 连错 6 次，形成稳定错误模式
for i in range(6):
    rt.process(UID, _q("TP005", False))

model = REPO.load(UID)
mem = model.misconception_memory.by_bug.get("BUG_SYN_001")
_run_case("BUG_SYN_001 已记录", mem is not None)
_run_case("frequency >= 5", mem.frequency >= 5)
_run_case("confidence >= 0.9", mem.confidence >= 0.9)
_run_case("tp_ids 含 TP005", "TP005" in mem.tp_ids)

# 2) 再次进入诊断（仍练 TP005，答错，延续模式）
res = rt.process(UID, _q("TP005", False))
na = res["next_action"]

print(f"    next_action: {na}")
_run_case("strategy == misconception_repair（非普通 repair）", na["strategy"] == "misconception_repair")
_run_case("target 仍是当前 TP005", na["target_tp"] == "TP005")
_run_case("reason 含 'misconception'", "misconception" in na["reason"].lower())

# 3) 对照：一个【无稳定错误模式】的 TP 不应触发 misconception_repair
UID2 = "bridge_control"
REPO.save(StudentModel(user_id=UID2))  # 重置，避免遗留记忆污染对照
ctrl = rt.process(UID2, _q("TP003", False))  # TP003 仅错 1 次
na2 = ctrl["next_action"]
print(f"    control next_action: {na2}")
_run_case("对照组(单次错)未触发 misconception_repair", na2["strategy"] != "misconception_repair")

# 清理（data/users 在沙箱中受 safe-delete 保护，忽略删除失败）
for u in (UID, UID2):
    pp = REPO._path(u)
    if os.path.exists(pp):
        try:
            os.remove(pp)
        except OSError:
            pass

print("\nA2.5 MEMORY→POLICY BRIDGE PASSED ✅")
print(f"  misconception frequency={mem.frequency} confidence={mem.confidence:.3f}")
print(f"  re-entry strategy={na['strategy']}")
