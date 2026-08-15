"""candidate_selection_adapter.py — M5 候选选择适配层（Wave 1，Vocab MVP）。

职责：极薄 MVP candidate policy，替代 next_best_task 域内顺序取题。
按 `New + Due + Fuzzy/Unknown + Known confusion partner` 挑 N 词。

🔴 硬约束（PO LOCKED）：
  * 不创建第二套 Student Model；已有 Student State 单一来源。
  * 只从既有 `StudentModel` / `MisconceptionMemory` 读状态；
    自己**不定义**任何掌握度 / EMA / mastery / word_state / priority 字段。
  * 完全一致式、确定性：相同 (model, index) 必得相同候选集。
"""
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from student_model.profile import RETRIEVAL_RISK_THRESHOLD

# 阈值（仅用于读已有状态后做「是否纳入候选」的判定，非新状态字段）
WEAK_MASTERY = 0.6
KNOWN_MASTERY = 0.8

VOCAB_PREFIX = "vocab::"


def _topic(word: str) -> str:
    return f"{VOCAB_PREFIX}{word}"


def word_status(model, word: str, today: Optional[str] = None) -> str:
    """读既有模型，返回该词的状态标签（new/weak/due/known）。只读，不改模型。"""
    today = today or datetime.now().date().isoformat()
    topic = _topic(word)
    mp = model.knowledge_mastery.get(topic)
    if mp is None:
        return "new"
    fp = model.forgetting_curve.get(topic)
    retr = fp.retrievability(today) if fp else 1.0
    if retr < RETRIEVAL_RISK_THRESHOLD:
        return "due"
    if mp.mastery < WEAK_MASTERY:
        return "weak"
    if mp.mastery >= KNOWN_MASTERY:
        return "known"
    return "weak"  # 0.6 <= mastery < 0.8 仍判 weak（需巩固）


def select_today_set(model, index, n: int, today: Optional[str] = None) -> List[str]:
    """从既有 StudentModel 读状态，确定性挑选今日 N 词。

    优先级（确定性）：weak/due 优先 -> 其易混搭档 -> 其余 new。
    """
    today = today or datetime.now().date().isoformat()

    weak: List[str] = []
    new: List[str] = []
    for w in index.words:
        st = word_status(model, w, today)
        if st in ("weak", "due"):
            weak.append(w)
        elif st == "new":
            new.append(w)
        # known 词不主动纳入（除非作为易混搭档）

    # 易混搭档：weak/due 词的 partner 若已知，纳入以做对比巩固
    partners: List[str] = []
    for w in weak:
        p = index.partner_of(w)
        if p and p not in weak and p not in partners:
            partners.append(p)

    # 去重保序
    seen = set()
    ordered: List[str] = []
    for w in weak + partners + new:
        if w not in seen:
            seen.add(w)
            ordered.append(w)
        if len(ordered) >= n:
            break

    return ordered[:n]


def status_snapshot(model, index, today: Optional[str] = None) -> Dict[str, str]:
    """返回全部 index 词的状态快照（用于 before/after 证据，只读）。"""
    return {w: word_status(model, w, today) for w in index.words}
