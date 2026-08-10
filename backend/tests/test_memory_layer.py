# -*- coding: utf-8 -*-
"""A2 Student Memory Layer 验收：连续 10 题后，系统能回答『这个学生最主要的问题是什么？』。

运行：python tests/test_memory_layer.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.runtime import Runtime
from student_model.repository import StudentRepository
from student_model.models import StudentModel

REPO = StudentRepository()
UID = "a2_memory_student"
# 重置画像（用 save 覆盖，避免直接删除 data/users 触发沙箱 safe-delete）
REPO.save(StudentModel(user_id=UID))


def _q(tp_id, correct, wrong_answer="wrong_form", ca="to do", rt=3000, hint=False, changed=False):
    return {
        "question_id": f"q_{tp_id}_{correct}",
        "user_input": ca if correct else wrong_answer,
        "correct_answer": ca,
        "response_time_ms": rt,
        "hint_used": hint,
        "answer_changed": changed,
        "tp_id": tp_id,
    }


def _run_case(name, cond):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")
        raise AssertionError(f"Case failed: {name}")


print("== A2：连续 10 题后的『最主要问题』识别 ==")
rt = Runtime()

# 设计：让该学生反复在非谓语(TP005)与时态(TP003)上出错，
# 其中非谓语错误(命中 BUG_SYN_001)出现 7 次，时态错误(命中 BUG_SYN_003)出现 3 次。
# 预期：系统最主要的问题是 BUG_SYN_001（非谓语误用），且置信度随频率升高。
plan = [
    ("TP005", False), ("TP005", False), ("TP003", False),
    ("TP005", False), ("TP003", False), ("TP005", False),
    ("TP005", True),  ("TP005", False), ("TP003", False),
    ("TP005", False),
]
assert len(plan) == 10, "验收要求连续 10 题"

for tp_id, correct in plan:
    rt.process(UID, _q(tp_id, correct))

model = REPO.load(UID)
summary = rt.summarize(UID)

# 1) 滚动日志累计 10 条
_run_case("attempt_history 累计 10 条", model.attempt_history.total() == 10)
# 2) 按 TP 认知历史存在 TP005 / TP003 记录
_run_case("cognitive_history 含 TP005", model.cognitive_history.for_tp("TP005") is not None)
_run_case("TP005 尝试次数 = 7", model.cognitive_history.for_tp("TP005").attempts == 7)
# 3) 错误模式记忆中 BUG_SYN_001 频次最高（TP005 错 6 次触发）
top_bug = summary["top_issue_bug"]
_run_case("top_issue 是 BUG_SYN_001（非谓语误用）", top_bug == "BUG_SYN_001")
top = next(b for b in summary["misconceptions"] if b["bug_id"] == "BUG_SYN_001")
_run_case("BUG_SYN_001 频次 = 6", top["frequency"] == 6)  # TP005 答错 6 次
# 4) 置信度随频次上升（5 次 ≈ 0.969）
_run_case("BUG_SYN_001 置信度 > 0.9", top["confidence"] > 0.9)
# 5) 系统能用一句话回答『最主要的问题是什么』
desc = summary["top_issue"]
print(f"  [ANSWER] {desc}")
_run_case("能自然语言回答『最主要的问题』", isinstance(desc, str) and "非谓语" in desc)

# 6) persistence：重新加载后记忆仍在
reloaded = REPO.load(UID)
_run_case("持久化后 misconception 仍可读", reloaded.misconception_memory.top_issue() is not None)

print("\nA2 SMOKE PASSED ✅")
print(f"  top_issue = {top_bug} | freq={top['frequency']} | conf={top['confidence']}")
print(f"  answer    = {desc}")

# 清理生成的画像（data/users 受沙箱 safe-delete 保护，忽略删除失败）
_p = REPO._path(UID)
if os.path.exists(_p):
    try:
        os.remove(_p)
    except OSError:
        pass
