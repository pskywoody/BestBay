from typing import List

from .goal_model import Goal


class Planner:
    """生成未来 N 天学习计划（Track B，待实现）。

    例：Day1-3 阅读长难句 / Day4-5 作文高级句 / Day6 综合训练。
    """

    def plan(self, goal: Goal, horizon_days: int = 7) -> List[dict]:
        raise NotImplementedError("Planner.plan 由 WorkBuddy B 实现")
