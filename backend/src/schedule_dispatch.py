# -*- coding: utf-8 -*-
"""
schedule_dispatch.py —— 决策层 schedules 指令 -> SM2Scheduler 执行桥
=============================================================
将 cascade_processor 输出的 merged_output["schedules"] 转译为对
SM2Scheduler 的调用，实现「词簇级联调度」与「强制复习」。
"""
from typing import Any, Dict, List, Optional


def _parse_delay(delay: Any) -> int:
    """把 delay 归一成「天」整数。支持 int 或字符串 '4h'/'1d'。"""
    if isinstance(delay, int):
        return delay
    if isinstance(delay, str):
        delay = delay.strip().lower()
        if delay.endswith("h"):
            return max(0, round(int(delay[:-1]) / 24))
        if delay.endswith("d"):
            return int(delay[:-1])
        try:
            return int(delay)
        except ValueError:
            return 0
    return 0


def apply_schedules(scheduler, merged_output: Dict[str, Any],
                    confusion_map: Optional[Dict[str, List[str]]] = None,
                    force_review_fn=None) -> List[str]:
    """执行引擎下发的调度指令，返回被入队的词列表。"""
    enqueued: List[str] = []
    for s in merged_output.get("schedules", []):
        kind = s.get("kind")
        target = s.get("target")
        delay = _parse_delay(s.get("delay", 0))
        if kind == "schedule_word":
            scheduler.schedule_word(target, delay)
            enqueued.append(target)
        elif kind == "schedule_cluster":
            for c in scheduler.schedule_cluster(target, delay):
                enqueued.append(c.word)
        elif kind == "schedule_confusion_pair":
            words = (confusion_map or {}).get(target, [target])
            for w in words:
                scheduler.schedule_word(w, delay)
                enqueued.append(w)
    # force_quiz：调用方传入 force_review 回调以执行高频复习
    if force_review_fn and merged_output.get("ui_trigger", {}).get("force_quiz"):
        force_review_fn()
    return enqueued
