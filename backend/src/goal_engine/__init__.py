"""goal_engine —— Phase 1.3.3 Goal Engine 包（契约层）。

本包在 contract design 阶段只承载**契约定义**：
  - GoalDecision / StudentState / ScoreBreakdown 数据契约
  - GoalSelector 接口（Protocol）
  - score_candidate 参考评分模型（纯函数，不含运行时集成）

生产级 select() 集成（transfer_engine / misconception 实时信号、GoalState 持久化）
属于 Phase 1.3.3 后续实现与 Phase 1.3.4 Orchestrator，不在此处。
"""
