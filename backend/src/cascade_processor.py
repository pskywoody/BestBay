# -*- coding: utf-8 -*-
"""
cascade_processor.py —— 决策层 模块2：分层决断链（Cascade Processor）
===============================================================
参考《决策层规格说明书_V1.0.md》第 3.2 章。

分组处理 P1 / P2 / P3：
  - P1：取第一条作为 primary_diagnosis（强弹窗主诊断）
  - P2：追加 tags 和 schedules，不覆盖 P1
  - P3：追加 secondary_diagnosis（底部状态栏），不弹窗
"""
import re
from typing import Any, Dict, List

from rule_matcher import resolve_path


class VariableResolver:
    """模块3：变量解析器（占位符替换）"""
    PLACEHOLDERS = ["current_word", "correct_answer", "target_word", "confusion_pair_partner"]

    @staticmethod
    def resolve(template: str, fact: Dict[str, Any], knowledge_base: Any = None) -> str:
        if not template:
            return ""
        result = template
        # 1) 已知别名
        mapping = {
            "{{current_word}}": fact.get("current_word"),
            "{{correct_answer}}": fact.get("correct_answer"),
            "{{target_word}}": fact.get("word"),
        }
        for ph, val in mapping.items():
            if ph in result and val is not None:
                result = result.replace(ph, str(val))
        # 2) confusion_pair_partner（依赖知识库）
        if "{{confusion_pair_partner}}" in result and knowledge_base is not None:
            partner = knowledge_base.get_confusion_partner(fact.get("word"))
            if partner is not None:
                result = result.replace("{{confusion_pair_partner}}", partner)
        # 3) 任意 {{dotted.path}} 走通用路径解析（如 {{context.pos_after}}）
        def _repl(m: "re.Match") -> str:
            path = m.group(1)
            val = resolve_path(fact, path)
            return str(val) if val is not None else m.group(0)

        result = re.sub(r"\{\{([^}]+)\}\}", _repl, result)
        return result


def _gather_schedules(rule: Dict[str, Any], fact: Dict[str, Any],
                      knowledge_base: Any = None) -> List[Dict[str, Any]]:
    out = []
    for key in ("schedule_word", "schedule_cluster", "schedule_confusion_pair"):
        item = rule.get("conclusions", {}).get(key)
        if item:
            item = dict(item)
            # 解析 target 中的占位符（如 P001 的 {{target_word}}）
            if isinstance(item.get("target"), str) and "{{" in item["target"]:
                item["target"] = VariableResolver.resolve(item["target"], fact, knowledge_base)
            item["kind"] = key
            out.append(item)
    return out


def process(matched_rules: List[Dict[str, Any]], fact: Dict[str, Any],
            knowledge_base: Any = None) -> Dict[str, Any]:
    p1 = [r for r in matched_rules if r.get("priority") == 1]
    p2 = [r for r in matched_rules if r.get("priority") == 2]
    p3 = [r for r in matched_rules if r.get("priority") == 3]

    tags: List[str] = []
    schedules: List[Dict[str, Any]] = []
    primary_diag = ""
    secondary: List[str] = []
    show_popup = False
    popup_style = "none"
    force_quiz = False
    add_to_weekend_pack = False

    # --- P1：主诊断 + 强弹窗（D 类诊断 / P001 犹豫）---
    if p1:
        top = p1[0]
        diag = top.get("conclusions", {}).get("show_diagnosis")
        if diag:
            primary_diag = VariableResolver.resolve(diag.get("text", ""), fact, knowledge_base)
        show_popup = True
        popup_style = "diagnostic_red" if not fact.get("is_correct", True) else "diagnostic_green"
        if top.get("conclusions", {}).get("add_tag"):
            tags.append(top["conclusions"]["add_tag"])
        schedules.extend(_gather_schedules(top, fact, knowledge_base))

    # --- P2：追加标签与调度（S 类多音词强制复习）---
    for r in p2:
        concl = r.get("conclusions", {})
        if concl.get("add_tag"):
            tags.append(concl["add_tag"])
        if concl.get("force_quiz"):
            force_quiz = True
        schedules.extend(_gather_schedules(r, fact, knowledge_base))

    # --- P3：追加状态栏次诊断（C 类混淆对 / P002 / P003，不弹窗）---
    for r in p3:
        concl = r.get("conclusions", {})
        diag = concl.get("show_diagnosis")
        if diag:
            secondary.append(VariableResolver.resolve(diag.get("text", ""), fact, knowledge_base))
        if concl.get("add_tag"):
            tags.append(concl["add_tag"])
        if concl.get("add_to_weekend_pack"):
            add_to_weekend_pack = True
        schedules.extend(_gather_schedules(r, fact, knowledge_base))

    final_diagnosis = primary_diag
    if secondary:
        sec_text = " | ".join(secondary)
        final_diagnosis = f"{primary_diag} | {sec_text}" if primary_diag else sec_text

    # 标签去重
    dedup_tags = list(dict.fromkeys(tags))

    return {
        "diagnosis_text": final_diagnosis,
        "primary_diagnosis": primary_diag,
        "secondary_diagnosis": " | ".join(secondary),
        "tags": dedup_tags,
        "schedules": schedules,
        "ui_trigger": {
            "show_popup": show_popup,
            "popup_style": popup_style,
            "force_quiz": force_quiz,
            "add_to_weekend_pack": add_to_weekend_pack,
        },
    }
