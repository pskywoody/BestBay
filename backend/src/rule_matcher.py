# -*- coding: utf-8 -*-
"""
rule_matcher.py —— 决策层 模块1：规则匹配引擎
=============================================
参考《决策层规格说明书_V1.0.md》第 3.1 章。

- match_rules(fact, rules)：遍历所有规则，检查 conditions 是否全部匹配
- 支持 operator：eq / ne / gt / lt / gte / lte / contains / in
- 支持点号路径解析（如 context.pos_after -> fact["context"]["pos_after"]）
- 返回命中规则列表，按 priority 排序（P1 -> P2 -> P3）
"""
from typing import Any, Dict, List


class Operator:
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    LT = "lt"
    GTE = "gte"
    LTE = "lte"
    CONTAINS = "contains"
    IN = "in"


def resolve_path(data: Dict[str, Any], path: str) -> Any:
    """解析点号路径，如 'context.error_type'。不存在返回 None。"""
    keys = path.split(".")
    curr: Any = data
    for k in keys:
        if isinstance(curr, dict) and k in curr:
            curr = curr[k]
        else:
            return None
    return curr


def evaluate_condition(fact_value: Any, operator: str, cond_value: Any) -> bool:
    if fact_value is None and operator not in (Operator.EQ, Operator.NE):
        return False
    try:
        if operator == Operator.EQ:
            return fact_value == cond_value
        if operator == Operator.NE:
            return fact_value != cond_value
        if operator == Operator.GT:
            return fact_value > cond_value
        if operator == Operator.LT:
            return fact_value < cond_value
        if operator == Operator.GTE:
            return fact_value >= cond_value
        if operator == Operator.LTE:
            return fact_value <= cond_value
        if operator == Operator.CONTAINS:
            return cond_value in fact_value if hasattr(fact_value, "__contains__") else False
        if operator == Operator.IN:
            return fact_value in cond_value if hasattr(cond_value, "__contains__") else False
    except TypeError:
        return False
    return False


def match_rules(fact: Dict[str, Any], rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """返回按 priority 升序（P1->P2->P3）排序的命中规则列表。"""
    matched: List[Dict[str, Any]] = []
    for rule in rules:
        if not rule.get("enabled", True):
            continue
        conditions = rule.get("conditions", [])
        all_match = True
        for cond in conditions:
            fv = resolve_path(fact, cond["fact"])
            if not evaluate_condition(fv, cond["operator"], cond["value"]):
                all_match = False
                break
        if all_match:
            matched.append(rule)
    matched.sort(key=lambda r: r.get("priority", 3))
    return matched
