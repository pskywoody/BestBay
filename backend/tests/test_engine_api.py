# -*- coding: utf-8 -*-
"""engine API 集成测试 —— POST /api/v1/engine/judge。"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from fastapi.testclient import TestClient
import main as engine_main


client = TestClient(engine_main.app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["rules_loaded"] == 23  # 17 原规则 + G001-G006 语法规则


def test_judge_form_adv():
    payload = {
        "session_id": "s1", "user_id": "u1", "word": "real",
        "action_type": "stuck", "dwell_time": 1200,
        "context": {"error_type": "POS_MISMATCH", "pos_after": "形容词"},
        "historical_behavior": {"repeated_errors": 0, "total_correct": 5},
    }
    r = client.post("/api/v1/engine/judge", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert "D001" in body["matched_rules"]
    assert body["merged_output"]["ui_trigger"]["show_popup"] is True
    assert "形容词" in body["merged_output"]["primary_diagnosis"]


def test_judge_dwell_p001():
    payload = {
        "word": "record", "action_type": "known", "dwell_time": 5200,
        "context": {}, "historical_behavior": {"repeated_errors": 0, "total_correct": 5},
    }
    r = client.post("/api/v1/engine/judge", json=payload)
    body = r.json()
    assert "P001" in body["matched_rules"]
    # P001 现为主诊断（强弹窗），犹豫文案进入 primary_diagnosis
    assert "犹豫" in body["merged_output"]["primary_diagnosis"]
    assert body["merged_output"]["ui_trigger"]["show_popup"] is True


def test_judge_confusion_c001():
    payload = {
        "word": "affect", "action_type": "stuck", "dwell_time": 1000,
        "context": {"confusion_pair": "affect_effect"}, "historical_behavior": {},
    }
    r = client.post("/api/v1/engine/judge", json=payload)
    body = r.json()
    assert "C001" in body["matched_rules"]
    assert any("affect" in s.get("target", "") for s in body["merged_output"]["schedules"])


def test_judge_polytone_s001():
    payload = {
        "word": "address", "action_type": "stuck", "dwell_time": 1000,
        "context": {}, "historical_behavior": {},
    }
    r = client.post("/api/v1/engine/judge", json=payload)
    body = r.json()
    assert "S001" in body["matched_rules"]
    assert body["merged_output"]["ui_trigger"]["force_quiz"] is True


def test_judge_no_match():
    payload = {
        "word": "xyz", "action_type": "known", "dwell_time": 300,
        "context": {"error_type": "NONE"}, "historical_behavior": {},
    }
    r = client.post("/api/v1/engine/judge", json=payload)
    body = r.json()
    assert body["status"] == "ok"
    assert body["matched_rules"] == []


if __name__ == "__main__":
    test_health()
    test_judge_form_adv()
    test_judge_dwell_p001()
    test_judge_confusion_c001()
    test_judge_polytone_s001()
    test_judge_no_match()
    print("[OK] test_engine_api.py 全部通过 (6 个用例)")
