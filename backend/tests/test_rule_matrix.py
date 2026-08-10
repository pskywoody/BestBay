# -*- coding: utf-8 -*-
"""
test_rule_matrix.py —— S/C/P/D 全量规则矩阵测试（端到端，打真实运行中的后端）

运行方式（项目根目录）：
    python backend/tests/test_rule_matrix.py

设计：在用户提供的用例矩阵基础上，补充硬性断言（rules 命中、弹窗、标签、调度），
使结果“可复现、可判定”，而非仅打印。断言采用子集匹配：只校验用户期望出现的项，
并在报告中标注“额外命中”的规则（如 S001 多音词对 address 的强制复习）。
"""
import sys
import requests

BASE_URL = "http://localhost:8000/api/v1/engine/judge"


# 用例设计矩阵（字段对齐引擎契约：dwell_time_ms / user_answer / correct_answer）
test_cases = [
    {
        "name": "TC-01: P001 强诊断弹窗 (停留超时+做错)",
        "payload": {
            "current_word": "address",
            "correct_answer": "address",
            "user_answer": "addres",
            "dwell_time_ms": 4500,
            "is_correct": False,
            "context": {"error_type": "SPELLING_ERROR"},
        },
        "expect": {
            "popup": True,
            "popup_style": "diagnostic_red",
            "rules_must": ["P001", "S001"],   # S001 因 word=address 一并命中
            "rules_must_not": [],
            "tags_must": ["高频卡壳待观察", "多音词待巩固"],
            "diag_must_contain": "犹豫",
            "schedules_must": [("schedule_word", "address")],
            "force_quiz": True,
        },
    },
    {
        "name": "TC-02: C 类混淆词链 (adopt vs adapt)",
        "payload": {
            "current_word": "adopt",
            "correct_answer": "adapt",
            "user_answer": "adopt",
            "dwell_time_ms": 1500,
            "is_correct": False,
            "context": {"error_type": "CONFUSION_PAIR"},
        },
        "expect": {
            "popup": False,
            "popup_style": None,
            "rules_must": ["C002"],
            "rules_must_not": [],
            "tags_must": ["adapt_adopt混淆"],
            "diag_must_contain": None,
            "schedules_must": [("schedule_confusion_pair", "adapt_adopt")],
            "force_quiz": None,
        },
    },
    {
        "name": "TC-03: D 类词性转换与词簇调度 (形容词家族)",
        "payload": {
            "current_word": "competitive",
            "correct_answer": "competitively",
            "user_answer": "competitive",
            "dwell_time_ms": 2000,
            "is_correct": False,
            "context": {"error_type": "POS_MISMATCH", "pos_before": "adv", "pos_after": "adj"},
        },
        "expect": {
            "popup": True,
            "popup_style": "diagnostic_red",
            "rules_must": ["D001"],
            "rules_must_not": [],
            "tags_must": ["形副转换薄弱"],
            "diag_must_contain": "adj",   # {{context.pos_after}} 解析
            "schedules_must": [("schedule_cluster", "adj_family")],
            "force_quiz": None,
        },
    },
    {
        "name": "TC-04: S 类行为规则 (犹豫但做对) + P001 阈值 3000ms",
        "payload": {
            "current_word": "address",
            "correct_answer": "address",
            "user_answer": "address",
            "dwell_time_ms": 3500,
            "is_correct": True,
            "context": {},
        },
        "expect": {
            # 阈值降到 3000ms 后，3500ms 命中 P001 -> 触发犹豫提示（做对故绿弹窗）
            "popup": True,
            "popup_style": "diagnostic_green",
            "rules_must": ["S001", "P001"],
            "rules_must_not": [],
            "tags_must": ["多音词待巩固", "高频卡壳待观察"],
            "diag_must_contain": "犹豫",
            "schedules_must": [("schedule_word", "address")],
            "force_quiz": True,
        },
    },
    {
        "name": "TC-05: G001 非谓语·to do (want/decide 类)",
        "payload": {
            "current_word": "want",
            "dwell_time_ms": 1000,
            "is_correct": False,
            "context": {"error_type": "WRONG_VERB_FORM", "verb_trigger": "want"},
        },
        "expect": {
            "popup": True,
            "popup_style": "diagnostic_red",
            "rules_must": ["G001"],
            "rules_must_not": ["D001", "C001", "P001", "S001"],
            "tags_must": ["非谓语to_do薄弱"],
            "diag_must_contain": "to do",
            "schedules_must": [("schedule_cluster", "to_do_family")],
            "force_quiz": None,
        },
    },
    {
        "name": "TC-06: G005 时态·主将从现",
        "payload": {
            "current_word": "if",
            "dwell_time_ms": 1000,
            "is_correct": False,
            "context": {"error_type": "TENSE_ERROR", "main_clause_tense": "future", "sub_clause_type": "time"},
        },
        "expect": {
            "popup": True,
            "popup_style": "diagnostic_red",
            "rules_must": ["G005"],
            "rules_must_not": ["D001", "C001", "P001", "S001", "D003"],
            "tags_must": ["时态主将从现薄弱"],
            "diag_must_contain": "主将从现",
            "schedules_must": [("schedule_cluster", "tense_family")],
            "force_quiz": None,
        },
    },
]


