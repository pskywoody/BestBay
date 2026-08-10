# -*- coding: utf-8 -*-
"""G 类语法规则端到端触发测试（Req F 收尾）。

通过真实 judge API 验证 G001-G006 在对应 context.* 下均可被触发，
与其对应的语法锚点词簇(word_clusters_extended.json 中 g001_anchor..g006_anchor)
所携带的 error_type/trigger_word 一致。
"""
import sys
import os
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = "http://localhost:8000/api/v1/engine/judge"

CASES = [
    ("G001", {"error_type": "WRONG_VERB_FORM", "verb_trigger": "want"}),
    ("G002", {"error_type": "WRONG_VERB_FORM", "verb_trigger": "enjoy"}),
    ("G003", {"error_type": "RELATIVE_CLAUSE_ERROR", "clause_missing": "subject"}),
    ("G004", {"error_type": "RELATIVE_CLAUSE_ERROR", "sentence_complete": True}),
    ("G005", {"error_type": "TENSE_ERROR", "main_clause_tense": "future", "sub_clause_type": "time"}),
    ("G006", {"error_type": "SUBJUNCTIVE_ERROR", "trigger_word": "wish"}),
]


def judge(ctx):
    payload = {
        "current_word": "grammar_probe",
        "user_input": "x",
        "action_type": "answer_submit",
        "dwell_time_ms": 500,
        "is_correct": False,
        "context": ctx,
    }
    r = requests.post(BASE, json=payload, timeout=10)
    assert r.status_code == 200, f"HTTP {r.status_code}: {r.text}"
    return r.json()


def main():
    passed = 0
    for rule_id, ctx in CASES:
        resp = judge(ctx)
        hit = resp.get("matched_rules", [])
        ok = rule_id in hit
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"{status}  {rule_id}: context={ctx} -> 命中 {hit}")
        passed += 1 if ok else 0
    print(f"\n{'✅' if passed == len(CASES) else '❌'} G 类触发: {passed}/{len(CASES)}")
    assert passed == len(CASES), "存在未触发的 G 类规则"
    print("[OK] test_grammar_rules.py 全部通过 (6 个用例)")


if __name__ == "__main__":
    main()
