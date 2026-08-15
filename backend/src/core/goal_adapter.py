# -*- coding: utf-8 -*-
"""Phase 1 Runtime Adapter —— Runtime -> GoalSelector 适配层（非契约）。

本模块是 Runtime/Orchestrator 与 goal_engine 之间的**单向适配层**：
  - 从 StudentModel 抽取 mastery / root_cause / weakness_ranking / misconceptions，
    构造 Goal Engine 的输入 StudentState（补齐 Runtime.summarize 缺失的 mastery，R7 缺口）。
  - 经 feature-flag (BESTBAY_GOAL_SELECTOR) 调用 CognitiveGoalSelector.select。
  - transfer 由 core.transfer_adapter 投影（TransferResult / KG 兜底），喂给 StudentState.transfer。

设计约束（见 docs/runtime_migration_plan.md §3.2 / §4）：
  - 依赖方向单向：core -> goal_engine（goal_engine 不反向 import core，无循环）。
  - 不修改 contracts.py / common.py / selector.py / strategy.py（冻结契约）。
  - transfer 投影满足 M4 不变量：state.transfer 优先于 KG 静态迁移边兜底。
  - flag 默认 OFF；OFF 时 select_goal_for 返回 None，绝不改动既有 next_action。
"""
import os
from typing import Optional

from student_model.models import StudentModel
from goal_engine.contracts import StudentState, GoalDecision
from goal_engine.selector import CognitiveGoalSelector
from core.transfer_adapter import build_transfer_map
from learning_policy.training_registry import training_for_tp, describe


def is_goal_selector_enabled() -> bool:
    """feature-flag：是否启用 CognitiveGoalSelector 接线。

    读取环境变量 BESTBAY_GOAL_SELECTOR，小写命中 {"1","on","true","yes"} 时启用，
    默认 OFF（未设置 / "0" / 其它值均为关闭）。
    """
    return os.environ.get("BESTBAY_GOAL_SELECTOR", "0").lower() in {"1", "on", "true", "yes"}


def build_student_state(model: StudentModel, graph=None, transfer_results=None) -> StudentState:
    """从 StudentModel 抽取认知状态，构造 Goal Engine 的 StudentState。

    解决了 Runtime.summarize() 不返回 mastery 的 R7 缺口：mastery 直接来自
    model.knowledge_state 中每项 KnowledgeState.mastery（R7 适配）。
    root_cause_tp / weakness_ranking / misconceptions 由 learning_memory.analyze()
    与 misconception_memory 即时派生（Raw Memory 单一事实来源，不固化推断）。
    transfer 由 Phase 1 Transfer Adapter 投影：
      - transfer_results 非空时取其投影 ``{source_tp: transfer_score}``（M4 优先）；
      - 否则若有 graph 则 KG 静态迁移边兜底；都没有则 ``{}``。
    """
    # R7：从 knowledge_state 抽取 {tp_id: mastery}
    mastery = {tp: st.mastery for tp, st in model.knowledge_state.items()}

    # 认知级根因与弱点排序（即时派生）
    analyze = model.learning_memory.analyze()
    ranking = analyze.get("weakness_ranking", [])
    root_cause_tp = ranking[0]["tp_id"] if ranking else None

    # 概念误区（按频率降序，匹配 Runtime.summarize 的暴露口径）
    misconceptions = [
        {
            "bug_id": b.bug_id,
            "name": b.name,
            "frequency": b.frequency,
            "confidence": round(b.confidence, 3),
            "tp_ids": list(b.tp_ids),
        }
        for b in sorted(
            model.misconception_memory.by_bug.values(), key=lambda x: -x.frequency
        )
    ]

    profile = {
        "root_cause_tp": root_cause_tp,
        "weakness_ranking": ranking,
        "misconceptions": misconceptions,
    }
    # [Phase 1 Transfer Adapter] 投影 transfer（M4 不变量：state.transfer 优先于 KG 兜底）
    transfer = build_transfer_map(transfer_results, graph)
    return StudentState.from_profile(profile, mastery, transfer=transfer)


def select_goal_for(model: StudentModel, graph, transfer_results=None) -> Optional[GoalDecision]:
    """经 feature-flag 调用 CognitiveGoalSelector，返回 GoalDecision 或 None。

    Args:
        model: 当前会话的 StudentModel（掌握度 + 记忆）。
        graph: 只读知识图谱视图（KGReadable 实现，如 KnowledgeGraph）；
               同时作为 transfer 的 KG 兜底来源。
        transfer_results: 可选，Track B 的 TransferResult 列表；传入后投影进
                         StudentState.transfer（M4 优先），否则走 KG 兜底。

    Returns:
        flag OFF 时恒为 None；flag ON 时返回 CognitiveGoalSelector 的 GoalDecision。
        绝不抛异常前改变 next_action 语义——本函数是纯附加观测。
    """
    if not is_goal_selector_enabled():
        return None
    return CognitiveGoalSelector().select(
        build_student_state(model, graph, transfer_results), graph
    )


def apply_goal_decision(goal_decision: Optional[GoalDecision], next_action: dict) -> dict:
    """W6-CL1 核心接线：把 Goal Engine 的 GoalDecision **真正驱动**进 ``next_action``。

    行为契约（与 §5.3.9 一致）：
      - ``goal_decision`` 为 None（feature-flag OFF / 候选池为空 / 冷启动）时**原样返回**
        ``next_action``，绝不改动既有 ``decide_policy`` 语义 —— flag OFF 行为与改前 100% 一致。
      - 否则以 ``GoalDecision.target_skill`` 经 ``training_for_tp`` 解析出训练动作，
        覆盖 ``next_action`` 的训练目标字段，并打 ``goal_driven`` 标记 + 可解释字段，
        供反馈链路解释「为什么是这个目标」。

    覆盖字段：``training_action_id`` / ``training`` / ``target_tp`` / ``training_domain`` /
    ``training_type`` / ``training_duration_min``。
    新增字段：``goal_driven`` / ``goal_target_skill`` / ``goal_reason`` / ``goal_type`` /
    ``goal_expected_impact``。

    纯函数：返回 ``next_action`` 的拷贝，不原地修改入参（避免污染 ``decide_policy`` 返回值）。
    """
    if goal_decision is None:
        return next_action
    ta_id = training_for_tp(goal_decision.target_skill)
    ta = describe(ta_id)
    driven = dict(next_action)  # 纯函数：不原地改
    driven["training_action_id"] = ta_id
    driven["training"] = ta
    driven["target_tp"] = goal_decision.target_skill
    driven["strategy"] = "goal_driven"
    driven["training_domain"] = ta.get("domain")
    driven["training_type"] = ta.get("type")
    driven["training_duration_min"] = ta.get("duration")
    driven["goal_driven"] = True
    driven["goal_target_skill"] = goal_decision.target_skill
    driven["goal_reason"] = list(goal_decision.reason)
    driven["goal_type"] = goal_decision.goal_type
    driven["goal_expected_impact"] = goal_decision.expected_impact
    return driven


__all__ = [
    "is_goal_selector_enabled",
    "build_student_state",
    "select_goal_for",
    "apply_goal_decision",
]