def check_case(tc, results):
    name = tc["name"]
    expect = tc["expect"]
    print(f"\n▶ {name}")
    try:
        res = requests.post(BASE_URL, json=tc["payload"], timeout=10)
        assert res.status_code == 200, f"HTTP {res.status_code}"
        data = res.json()
        matched = data.get("matched_rules", [])
        out = data.get("merged_output", {})
        ui = out.get("ui_trigger", {})
        tags = out.get("tags", [])
        diag = out.get("primary_diagnosis", "")
        schedules = [(s.get("kind"), s.get("target")) for s in out.get("schedules", [])]

        print(f"  命中规则 : {matched}")
        print(f"  诊断文案 : {diag}")
        print(f"  标签列表 : {tags}")
        print(f"  调度列表 : {schedules}")
        print(f"  弹窗     : show_popup={ui.get('show_popup')}, style={ui.get('popup_style')}, force_quiz={ui.get('force_quiz')}")

        # --- 断言 ---
        for r in expect["rules_must"]:
            assert r in matched, f"期望命中 {r}，实际 {matched}"
        for r in expect["rules_must_not"]:
            assert r not in matched, f"不应命中 {r}，实际 {matched}"
        if expect["popup"] is not None:
            assert ui.get("show_popup") == expect["popup"], f"弹窗期望 {expect['popup']}，实际 {ui.get('show_popup')}"
        if expect["popup_style"] is not None:
            assert ui.get("popup_style") == expect["popup_style"], f"弹窗样式期望 {expect['popup_style']}"
        for t in expect["tags_must"]:
            assert t in tags, f"期望标签 {t}，实际 {tags}"
        if expect["diag_must_contain"]:
            assert expect["diag_must_contain"] in diag, f"诊断文案应含 '{expect['diag_must_contain']}'"
        for kind, target in expect["schedules_must"]:
            assert (kind, target) in schedules, f"期望调度 ({kind},{target})，实际 {schedules}"
        if expect["force_quiz"] is not None:
            assert ui.get("force_quiz") == expect["force_quiz"], f"force_quiz 期望 {expect['force_quiz']}"

        print("  ✅ PASS")
        results["passed"] += 1
    except AssertionError as e:
        print(f"  ❌ FAIL: {e}")
        results["failed"] += 1
        results["fails"].append((name, str(e)))
    except Exception as e:
        print(f"  ❌ ERROR: {e}")
        results["failed"] += 1
        results["fails"].append((name, str(e)))


def run_suite():
    print("=" * 64)
    print("🚀 决策层 S/C/P/D 全量规则矩阵测试（端到端）")
    print("=" * 64)
    results = {"passed": 0, "failed": 0, "fails": []}
    for tc in test_cases:
        check_case(tc, results)
    print("\n" + "=" * 64)
    print(f"✅ 通过 {results['passed']} / ❌ 失败 {results['failed']}  (共 {len(test_cases)} 个用例)")
    if results["fails"]:
        print("\n失败明细：")
        for n, msg in results["fails"]:
            print(f"  - {n}: {msg}")
        sys.exit(1)
    print("=" * 64)


if __name__ == "__main__":
    run_suite()
