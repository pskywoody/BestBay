# -*- coding: utf-8 -*-
"""SRS <-> 决策层 联调测试（Phase 5.2）。

验证：
  1) 词簇级联调度：命中 D001 -> adj_family 所有 family_nodes 进入复习队列
  2) 强制复习：S001 命中 -> address 未来 3 天每天出现 2 次
  3) 混淆对调度：C001 命中 -> affect & effect 同时入队
"""
import sys
import os
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend", "src"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import json
from rule_matcher import match_rules
from cascade_processor import process as cascade_process
from srs_scheduler import SM2Scheduler
from schedule_dispatch import apply_schedules


RULES = json.load(open(os.path.join(ROOT, "data", "rules_v1.json"), encoding="utf-8"))["rules"]


def _fixed_now(base):
    return lambda: base


def test_cluster_cascade_d001():
    base = datetime(2026, 8, 10, 9, 0, 0)
    s = SM2Scheduler(now=_fixed_now(base))
    # 构造 adj_family 词簇索引（形容词家族，对应当前 D001 的 schedule_cluster.target）
    s.register_cluster("adj_family", ["real", "quick", "careful"])
    fact = {
        "word": "real", "is_correct": False,
        "context": {"error_type": "POS_MISMATCH"},
        "dwell_time": 1000, "historical_behavior": {},
    }
    matched = match_rules(fact, RULES)
    merged = cascade_process(matched, fact, None)
    assert any(sch.get("kind") == "schedule_cluster" and sch.get("target") == "adj_family"
               for sch in merged["schedules"])
    apply_schedules(s, merged)
    due = {c.word for c in s.get_due_today()}
    assert {"real", "quick", "careful"}.issubset(due)


def test_force_review_s001():
    base = datetime(2026, 8, 10, 9, 0, 0)
    s = SM2Scheduler(now=_fixed_now(base))
    confusion_map = {"affect_effect": ["affect", "effect"]}
    fact = {"word": "address", "is_correct": False, "context": {},
            "dwell_time": 1000, "historical_behavior": {}}
    matched = match_rules(fact, RULES)
    merged = cascade_process(matched, fact, None)
    assert "S001" in [r["rule_id"] for r in matched]
    # 用 force_review 回调模拟引擎的 force_quiz 指令
    def do_force():
        s.force_review("address", days=3, daily=2)
    apply_schedules(s, merged, confusion_map=confusion_map, force_review_fn=do_force)
    for d in range(3):
        day = base + timedelta(days=d)
        assert s.forced_due_count("address", date=day) == 2


def test_confusion_pair_c001():
    base = datetime(2026, 8, 10, 9, 0, 0)
    s = SM2Scheduler(now=_fixed_now(base))
    confusion_map = {"affect_effect": ["affect", "effect"],
                     "adapt_adopt": ["adapt", "adopt"],
                     "quite_quiet": ["quite", "quiet"],
                     "lie_lay": ["lie", "lay"]}
    fact = {"word": "affect", "is_correct": False,
            "context": {"confusion_pair": "affect_effect"},
            "dwell_time": 1000, "historical_behavior": {}}
    matched = match_rules(fact, RULES)
    merged = cascade_process(matched, fact, None)
    apply_schedules(s, merged, confusion_map=confusion_map)
    due = {c.word for c in s.get_due_today()}
    assert {"affect", "effect"}.issubset(due)


if __name__ == "__main__":
    test_cluster_cascade_d001()
    test_force_review_s001()
    test_confusion_pair_c001()
    print("[OK] test_srs_integration.py 全部通过 (3 个用例)")
