# -*- coding: utf-8 -*-
"""rule_matcher 单元测试 —— 覆盖 16 条 QA 用例（操作符 / 点号路径 / 优先级）。"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from rule_matcher import match_rules, resolve_path, evaluate_condition


def _rule(rid, priority, conditions, enabled=True):
    return {"rule_id": rid, "priority": priority, "enabled": enabled, "conditions": conditions}


# 1. eq 命中
def test_qa_eq_match():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "eq", "value": "affect"}])]
    assert [r["rule_id"] for r in match_rules({"word": "affect"}, rules)] == ["R1"]


# 2. eq 未命中
def test_qa_eq_no_match():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "eq", "value": "affect"}])]
    assert match_rules({"word": "effect"}, rules) == []


# 3. ne 命中
def test_qa_ne_match():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "ne", "value": "affect"}])]
    assert match_rules({"word": "adopt"}, rules)[0]["rule_id"] == "R1"


# 4. gt 命中
def test_qa_gt_match():
    rules = [_rule("R1", 3, [{"fact": "dwell_time", "operator": "gt", "value": 4000}])]
    assert match_rules({"dwell_time": 5000}, rules) != []


# 5. gt 未命中（边界）
def test_qa_gt_boundary():
    rules = [_rule("R1", 3, [{"fact": "dwell_time", "operator": "gt", "value": 4000}])]
    assert match_rules({"dwell_time": 4000}, rules) == []


# 6. lt 命中
def test_qa_lt_match():
    rules = [_rule("R1", 3, [{"fact": "dwell_time", "operator": "lt", "value": 1000}])]
    assert match_rules({"dwell_time": 800}, rules) != []


# 7. gte 命中（边界）
def test_qa_gte_boundary():
    rules = [_rule("R1", 3, [{"fact": "historical_behavior.repeated_errors", "operator": "gte", "value": 2}])]
    assert match_rules({"historical_behavior": {"repeated_errors": 2}}, rules) != []


# 8. lte 命中
def test_qa_lte_match():
    rules = [_rule("R1", 3, [{"fact": "historical_behavior.total_correct", "operator": "lte", "value": 1}])]
    assert match_rules({"historical_behavior": {"total_correct": 1}}, rules) != []


# 9. contains 命中（字符串）
def test_qa_contains_match():
    rules = [_rule("R1", 1, [{"fact": "user_input", "operator": "contains", "value": "effect"}])]
    assert match_rules({"user_input": "the effect is clear"}, rules) != []


# 10. in 命中（列表成员）
def test_qa_in_match():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "in", "value": ["address", "record", "conduct"]}])]
    assert match_rules({"word": "record"}, rules) != []


# 11. in 未命中
def test_qa_in_no_match():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "in", "value": ["address", "record"]}])]
    assert match_rules({"word": "present"}, rules) == []


# 12. 点号路径解析
def test_qa_dotpath():
    rules = [_rule("R1", 1, [{"fact": "context.error_type", "operator": "eq", "value": "FORM_ADV"}])]
    assert match_rules({"context": {"error_type": "FORM_ADV"}}, rules) != []


# 13. 点号路径缺失 -> 不命中
def test_qa_dotpath_missing():
    rules = [_rule("R1", 1, [{"fact": "context.error_type", "operator": "eq", "value": "FORM_ADV"}])]
    assert match_rules({"context": {}}, rules) == []


# 14. 多条件全部满足才命中（AND）
def test_qa_multi_and():
    rules = [_rule("R1", 1, [
        {"fact": "is_correct", "operator": "eq", "value": False},
        {"fact": "context.error_type", "operator": "eq", "value": "FORM_ADV"},
    ])]
    assert match_rules({"is_correct": False, "context": {"error_type": "FORM_ADV"}}, rules) != []
    assert match_rules({"is_correct": True, "context": {"error_type": "FORM_ADV"}}, rules) == []


# 15. 优先级排序 P1->P2->P3
def test_qa_priority_sort():
    rules = [
        _rule("P3", 3, [{"fact": "word", "operator": "eq", "value": "x"}]),
        _rule("P1", 1, [{"fact": "word", "operator": "eq", "value": "x"}]),
        _rule("P2", 2, [{"fact": "word", "operator": "eq", "value": "x"}]),
    ]
    ids = [r["rule_id"] for r in match_rules({"word": "x"}, rules)]
    assert ids == ["P1", "P2", "P3"]


# 16. 禁用规则被跳过
def test_qa_disabled_skipped():
    rules = [_rule("R1", 1, [{"fact": "word", "operator": "eq", "value": "x"}], enabled=False)]
    assert match_rules({"word": "x"}, rules) == []


if __name__ == "__main__":
    for n in range(1, 17):
        globals()[f"test_qa_{['eq_match','eq_no_match','ne_match','gt_match','gt_boundary','lt_match','gte_boundary','lte_match','contains_match','in_match','in_no_match','dotpath','dotpath_missing','multi_and','priority_sort','disabled_skipped'][n-1]}"]()
    print("[OK] test_rule_matcher.py 全部通过 (16 条 QA 用例)")
