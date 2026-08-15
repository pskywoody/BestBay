from typing import Dict, Optional

from student_model.models import StudentModel
from .training_registry import training_for_error, describe, DIAGNOSTIC_ACTION


# Memory → Policy 桥接阈值：错误模式复现达到该频次且置信度足够，才升级为专项修复。
MISCONCEPTION_MIN_FREQUENCY = 5
MISCONCEPTION_MIN_CONFIDENCE = 0.9


def _resolve_training(student_model) -> "tuple[str, dict]":
    """Resolve the canonical training action for the latest attempt.

    读取 ``student_model.attempt_history.records[-1].primary_bug`` 作为当前
    error_id（由 orchestrator.record_attempt 在调用 decide_policy 之前写入）。
    防御式：若 attempt_history 不存在 / records 为空 / primary_bug 为 None，
    回退到 DIAGNOSTIC_ACTION，绝不抛异常。
    """
    error_id = None
    try:
        records = student_model.attempt_history.records
        if records:
            error_id = records[-1].primary_bug
    except (AttributeError, IndexError):
        error_id = None
    if not error_id:
        return DIAGNOSTIC_ACTION, describe(DIAGNOSTIC_ACTION)
    ta_id = training_for_error(error_id)
    return ta_id, describe(ta_id)


def decide_policy(student_model: StudentModel, target_tp: Optional[str],
                  root_cause_tp: Optional[str], graph=None) -> Dict:
    """教学策略决策（Phase 1.2 最小实现 + A2.5 Memory → Policy 桥接）。

    决策优先级：
      0. 当前 TP 命中学生已知「高置信错误模式」→ misconception_repair（A2.5 新增）
         闭环从  Policy → Memory  升级为  Policy ⇄ Memory。
      1. 答错且有根因前置缺口 → prerequisite_repair
      2. 否则针对当前知识点做错例对比强化 → error_contrast

    仅【只读】消费 student_model.misconception_memory，不修改知识图谱，符合双轨契约。
    TODO Phase 1.5: 接 Experiment Engine 奖励信号做策略优选（取代当前静态规则）。
    """
    # —— MIG-03: 解析本次作答对应的规范训练动作（TA_*）——
    training_action_id, training = _resolve_training(student_model)

    # —— A2.5: Memory → Policy 桥接 ——
    # 若当前正在练习的 TP 恰好是学生已稳定踩坑的 TP，则不再做一次性普通纠错，
    # 而是针对该「稳定错误模式」做专项修复（misconception_repair）。
    mem = student_model.misconception_memory.top_issue()
    if (target_tp and mem and target_tp in mem.tp_ids
            and mem.frequency >= MISCONCEPTION_MIN_FREQUENCY
            and mem.confidence >= MISCONCEPTION_MIN_CONFIDENCE):
        return {
            "target_tp": target_tp,
            "strategy": "misconception_repair",
            "mode": "guided_discovery",
            "duration_min": 15,
            "next_check_hours": 48,
            "reason": (
                f"检测到学生对「{mem.name}」存在稳定错误模式"
                f"（出现 {mem.frequency} 次，置信度 {mem.confidence:.0%}），"
                f"执行 misconception_repair 专项修复，而非一次性普通纠错"
            ),
            "training_action_id": training_action_id,
            "training": training,
            "training_domain": training.get("domain"),
            "training_type": training.get("type"),
            "training_duration_min": training.get("duration"),
        }

    if root_cause_tp:
        return {
            "target_tp": root_cause_tp,
            "strategy": "prerequisite_repair",
            "mode": "guided_discovery",
            "duration_min": 15,
            "next_check_hours": 48,
            "reason": "前置依赖未达标，优先修复根因知识点",
            "training_action_id": training_action_id,
            "training": training,
            "training_domain": training.get("domain"),
            "training_type": training.get("type"),
            "training_duration_min": training.get("duration"),
        }
    return {
        "target_tp": target_tp,
        "strategy": "error_contrast",
        "mode": "guided_discovery",
        "duration_min": 15,
        "next_check_hours": 48,
            "reason": "针对当前知识点做错例对比强化",
            "training_action_id": training_action_id,
            "training": training,
            "training_domain": training.get("domain"),
            "training_type": training.get("type"),
            "training_duration_min": training.get("duration"),
        }
