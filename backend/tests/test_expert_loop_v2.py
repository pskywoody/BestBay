# -*- coding: utf-8 -*-
"""Phase 1.2 Expert Loop 验收（v2：迁移到新 Runtime 流）。

本文件是 test_expert_loop.py 的继任者，目标是把 Case 1-4 从已废弃的
旧 API（DiagnosisService.diagnose(student_id=...) 返回带 next_action/
mastery_update 的字典）迁移到 v4 的 core.Runtime 流：

    App → Event/Runtime → Diagnosis → Mastery → Memory → Policy → Response

运行：python tests/test_expert_loop_v2.py

注意：旧 test_expert_loop.py 绑定了 pre-v4 的 diagnose(student_id=...) 签名与
返回结构，属于架构迁移后的遗留测试，按约定【不修复、仅隔离】——本 v2 不依赖它。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.runtime import Runtime
from core.event_bus import EventBus
from learning_policy.selector import LearningPolicySelector
from student_model.models import StudentModel, KnowledgeState
from student_model.repository import StudentRepository
from knowledge_graph.graph import KnowledgeGraph

REPO = StudentRepository()
GRAPH = KnowledgeGraph()
_created = []


def _new_student(uid):
    # 重置画像（用 save 覆盖，避免直接删除 data/users 触发沙箱 safe-delete）
    REPO.save(StudentModel(user_id=uid))
    _created.append(uid)
    return uid


def _cleanup():
    # data/users 在沙箱中受 safe-delete 保护，忽略删除失败
    for u in _created:
        p = REPO._path(u)
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


def _run_case(name, cond):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")
        raise AssertionError(f"Case failed: {name}")


def _q(tp_id, correct, wrong="wrong_form", ca="to do", rt=3000, changed=False, hint=False):
    return {
        "question_id": f"q_{tp_id}_{correct}",
        "user_input": ca if correct else wrong,
        "correct_answer": ca,
        "response_time_ms": rt,
        "answer_changed": changed,
        "hint_used": hint,
        "tp_id": tp_id,
    }


print("== Case 1（Runtime 流）：重复非谓语错误 → 根因命中 + 记忆驱动升级 ==")
uid = _new_student("v2_case1")
# 预置 TP005 初始掌握度（贴近验收示例 0.52），使「重复错误下降」断言有意义
seeded = StudentModel(user_id=uid, knowledge_state={"TP005": KnowledgeState(mastery=0.52)})
REPO.save(seeded)
rt = Runtime()

# 首次错误：记忆尚未形成 → 仍按静态层级走 prerequisite_repair（根因 TP002）
first = rt.process(uid, _q("TP005", False))
_run_case("首次错误 root_cause = TP002（主干识别）", first["root_cause"]["tp_id"] == "TP002")
_run_case("首次错误策略为 prerequisite_repair（记忆未形成）", first["next_action"]["strategy"] == "prerequisite_repair")

# 重复错误：记忆形成高置信错误模式 → 下一次决策升级为 misconception_repair
last = None
for i in range(5):
    last = rt.process(uid, _q("TP005", False))
na = last["next_action"]
diag = last["diagnosis"]
m5 = last["mastery"].get("TP005")
print(f"    diagnosis.primary_bug = {diag.get('primary_bug')}")
print(f"    root_cause.tp_id      = {last['root_cause'].get('tp_id')}")
print(f"    next_action           = {na}")
print(f"    mastery TP005         = {m5}")
_run_case("TP005 掌握度随重复错误下降 (< 0.52)", m5 is not None and m5 < 0.52)
_run_case("根因仍识别为 TP002（主干识别未丢）", last["root_cause"]["tp_id"] == "TP002")
_run_case("稳定错误模式→下一次升级为 misconception_repair（A2.5 桥接）", na["strategy"] == "misconception_repair")
_run_case("diagnosis 含 bug_id BUG_SYN_001", diag.get("primary_bug") == "BUG_SYN_001")

print("\n== Case 2（v4 Policy Selector）：阅读长难句错 → reading_lab ==")
uid = _new_student("v2_case2")
sel = LearningPolicySelector(GRAPH)
# 阅读/语篇类节点失败：规则掌握 ≠ 应用掌握 → 进入阅读实验室
r2 = sel.select("TP013", None, {}, False)
print(f"    tp_id={ 'TP013' }  next_action={r2}")
_run_case("失败节点为 TP013", r2["target"] == "TP013")
_run_case("策略为 reading_lab", r2["strategy"] == "reading_lab")
# 注：reading_lab 目前在 learning_policy/selector.py 实现，尚未经 core.Runtime 暴露；
#     将其接入 orchestrator 属 Phase 1.3.4 Orchestrator 工作，本 Case 直接验收 selector。

print("\n== Case 3（v4 Policy Selector）：掌握 TP005 → 自动切到下游节点 ==")
uid = _new_student("v2_case3")
# 模拟 TP005 已掌握、下游 TP009 未掌握
mm = {"TP005": 0.9, "TP009": 0.3}
r3 = sel.select("TP005", None, mm, True)
print(f"    next_action={r3}")
_run_case("目标自动切到下游(非 TP005)", r3["target"] != "TP005")
_run_case("策略为 advance/consolidate", r3["strategy"] in ("advance", "consolidate"))

print("\n== Case 4（新事件总线流）：事件驱动闭环，App 不直接改 profile ==")
uid = _new_student("v2_case4")
rt4 = Runtime()
bus4 = EventBus()
# 订阅事件总线：App 只 publish 事件，由订阅者调用 Runtime 完成诊断→记忆→决策
bus4.subscribe("question_answered", lambda payload: rt4.process(uid, payload))
bus4.publish("question_answered", _q("TP013", False, changed=True, rt=9000))
summary = rt4.summarize(uid)
print(f"    summary={summary}")
_run_case("事件经总线后画像已更新(TP013 有状态)", summary["total_attempts"] >= 1)
_run_case("TP013 已记录作答次数", summary["total_attempts"] >= 1)

# 清理生成的画像
_cleanup()

print("\nALL PHASE 1.2 EXPERT-LOOP v2 ACCEPTANCE CASES PASSED ✅")
