# -*- coding: utf-8 -*-
"""cascade_processor 单元测试 —— P1 主诊断 / P2 追加 / P3 次诊断。"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cascade_processor import process, VariableResolver


def _rule(rid, priority, conclusions):
    return {"rule_id": rid, "priority": priority, "conclusions": conclusions}


def test_p1_primary_diagnosis():
    r = _rule("D001", 1, {"show_diagnosis": {"text": "【得分规则】填形容词！"}, "add_tag": "形副混淆薄弱"})
    out = process([r], {"is_correct": False}, None)
    assert out["primary_diagnosis"] == "【得分规则】填形容词！"
    assert out["ui_trigger"]["show_popup"] is True
    assert out["ui_trigger"]["popup_style"] == "diagnostic_red"
    assert "形副混淆薄弱" in out["tags"]


def test_p2_appends_not_overwrite():
    p1 = _rule("D001", 1, {"show_diagnosis": {"text": "主诊断"}, "add_tag": "t1"})
    p2 = _rule("S001", 2, {"add_tag": "t2", "force_quiz": True,
                           "schedule_word": {"action": "schedule_word", "target": "address", "delay": 0}})
    out = process([p1, p2], {"is_correct": False}, None)
    assert out["primary_diagnosis"] == "主诊断"          # P1 不被覆盖
    assert set(out["tags"]) == {"t1", "t2"}               # P2 追加标签
    assert out["ui_trigger"]["force_quiz"] is True
    assert any(s["target"] == "address" for s in out["schedules"])


def test_p3_secondary_no_popup():
    p1 = _rule("D001", 1, {"show_diagnosis": {"text": "主诊断"}})
    p3 = _rule("P001", 3, {"show_diagnosis": {"text": "⚠️ 检测到犹豫"}, "add_tag": "t3", "add_to_weekend_pack": True})
    out = process([p1, p3], {"is_correct": False}, None)
    assert "⚠️ 检测到犹豫" in out["secondary_diagnosis"]
    assert out["ui_trigger"]["show_popup"] is True        # 弹窗由 P1 决定
    assert out["ui_trigger"]["add_to_weekend_pack"] is True
    assert "t3" in out["tags"]


def test_variable_resolution():
    r = _rule("D001", 1, {"show_diagnosis": {"text": "词：{{current_word}} / 目标：{{target_word}}"}})
    out = process([r], {"current_word": "quick", "word": "quickly"}, None)
    assert "quick" in out["primary_diagnosis"]
    assert "quickly" in out["primary_diagnosis"]


def test_combined_diagnosis():
    p1 = _rule("D001", 1, {"show_diagnosis": {"text": "主"}})
    p3 = _rule("P001", 3, {"show_diagnosis": {"text": "次"}})
    out = process([p1, p3], {"is_correct": False}, None)
    assert out["diagnosis_text"] == "主 | 次"


if __name__ == "__main__":
    test_p1_primary_diagnosis()
    test_p2_appends_not_overwrite()
    test_p3_secondary_no_popup()
    test_variable_resolution()
    test_combined_diagnosis()
    print("[OK] test_cascade_processor.py 全部通过 (5 个用例)")
