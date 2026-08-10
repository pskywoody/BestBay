"""BestBay v4 核心运行时包（Track A：核心稳定线）。

双轨并行开发约定（防止两个 WorkBuddy 改同一条链路而冲突）：
- Track A 拥有：core/、student_model 的写入、/api/v1/judge 入口、knowledge_graph 的只读调用。
- Track B（transfer_engine / learning_goal）只能【只读】消费 student_model 与 knowledge_graph。
- 共享数据契约：knowledge_graph.json 的结构变更（新增 skill_type / transfer_edges / exam_weight）
  必须【仅追加字段】，不得重命名/删除 A 依赖的 requires / next_skills / nodes / dependencies / layers。
- 违反上述契约的改动应提交评审，而非两个轨道各自修改同一文件。
"""
