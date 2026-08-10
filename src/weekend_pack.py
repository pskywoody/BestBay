# -*- coding: utf-8 -*-
"""
WeekendPack —— 周末急救包生成器
================================
参考《学习层SRS规格说明书_V1.0.md》第 5 章。

- 每周六 06:00 自动触发（系统时间判断）
- 抓取本周应复习但未复习的卡片，按「遗忘风险」排序
  遗忘风险 = interval_days * (1 + total_wrong / max(1, total_correct))
- 取前 50 个高风险卡片，生成 weekend_pack 队列
- 用户必须完成至少 2 个番茄轮（25 分钟刷词 + 5 分钟战报），系统才判定「本周任务达标」
"""
from datetime import datetime, timedelta
from typing import Callable, List, Optional

POMODORO_TARGET = 2
TOP_N = 50


def risk_score(interval_days: int, total_wrong: int, total_correct: int) -> float:
    return interval_days * (1 + total_wrong / max(1, total_correct))


class WeekendPackGenerator:
    def __init__(self, now: Optional[Callable[[], datetime]] = None, top_n: int = TOP_N):
        self._now = now or datetime.now
        self.top_n = top_n
        self._pomodoros = 0

    # ---------------- 触发判断 ----------------
    def is_saturday(self, now: Optional[datetime] = None) -> bool:
        return (now or self._now()).weekday() == 5  # 周六 = 5

    def should_trigger(self, now: Optional[datetime] = None) -> bool:
        t = now or self._now()
        return t.weekday() == 5 and t.hour >= 6  # 周六 06:00 起触发

    # ---------------- 候选筛选 ----------------
    def _week_start(self, now: datetime) -> datetime:
        # 本周一 00:00（含周六当天）
        monday = now - timedelta(days=now.weekday())
        return monday.replace(hour=0, minute=0, second=0, microsecond=0)

    def _is_candidate(self, card, week_start: datetime) -> bool:
        due_this_week = card.due_date >= week_start
        not_reviewed = (card.last_result == "" ) or (card.total_wrong > 0)
        return due_this_week and not_reviewed

    # ---------------- 构建急救包 ----------------
    def build_pack(self, cards, now: Optional[datetime] = None) -> List:
        now = now or self._now()
        week_start = self._week_start(now)
        cands = [c for c in cards if self._is_candidate(c, week_start)]
        cands.sort(key=lambda c: risk_score(c.interval, c.total_wrong, c.total_correct),
                   reverse=True)
        return cands[: self.top_n]

    # ---------------- 番茄钟 / 达标判定 ----------------
    def mark_pomodoro(self) -> int:
        self._pomodoros += 1
        return self._pomodoros

    def reset_pomodoros(self):
        self._pomodoros = 0

    def is_qualified(self, pomodoros: Optional[int] = None) -> bool:
        p = self._pomodoros if pomodoros is None else pomodoros
        return p >= POMODORO_TARGET
