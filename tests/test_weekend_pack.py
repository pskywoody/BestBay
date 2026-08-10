# -*- coding: utf-8 -*-
"""WeekendPack 单元测试。"""
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from weekend_pack import WeekendPackGenerator, risk_score
from srs_scheduler import SM2Scheduler


def fixed_now_factory(base: datetime):
    def now():
        return base
    return now


def test_risk_score():
    # 间隔大、错多对 -> 风险高
    assert risk_score(10, 3, 1) == 10 * (1 + 3 / 1)
    assert risk_score(1, 0, 5) == 1 * (1 + 0 / 5)
    # total_correct=0 时分母兜底为 1
    assert risk_score(5, 2, 0) == 5 * (1 + 2 / 1)


def test_should_trigger_saturday():
    wpg = WeekendPackGenerator(now=fixed_now_factory(datetime(2026, 8, 8, 7, 0, 0)))  # 周六
    assert wpg.should_trigger() is True
    wpg2 = WeekendPackGenerator(now=fixed_now_factory(datetime(2026, 8, 8, 5, 0, 0)))  # 周六 05:00
    assert wpg2.should_trigger() is False
    wpg3 = WeekendPackGenerator(now=fixed_now_factory(datetime(2026, 8, 9, 7, 0, 0)))  # 周日
    assert wpg3.should_trigger() is False


def test_build_pack_top50_and_sort():
    base = datetime(2026, 8, 8, 9, 0, 0)  # 周六
    now_fn = fixed_now_factory(base)
    s = SM2Scheduler(now=now_fn)
    # 制造若干候选：本周内到期、且有错误
    c_high = s.register_card("a", "c0001")
    c_high.interval = 30; c_high.total_wrong = 5; c_high.total_correct = 1; c_high.due_date = base - timedelta(days=1); c_high.last_result = "stuck"
    c_low = s.register_card("b", "c0002")
    c_low.interval = 2; c_low.total_wrong = 0; c_low.total_correct = 4; c_low.due_date = base - timedelta(days=1); c_low.last_result = "known"
    c_future = s.register_card("c", "c0003")
    c_future.interval = 1; c_future.due_date = base + timedelta(days=10)  # 不在本周
    wpg = WeekendPackGenerator(now=now_fn, top_n=50)
    pack = wpg.build_pack(list(s.cards.values()), now=base)
    assert len(pack) == 2  # c_future 被排除
    assert pack[0].word == "a"  # 风险更高，排在前


def test_qualified_pomodoro():
    wpg = WeekendPackGenerator()
    assert wpg.is_qualified() is False
    wpg.mark_pomodoro()
    assert wpg.is_qualified() is False
    wpg.mark_pomodoro()
    assert wpg.is_qualified() is True
    assert wpg.is_qualified(pomodoros=3) is True
    assert wpg.is_qualified(pomodoros=1) is False


if __name__ == "__main__":
    test_risk_score()
    test_should_trigger_saturday()
    test_build_pack_top50_and_sort()
    test_qualified_pomodoro()
    print("[OK] test_weekend_pack.py 全部通过 (4 个用例)")
