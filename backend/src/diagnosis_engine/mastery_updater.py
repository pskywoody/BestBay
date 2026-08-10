from datetime import datetime
from typing import Dict, Optional
from .models import MasteryUpdate
from student_model.models import KnowledgeState


class MasteryUpdater:
    def __init__(self, decay_factor: float = 0.03):
        self.decay_factor = decay_factor

    def update(self, tp_id: str, state: KnowledgeState, correct: bool, response_time_ms: int) -> MasteryUpdate:
        """三维评估更新：Accuracy + RT + Retrievability"""
        old_mastery = state.mastery

        if correct:
            # 1. Accuracy 维度
            accuracy_score = 0.15
            # 耗时奖励：快且正确 → 额外加分
            if response_time_ms < 5000:
                accuracy_score += 0.05

            # 2. RT 维度（响应时评分）
            rt_score = self._calculate_rt_score(response_time_ms)

            # 3. Retrievability 维度（FSRS 简化版）
            ret_score = self._calculate_retrievability(state)

            # 综合更新
            new_mastery = (
                state.mastery
                + accuracy_score * 0.4
                + (rt_score - state.mastery) * 0.3
                + (ret_score - state.mastery) * 0.3
            )
        else:
            # 答错：掌握度下降。仅施加 accuracy 惩罚，
            # 不被「反应时快」带来的 RT 维度奖励拉高（否则快答错反而涨分，违背直觉与验收示例）。
            accuracy_score = -0.10
            new_mastery = state.mastery + accuracy_score

        new_mastery = max(0.0, min(1.0, new_mastery))

        return MasteryUpdate(
            tp_id=tp_id,
            old_mastery=old_mastery,
            new_mastery=new_mastery,
            delta=new_mastery - old_mastery,
            confidence_delta=0.02 if correct else -0.02,
            stability_delta=0.03 if correct and response_time_ms < 5000 else -0.02,
            updated_at=datetime.now().isoformat()
        )

    def _calculate_rt_score(self, rt_ms: int) -> float:
        """反应时评分：越快越高，超过 30s 则极低"""
        if rt_ms < 5000:
            return 0.9
        elif rt_ms < 15000:
            return 0.6
        elif rt_ms < 30000:
            return 0.3
        else:
            return 0.1

    def _calculate_retrievability(self, state: KnowledgeState) -> float:
        """基于 FSRS 的留存率（简化）"""
        if state.last_review is None:
            return state.mastery
        # 时间衰减模拟
        days_since = (datetime.now() - datetime.fromisoformat(state.last_review)).days
        decay = 0.9 ** (days_since * self.decay_factor)
        return state.mastery * decay
