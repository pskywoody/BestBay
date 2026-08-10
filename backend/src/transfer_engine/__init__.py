"""Track B 车道：Transfer Engine（知识迁移诊断）。

【共享数据契约】本包只能【只读】消费 student_model 与 knowledge_graph，
不得修改其数据结构；需要新增的迁移边写在 rules.json 中，且不得影响
Track A 读取的 knowledge_graph 字段（requires / next_skills / nodes / dependencies / layers）。

本包对外暴露：
  - TransferEvidence / TransferResult         数据模型
  - compute_transfer_score / classify         迁移分计算（公式：T = 0.5*Acc + 0.3*Speed + 0.2*Stab）
  - analyze                                   迁移决策（源域掌握度 + 迁移分 → 推荐动作）
  - evaluate                                   端到端：证据 → 分数 → 诊断结果
"""
from .models import TransferEvidence, TransferResult
from .calculator import (
    clamp,
    compute_accuracy,
    compute_speed,
    compute_transfer_score,
    classify,
    evaluate_evidence,
)
from .analyzer import analyze, evaluate
from . import rules

__all__ = [
    "TransferEvidence",
    "TransferResult",
    "clamp",
    "compute_accuracy",
    "compute_speed",
    "compute_transfer_score",
    "classify",
    "evaluate_evidence",
    "analyze",
    "evaluate",
    "rules",
]
