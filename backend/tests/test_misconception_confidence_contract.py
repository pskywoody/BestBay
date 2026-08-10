# -*- coding: utf-8 -*-
"""
Misconception Confidence Contract —— Post-freeze 架构卫生锁（hygiene checkpoint）

本测试钉死「双 Misconception 实现」drift 已消除后的**单 canonical 边界**：

    core.misconception.DetectedMisconception    检测层瞬时产物（diagnostic / recency confidence）
    student_model.misconception.Misconception  持久化 canonical（persistence confidence）

Goal Engine 只消费后者（经 Runtime.summarize() 暴露），不得直接消费前者，
避免「同一输入两份实现」污染评估。

锁定点：
  T1  两个类是不同对象，且字段集合表达两套语义（diagnostic vs persistence）
  T2  Runtime.summarize() 只暴露 canonical Misconception，绝不带 DetectedMisconception 的 concept 字段
  T3  DetectedMisconception 仅由 MisconceptionDetector 产出，是瞬时检测产物
  T4  Goal Engine 输入契约：StudentState.from_profile 只消费 canonical 字典（含 frequency，无 concept）
  T5  无反向依赖：goal_engine / core.runtime 不 import core.misconception（canonical 边界在 import 层成立）

运行：
    python -m pytest tests/test_misconception_confidence_contract.py -q
"""
import os
import sys
import inspect

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from datetime import datetime

from core.misconception import DetectedMisconception, MisconceptionDetector
from student_model.misconception import Misconception
from core.runtime import Runtime
from goal_engine.contracts import StudentState


UID = "mc_contract_probe_001"


def _make_model_with_misconception():
    """构造并持久化一个带 canonical 错误模式的学生画像。"""
    from student_model.models import StudentModel
    from student_model.repository import StudentRepository
    model = StudentModel(user_id=UID)
    for _ in range(3):
        model.record_attempt(
            tp_id="TP005",
            question_id="q_mc",
            user_input="wrong",
            correct_answer="right",
            is_correct=False,
            error_type="concept_error",
            primary_bug="BUG001",
            response_time_ms=3000,
        )
    StudentRepository().save(model)
    return model


def _cleanup_probe():
    p = os.path.join(BACKEND, "data", "users", f"{UID}.json")
    if os.path.exists(p):
        try:
            os.remove(p)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# T1 —— 两个类是不同对象，字段集合表达两套语义
# ---------------------------------------------------------------------------
def test_two_distinct_misconception_classes():
    # 不同类对象
    assert DetectedMisconception is not Misconception

    # DetectedMisconception = diagnostic / recency：concept + evidence_count
    det_fields = set(DetectedMisconception.__dataclass_fields__.keys())
    assert {"concept", "evidence_count", "confidence"} <= det_fields

    # Misconception = persistence：frequency + tp_ids
    can_fields = set(Misconception.__dataclass_fields__.keys())
    assert {"frequency", "tp_ids", "confidence"} <= can_fields

    # 两套字段集合语义分叉
    assert det_fields != can_fields
    assert "concept" not in can_fields            # canonical 不得携带 diagnostic 字段
    assert "evidence_count" not in can_fields
    assert "frequency" not in det_fields          # diagnostic 不得携带 persistence 字段
    assert "tp_ids" not in det_fields


# ---------------------------------------------------------------------------
# T2 —— Runtime.summarize() 只暴露 canonical Misconception（无 concept 泄漏）
# ---------------------------------------------------------------------------
def test_runtime_summarize_surfaces_canonical_only():
    _make_model_with_misconception()
    try:
        summ = Runtime().summarize(UID)
        mc = summ["misconceptions"]
        assert isinstance(mc, list) and len(mc) >= 1
        for item in mc:
            assert isinstance(item, dict)
            # canonical 键
            assert "bug_id" in item and "frequency" in item and "confidence" in item
            # 绝不携带 DetectedMisconception 的 diagnostic 字段
            assert "concept" not in item
            assert "evidence_count" not in item
    finally:
        _cleanup_probe()


# ---------------------------------------------------------------------------
# T3 —— DetectedMisconception 仅由 MisconceptionDetector 产出（瞬时检测产物）
# ---------------------------------------------------------------------------
def test_detected_misconception_is_diagnostic_only():
    det = MisconceptionDetector()
    now = datetime.now().isoformat()
    events = [
        {"bug_id": "BUG001", "timestamp": now},
        {"bug_id": "BUG001", "timestamp": now},
        {"bug_id": "BUG002", "timestamp": now},
    ]
    res = det.detect(events)
    assert isinstance(res, list) and len(res) >= 1
    for r in res:
        assert isinstance(r, DetectedMisconception)
        assert isinstance(r.concept, str) and r.concept != ""
        assert r.evidence_count >= 1
    # 与 canonical Misconception 类型不混
    assert not any(isinstance(r, Misconception) for r in res)


# ---------------------------------------------------------------------------
# T4 —— Goal Engine 输入契约：StudentState.from_profile 只消费 canonical 字典
# ---------------------------------------------------------------------------
def test_goal_engine_input_consumes_canonical_only():
    _make_model_with_misconception()
    try:
        summ = Runtime().summarize(UID)
        state = StudentState.from_profile(summ, mastery={})
        # 来自 summarize 的 misconception 字典原样进入 Goal Engine 输入
        assert isinstance(state.misconceptions, list) and len(state.misconceptions) >= 1
        for item in state.misconceptions:
            assert isinstance(item, dict)
            assert "frequency" in item          # canonical 标记字段
            assert "concept" not in item        # diagnostic 字段不得进入 Goal Engine 输入
            assert "evidence_count" not in item
    finally:
        _cleanup_probe()


# ---------------------------------------------------------------------------
# T5 —— 无反向依赖：canonical 边界在 import 层成立
# ---------------------------------------------------------------------------
def test_no_reverse_dependency_on_detector():
    import goal_engine.contracts as gc
    import core.runtime as rt
    # goal_engine 契约层不依赖检测层（只读 KG / Memory，不读 DetectedMisconception）
    gc_src = inspect.getsource(gc)
    assert "core.misconception" not in gc_src
    assert "DetectedMisconception" not in gc_src
    # core.runtime（summarize 的来源）也不 import 检测层
    rt_src = inspect.getsource(rt)
    assert "core.misconception" not in rt_src
