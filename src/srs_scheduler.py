# -*- coding: utf-8 -*-
"""
SM2Scheduler —— 学习层 SRS 调度器（SM-2 算法）
================================================
参考《学习层SRS规格说明书_V1.0.md》第 4 章。

方法：
  - calculate_interval(card, result) : 根据用户反馈(认识/卡壳)更新 interval / ease_factor
  - get_due_today(date=None)         : 返回今日到期卡片（含强制复习槽）
  - schedule_word(word, delay)       : 单个词放入复习队列
  - schedule_cluster(cluster_id, delay): 词簇所有 family_nodes 批量入队
  - force_review(word, days, daily)  : 强制高频复习（连续 days 天，每天 daily 次）

可注入 now 提供器以便单元测试（默认 datetime.now）。
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional


class Card:
    def __init__(self, word: str, cluster_id: str = "", due_date: Optional[datetime] = None):
        self.word = word
        self.cluster_id = cluster_id
        self.ease_factor = 2.5          # EF，SM-2 初始值
        self.interval = 0               # 当前复习间隔（天）
        self.repetitions = 0            # 连续答对次数 n
        self.due_date = due_date or datetime.now()
        self.total_correct = 0
        self.total_wrong = 0
        self.last_result = ""           # "known" / "stuck"

    def to_dict(self) -> dict:
        return {
            "word": self.word,
            "cluster_id": self.cluster_id,
            "ease_factor": round(self.ease_factor, 4),
            "interval": self.interval,
            "repetitions": self.repetitions,
            "due_date": self.due_date.isoformat(),
            "total_correct": self.total_correct,
            "total_wrong": self.total_wrong,
        }


# 反馈 -> SM-2 质量分（q）
QUALITY = {"known": 5, "stuck": 2}
EF_FLOOR = 1.3


class SM2Scheduler:
    def __init__(self, cluster_index: Optional[Dict[str, List[str]]] = None,
                 now: Optional[Callable[[], datetime]] = None):
        self.cards: Dict[str, Card] = {}
        self.cluster_index: Dict[str, List[str]] = cluster_index or {}
        self.forced: Dict[str, List[datetime]] = {}
        self._now = now or datetime.now

    # ---------------- 注册 ----------------
    def register_card(self, word: str, cluster_id: str = "", due_date: Optional[datetime] = None) -> Card:
        if word not in self.cards:
            self.cards[word] = Card(word, cluster_id, due_date or self._now())
        return self.cards[word]

    # ---------------- 核心：SM-2 ----------------
    def calculate_interval(self, card: Card, result: str) -> Card:
        """根据反馈更新卡片的 interval / ease_factor / repetitions / due_date。"""
        q = QUALITY.get(result, 2)
        if result == "known":
            card.total_correct += 1
        else:
            card.total_wrong += 1

        if q < 3:
            # 答错（卡壳）：重置学习序列，最短间隔重来
            card.repetitions = 0
            card.interval = 1
        else:
            if card.repetitions == 0:
                card.interval = 1
            elif card.repetitions == 1:
                card.interval = 6
            else:
                card.interval = round(card.interval * card.ease_factor)
            card.repetitions += 1

        # 更新 EF
        card.ease_factor = card.ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
        if card.ease_factor < EF_FLOOR:
            card.ease_factor = EF_FLOOR

        card.due_date = self._now() + timedelta(days=card.interval)
        card.last_result = result
        return card

    # ---------------- 入队 ----------------
    def schedule_word(self, word: str, delay: int = 0, cluster_id: str = "") -> Card:
        card = self.register_card(word, cluster_id)
        card.due_date = self._now() + timedelta(days=delay)
        return card

    def schedule_cluster(self, cluster_id: str, delay: int = 0) -> List[Card]:
        words = self.cluster_index.get(cluster_id, [])
        if not words and cluster_id:
            # 回退：若该 cluster_id 下已注册过卡片，则全部延期
            words = [w for w, c in self.cards.items() if c.cluster_id == cluster_id]
        scheduled = []
        for w in words:
            scheduled.append(self.schedule_word(w, delay, cluster_id))
        return scheduled

    # ---------------- 强制高频 ----------------
    def force_review(self, word: str, days: int = 3, daily: int = 2) -> List[datetime]:
        """未来 days 天，每天 daily 次强制出现。返回生成的复习槽时间列表。"""
        self.register_card(word)
        base = self._now()
        slots: List[datetime] = []
        for d in range(days):
            day_start = (base + timedelta(days=d)).replace(hour=8, minute=0, second=0, microsecond=0)
            for k in range(daily):
                # 当天均匀分布 daily 个槽
                offset = timedelta(hours=(24 / daily) * k) if daily > 1 else timedelta(0)
                slots.append(day_start + offset)
        self.forced.setdefault(word, []).extend(slots)
        return slots

    # ---------------- 查询 ----------------
    def get_due_today(self, date: Optional[datetime] = None) -> List[Card]:
        today = (date or self._now()).date()
        due: List[Card] = []
        for w, c in self.cards.items():
            if c.due_date.date() <= today:
                due.append(c)
        # 强制复习槽：按日期匹配，每天 daily 次
        for w, slots in self.forced.items():
            for dt in slots:
                if dt.date() == today:
                    due.append(self.cards[w])
        return due

    def forced_due_count(self, word: str, date: Optional[datetime] = None) -> int:
        """返回某词在指定日期的「强制复习槽」数量（即 force_review 产生的每日出现次数）。"""
        today = (date or self._now()).date()
        return sum(1 for dt in self.forced.get(word, []) if dt.date() == today)

    # ---------------- 工具 ----------------
    def register_cluster(self, cluster_id: str, words: List[str]):
        self.cluster_index[cluster_id] = words
        for w in words:
            self.register_card(w, cluster_id)
