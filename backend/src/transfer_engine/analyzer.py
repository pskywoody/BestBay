"""Transfer 决策层（Track B，文档 §4 / 用户 B3 验收）。

输入：source_mastery（源域掌握度，来自 StudentModel，只读）+ transfer_score（目标域迁移分）
输出：TransferResult（分级、诊断文案、推荐动作）

决策矩阵：
  源域弱 (source_mastery < 0.5)            → repair_foundation（先补基础）
  源域稳 & 迁移弱 (score < 0.5)            → enter_reading_lab（转目标域训练）
  源域稳 & 迁移强 (score >= 0.8)           → advance（同域进阶）
  其余（中等迁移）                         → continue_target_training
"""
from typing import Optional

from .models import TransferEvidence, TransferResult
from .calculator import compute_transfer_score
from .rules import (
    THRESHOLD_WEAK, THRESHOLD_STRONG, THRESHOLD_SOURCE_LOW,
    ACTION_ADVANCE, ACTION_ENTER_READING_LAB, ACTION_REPAIR_FOUNDATION,
    ACTION_CONTINUE_TARGET, LEVEL_LOW_MASTERY, LEVEL_WEAK, LEVEL_STRONG,
    LEVEL_MODERATE,
)


def _build_diagnosis(source_mastery: float, transfer_score: float,
                     target_domain: str, level: str) -> str:
    src = "源域（语法）"
    tgt = f"目标域（{target_domain}）"
    if level == LEVEL_LOW_MASTERY:
        return (f"{src}基础薄弱（掌握度 {source_mastery:.2f}），"
                f"应先巩固基础再谈迁移。")
    if level == LEVEL_WEAK:
        return (f"{src}已掌握（{source_mastery:.2f}），但无法迁移到{tgt}"
                f"（迁移分 {transfer_score:.2f}）；停止刷已会的语法题，"
                f"转入目标域训练。")
    if level == LEVEL_STRONG:
        return (f"{src}与{tgt}均表现良好（迁移分 {transfer_score:.2f}），"
                f"可同域进阶。")
    return (f"{src}已掌握（{source_mastery:.2f}），{tgt}部分迁移"
            f"（迁移分 {transfer_score:.2f}），继续目标域训练即可。")


def analyze(source_mastery: float, transfer_score: float,
            target_domain: str = "reading", knowledge_id: str = "TP005",
            source_domain: str = "grammar",
            evidence: Optional[TransferEvidence] = None) -> TransferResult:
    """由 (source_mastery, transfer_score) 给出迁移诊断与推荐动作。"""
    if source_mastery < THRESHOLD_SOURCE_LOW:
        recommendation = ACTION_REPAIR_FOUNDATION
        level = LEVEL_LOW_MASTERY
    elif transfer_score < THRESHOLD_WEAK:
        recommendation = ACTION_ENTER_READING_LAB
        level = LEVEL_WEAK
    elif transfer_score >= THRESHOLD_STRONG:
        recommendation = ACTION_ADVANCE
        level = LEVEL_STRONG
    else:
        recommendation = ACTION_CONTINUE_TARGET
        level = LEVEL_MODERATE

    diagnosis = _build_diagnosis(source_mastery, transfer_score, target_domain, level)
    return TransferResult(
        knowledge_id=knowledge_id,
        source_mastery=source_mastery,
        target_domain=target_domain,
        transfer_score=transfer_score,
        level=level,
        diagnosis=diagnosis,
        recommendation=recommendation,
        source_domain=source_domain,
        action=recommendation,
        evidence=evidence,
    )


def evaluate(evidence: TransferEvidence, source_mastery: float,
             target_domain: Optional[str] = None,
             knowledge_id: Optional[str] = None,
             source_domain: Optional[str] = None) -> TransferResult:
    """端到端：证据 → 迁移分 → 诊断结果。"""
    score = compute_transfer_score(evidence)
    return analyze(
        source_mastery=source_mastery,
        transfer_score=score,
        target_domain=target_domain if target_domain is not None else evidence.target_domain,
        knowledge_id=knowledge_id if knowledge_id is not None else evidence.source_tp,
        source_domain=source_domain if source_domain is not None else evidence.source_domain,
        evidence=evidence,
    )
