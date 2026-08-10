from typing import Dict

from .goal_model import Goal


class ROICalculator:
    """计算各能力模块的提分 ROI（Track B，待实现）。

    输入 Goal（目标分 / 剩余天数 / 当前各模块掌握度），
    输出各模块单位投入的提分期望，供 Planner 排序。
    """

    def rank(self, goal: Goal) -> Dict[str, float]:
        raise NotImplementedError("ROICalculator.rank 由 WorkBuddy B 实现")
