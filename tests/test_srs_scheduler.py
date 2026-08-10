# -*- coding: utf-8 -*-
"""SM2Scheduler 单元测试 —— 覆盖 SM-2 核心逻辑与调度方法。"""
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from srs_scheduler import SM2Scheduler, Card, EF_FLOOR


def fixed_now_factory(base: datetime):
    state = {"t": base}
    def now():
        return state["t"]
    return now, state


def test_sm2_known_progression():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, _ = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    c = s.register_card("affect", "c0001")
    s.calculate_interval(c, "known")   # n0 -> interval 1, EF 2.6
    assert c.interval == 1
    assert abs(c.ease_factor - 2.6) < 1e-6
    assert c.due_date == base + timedelta(days=1)
    s.calculate_interval(c, "known")   # n1 -> interval 6
    assert c.interval == 6
    assert abs(c.ease_factor - 2.7) < 1e-6
    s.calculate_interval(c, "known")   # n2 -> interval = round(6 * EF_before_update=2.7) = 16
    assert c.interval == 16
    assert abs(c.ease_factor - 2.8) < 1e-6
    assert c.repetitions == 3
    assert c.total_correct == 3


def test_sm2_stuck_resets():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, _ = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    c = s.register_card("effect")
    s.calculate_interval(c, "known")
    s.calculate_interval(c, "known")
    assert c.repetitions == 2
    s.calculate_interval(c, "stuck")   # 卡壳 -> 重置
    assert c.repetitions == 0
    assert c.interval == 1
    assert c.total_wrong == 1


def test_ease_factor_floor():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, state = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    c = s.register_card("record")
    for _ in range(10):
        s.calculate_interval(c, "stuck")  # 持续卡壳会压低 EF
    assert c.ease_factor >= EF_FLOOR


def test_get_due_today():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, _ = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    s.schedule_word("a", delay=0)     # 今天到期
    s.schedule_word("b", delay=3)     # 3 天后
    due = s.get_due_today()
    words = {c.word for c in due}
    assert "a" in words
    assert "b" not in words


def test_schedule_cluster():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, _ = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    s.register_cluster("adj_family", ["real", "quick", "careful"])
    cards = s.schedule_cluster("adj_family", delay=1)
    assert len(cards) == 3
    for c in cards:
        assert c.due_date == base + timedelta(days=1)


def test_force_review_daily():
    base = datetime(2026, 8, 10, 9, 0, 0)
    now_fn, _ = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    slots = s.force_review("address", days=3, daily=2)
    assert len(slots) == 6  # 3 天 × 2 次
    # 第 0/1/2 天，强制复习槽每天应出现 2 次
    for d in range(3):
        day = base + timedelta(days=d)
        assert s.forced_due_count("address", date=day) == 2
        due = s.get_due_today(date=day)
        assert any(c.word == "address" for c in due)


if __name__ == "__main__":
    test_sm2_known_progression()
    test_sm2_stuck_resets()
    test_ease_factor_floor()
    test_get_due_today()
    test_schedule_cluster()
    test_force_review_daily()
    print("[OK] test_srs_scheduler.py 全部通过 (6 个用例)")
