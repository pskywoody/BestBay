# -*- coding: utf-8 -*-
"""Phase 1.2 Expert Loop 验收（LEGACY / 已废弃，请勿修复）。

⚠️ 本文件绑定 pre-v4 的旧 API：DiagnosisService.diagnose(student_id=..., ...) 与
   返回结构 {next_action, mastery_update, diagnosis}，均已在 v4 重写为
   DiagnosisInput + core.Runtime 流。它现在必然失败，属架构迁移后的遗留测试。

处理约定（见 A2.5 评审结论）：
  - 不修复本文件（禁止为让测试通过而回退/兼容旧签名，否则新旧双入口长期共存 → 架构腐烂）。
  - 继任者为 tests/test_expert_loop_v2.py（Case 1-4 已迁移到新 Runtime 流）。
  - 待采用 pytest 时，用 @pytest.mark.legacy 隔离本文件；或在新流程稳定后删除。

运行（仅历史参考）：python tests/test_expert_loop.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from diagnosis_engine.service import DiagnosisService
from student_model.models import StudentModel, KnowledgeState
from student_model.repository import StudentRepository
from student_model.event_stream import EventBus, StudentEvent, StudentEventProcessor

REPO = StudentRepository()
_created = []


def _new_student(uid):
    # 清掉可能残留的画像，保证用例独立
    p = REPO._path(uid)
    if os.path.exists(p):
        os.remove(p)
    _created.append(uid)
    return uid


def _run_case(name, cond):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}")
        raise AssertionError(f"Case failed: {name}")


print("== Case 1：重复非谓语错误 → 根因命中主干(TP002)，而非更多 TP005 ==")
uid = _new_student("case1_student")
# 预置 TP005 初始掌握度（贴近验收示例 0.52），使「重复错误下降」断言有意义。
# 若不预置，全新学生 TP005 从 0.0 起、答错只做 -0.10 惩罚会被 clamp 在 0.0，
# 导致 after < before 永远不成立。
seeded = StudentModel(user_id=uid, knowledge_state={"TP005": KnowledgeState(mastery=0.52)})
REPO.save(seeded)
svc = DiagnosisService()
ctx = {"tp_id": "TP005", "source": "Grammar_App"}
last = None
for i in range(5):
    last = svc.diagnose(
        student_id=uid,
        question=f"Choose the correct non-finite form #{i}",
        answer="wrong_form",
        correct_answer="to do",
        context=ctx,
        response_time_ms=3000,
    )
na = last["next_action"]
diag = last["diagnosis"]
print(f"    mastery_update TP005: {last['mastery_update'].get('TP005')}")
print(f"    root_cause: {diag['root_cause']}")
print(f"    next_action: {na}")
_run_case("TP005 掌握度随重复错误下降", last["mastery_update"]["TP005"]["after"] < last["mastery_update"]["TP005"]["before"])
_run_case("根因为 TP002（主干识别），不是 TP005", na["target"] == "TP002" and na["target"] != "TP005")
_run_case("策略为 backbone_repair", na["strategy"] == "backbone_repair")
_run_case("diagnosis 含 bug_id BUG_SYN_001", diag["bug_id"] == "BUG_SYN_001")

print("\n== Case 2：语法对，但阅读长句错 → 进入 Reading Lab ==")
uid = _new_student("case2_student")
svc = DiagnosisService()
# 先把非谓语(TP005)做对，建立规则掌握
svc.diagnose(uid, "q", "to do", "to do", {"tp_id": "TP005", "source": "Grammar_App"}, response_time_ms=3000)
# 阅读长难句(TP013)答错
r2 = svc.diagnose(
    uid, "Reading: parse the long sentence", "wrong", "right",
    {"tp_id": "TP013", "source": "Reading_App"}, response_time_ms=8000,
)
print(f"    tp_id={r2['tp_id']}  next_action={r2['next_action']}")
_run_case("失败节点为 TP013", r2["tp_id"] == "TP013")
_run_case("策略为 reading_lab", r2["next_action"]["strategy"] == "reading_lab")
_run_case("目标回到阅读节点本身(应用掌握 ≠ 规则掌握)", r2["next_action"]["target"] == "TP013")

print("\n== Case 3：掌握 TP005 → 自动切到下游节点(不再停留 TP005) ==")
uid = _new_student("case3_student")
svc = DiagnosisService()
last3 = None
for i in range(6):
    last3 = svc.diagnose(
        uid, f"non-finite #{i}", "to do", "to do",
        {"tp_id": "TP005", "source": "Grammar_App"}, response_time_ms=2500,
    )
na3 = last3["next_action"]
m3 = last3["mastery_update"]["TP005"]
print(f"    TP005 mastery: {m3}")
print(f"    next_action: {na3}")
_run_case("TP005 掌握度随连续正确上升", m3["after"] > m3["before"])
_run_case("目标自动切到下游(非 TP005)", na3["target"] != "TP005")
_run_case("策略为 advance/consolidate", na3["strategy"] in ("advance", "consolidate"))

print("\n== Event Stream：事件总线驱动闭环，App 不直接改 profile ==")
uid = _new_student("case4_event")
svc = DiagnosisService()
bus = EventBus()
proc = StudentEventProcessor(svc, svc.policy_selector, REPO, svc.graph, event_bus=bus)
# 模拟 Reading App 发一个失败事件
bus.publish(StudentEvent(
    user_id=uid, event="QUESTION_FAILED", source="Reading_App", tp_id="TP013",
    metadata={"answer": "x", "correct_answer": "y", "time": 9000, "changed_answer": True},
))
loaded = REPO.load(uid)
_run_case("事件经总线后画像已更新(TP013 有状态)", "TP013" in loaded.knowledge_state)
_run_case("TP013 已记录作答次数", loaded.knowledge_state["TP013"].total_attempts >= 1)

# 清理生成的画像
for u in _created:
    p = REPO._path(u)
    if os.path.exists(p):
        os.remove(p)

print("\nALL PHASE 1.2 EXPERT-LOOP ACCEPTANCE CASES PASSED ✅")
