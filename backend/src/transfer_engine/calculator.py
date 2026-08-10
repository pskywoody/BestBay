"""Transfer Score 计算（Track B，文档 §4）。

T = 0.5 * Accuracy + 0.3 * Speed + 0.2 * Stability
  - Accuracy  = correct / attempts（目标域正确率）
  - Speed     = clamp(1 - avg_response_time / SPEED_REFERENCE_MS)（反应时达标度）
  - Stability = 目标域跨时间保持度（沿用 Mastery 三维思路，限定在目标域上下文）
"""
from .models import TransferEvidence
from .rules import (
    SPEED_REFERENCE_MS,
    W_ACCURACY, W_SPEED, W_STABILITY,
    THRESHOLD_WEAK, THRESHOLD_STRONG,
    LEVEL_WEAK, LEVEL_MODERATE, LEVEL_STRONG,
    GENERIC_ACTION_SWITCH, GENERIC_ACTION_CONTINUE, GENERIC_ACTION_ADVANCE,
)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def compute_accuracy(ev: TransferEvidence) -> float:
    return ev.accuracy


def compute_speed(avg_response_time_ms: float) -> float:
    """反应时达标度：越快越接近 1；达到 SPEED_REFERENCE_MS 时为 0。"""
    return clamp(1.0 - avg_response_time_ms / SPEED_REFERENCE_MS)


def compute_transfer_score(ev: TransferEvidence) -> float:
    acc = ev.accuracy
    speed = compute_speed(ev.avg_response_time)
    stab = clamp(ev.stability)
    return W_ACCURACY * acc + W_SPEED * speed + W_STABILITY * stab


def classify(score: float):
    """计算器层面的通用分级与动作（与 B2 示例一致）。"""
    if score < THRESHOLD_WEAK:
        return LEVEL_WEAK, GENERIC_ACTION_SWITCH
    if score < THRESHOLD_STRONG:
        return LEVEL_MODERATE, GENERIC_ACTION_CONTINUE
    return LEVEL_STRONG, GENERIC_ACTION_ADVANCE


def evaluate_evidence(attempts: int, correct: int,
                      avg_response_time_ms: float, stability: float,
                      source_tp: str = "", source_domain: str = "",
                      target_domain: str = "") -> dict:
    """B2 示例入口：直接由原始计数得到 {transfer_score, level, action}。"""
    ev = TransferEvidence(
        source_tp=source_tp, source_domain=source_domain,
        target_domain=target_domain, attempts=attempts, correct=correct,
        avg_response_time=avg_response_time_ms, stability=stability,
    )
    score = compute_transfer_score(ev)
    level, action = classify(score)
    return {"transfer_score": round(score, 6), "level": level, "action": action}
