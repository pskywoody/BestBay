"""weak_signal.py — M6 Weak-Signal Trigger (Wave 2, Vocab MVP).

职责：从既有 StudentModel 读状态，产出「弱信号」词集（weak / due），
即那些掌握度偏低或记忆可提取性跌破阈值的 vocab 词。该集合作为候选选择
与后续 Targeted Drill / Reinforcement 的信号源。

🔴 硬约束（PO LOCKED，与 Wave 1 同款）：
  * 不创建第二套 Student Model；不新增 mastery / EMA / word_state / priority 字段。
  * 仅从既有 StudentModel（knowledge_mastery / forgetting_curve）读状态，
    复用 candidate_selection_adapter.word_status 的判定口径与阈值，保证一致性。
  * 确定性：相同 (model, index, today) 必得相同弱信号集。
  * 只读：本模块不写模型、不新增任何状态字段；冷启动（无任何 vocab 状态）返回 []。
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .candidate_selection_adapter import word_status


def weak_signal_trigger(model, index, today: Optional[str] = None) -> List[str]:
    """读既有模型，确定性返回弱信号词集（status ∈ {weak, due}），按 index 词序排列。

    返回的是「需要巩固」的全量词（不截顶），供候选选择或定向训练消费。
    只读，不写模型、不新增任何状态字段。冷启动（无任何 vocab 状态）返回空列表。
    """
    today = today or datetime.now().date().isoformat()
    return [w for w in index.words if word_status(model, w, today) in ("weak", "due")]
