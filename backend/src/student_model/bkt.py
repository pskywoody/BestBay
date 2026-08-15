"""bkt.py — V7.1 §5 真 BKT / PFA 掌握度估计器 + 五态枚举（W6-SM1）。

取代 `models.apply_diagnosis` 中原自创的 EMA warm-up ± MASTERY_GAIN/MASTERY_DECAY
启发式（仅注释称「BKT/PFA 风格」，实为线性增减）。本模块落地**真实**贝叶斯
知识追踪（BKT）与表现因素分析（PFA），不自创数学。

设计要点（与 spec §5 对齐）：
  * 掌握度 = p(已学会) = BKT 后验概率（knowledge 维度），由 BKT 主更新。
  * 记忆/可提取性由 `forgetting_curve`（ForgettingPoint）独立负责 —— 实现
    「Error ≠ Mastery Gap」：连续错不一定是 mastery 低，可能是 memory/信号维度问题。
  * 五态（NOVICE/LEARNING/MASTERED/FLUENT/AT_RISK）：mastery + 遗忘可提取性
    共同决定；AT_RISK 由 retrievability < 阈值触发（记忆维度），与其 knowledge 无关。
  * 旧增益/衰减作为 `legacy_ema_update` 参照函数保留，仅供对照测试量化差距，
    **不写入模型**（避免污染 `MasteryPoint` 持久化往返契约）。

本模块零依赖 `models` / `KG`，仅用 `profile` 常量，避免循环导入。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from .profile import (
    DEFAULT_MASTERY,
    MASTERY_GAIN,
    MASTERY_DECAY,
    RETRIEVAL_RISK_THRESHOLD,
)


# ---------------------------------------------------------------------------
# BKT（Bayesian Knowledge Tracing）
# ---------------------------------------------------------------------------
@dataclass
class BKTParams:
    """标准 BKT 四参数（per-skill 可覆写；本实现用全局默认）。

    p_L0 : 先验 —— 学生在首次观测前已掌握该技能的概率
    p_T  : transit / learn —— 每次机会（opportunity）后「由不知→知」的概率
    p_G  : guess   —— 未掌握却答对的概率
    p_S  : slip    —— 已掌握却答错的概率
    """
    p_L0: float = 0.5
    p_T: float = 0.12
    p_G: float = 0.20
    p_S: float = 0.10


# V7.1 §5 默认（合理先验；非数据标定，标定属 M6/V2，PO 叫停）。
DEFAULT_BKT = BKTParams(p_L0=0.5, p_T=0.12, p_G=0.20, p_S=0.10)


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def bkt_update(prior: float, is_correct: bool, params: BKTParams = DEFAULT_BKT) -> float:
    """一次观测后的 BKT 掌握度更新。

    返回 p(L_n) = 学习迁移后的后验（标准「all students can learn」BKT）：
      1) 观测后验 p(L_n | obs)
      2) 应用 transit：p(L_n) = posterior + (1 - posterior) * p_T

    `prior` 取「上一次观测后的 p(L)」（首次观测用 p_L0，这里由调用方传入
    当前 `mpoint.mastery` 作为先验，天然衔接冷启动种子 / 续训加载值）。
    """
    p_L = _clamp01(prior)
    p_G = _clamp01(params.p_G)
    p_S = _clamp01(params.p_S)
    p_T = _clamp01(params.p_T)

    if is_correct:
        # p(L | correct) = p_L*(1-p_S) / [p_L*(1-p_S) + (1-p_L)*p_G]
        num = p_L * (1.0 - p_S)
        den = num + (1.0 - p_L) * p_G
    else:
        # p(L | wrong) = p_L*p_S / [p_L*p_S + (1-p_L)*(1-p_G)]
        num = p_L * p_S
        den = num + (1.0 - p_L) * (1.0 - p_G)

    posterior = num / den if den > 1e-9 else p_L
    posterior = _clamp01(posterior)
    # 学习迁移（为下一次机会准备先验）
    learned = posterior + (1.0 - posterior) * p_T
    return _clamp01(learned)


def legacy_ema_update(prior: float, is_correct: bool) -> float:
    """参照：被本任务替换的自创启发式（production 分支 MASTERY_GAIN/DECAY）。

    仅供对照测试量化 BKT 与旧行为的差距，**不用于生产路径**。
    注意：旧 bootstrap 阶段另有 `cold_start.ema_bootstrap_update`（EMA
    warm-up），本函数对应越过引导阈值后的「线性增减」分支，即 spec 点名的
    「自创 EMA ± MASTERY_GAIN/MASTERY_DECAY」。
    """
    if is_correct:
        return _clamp01(prior + MASTERY_GAIN)
    return _clamp01(prior - MASTERY_DECAY)


# ---------------------------------------------------------------------------
# PFA（Performance Factors Analysis）
# ---------------------------------------------------------------------------
@dataclass
class PFAFactors:
    """单技能的成功/失败计数（PFA 状态）。"""
    successes: int = 0
    failures: int = 0
    # 观测先验（技能截距 KC），可由历史标定；默认 0.0（中性）
    kc: float = 0.0

    def record(self, is_correct: bool) -> None:
        if is_correct:
            self.successes += 1
        else:
            self.failures += 1


def pfa_predict(factors: PFAFactors, beta_s: float = 0.6, beta_f: float = -0.3) -> float:
    """PFA：预测该技能下一次答对的真实概率。

    z = KC + β_s·successes + β_f·failures；p(correct) = sigmoid(z)。
    β_s>0（练得多更可能对）、β_f<0（错得多更可能再错）。
    """
    z = factors.kc + beta_s * factors.successes + beta_f * factors.failures
    return _clamp01(1.0 / (1.0 + math.exp(-z)))


# ---------------------------------------------------------------------------
# 五态（V7.1 §5：novice / learning / mastered / fluent / at-risk）
# ---------------------------------------------------------------------------
class StudentState5(str, Enum):
    """学生某一知识点（topic）的五态。

    AT_RISK 由**记忆维度**（retrievability）触发，与其 knowledge/mastery 正交：
    即「知道」但「快忘了」。其余四态由 mastery（p 已学会）阈值划分。
    """
    NOVICE = "novice"        # 几乎未掌握（mastery < 0.3）
    LEARNING = "learning"    # 学习中（0.3 ≤ mastery < 0.6）
    MASTERED = "mastered"    # 已掌握（0.6 ≤ mastery < 0.85）
    FLUENT = "fluent"        # 熟练（mastery ≥ 0.85）
    AT_RISK = "at_risk"      # 记忆可提取性低于阈值（快遗忘）

    def to_dict(self) -> str:
        return self.value


# 五态阈值（mastery 维度；与 DEFAULT_MASTERY=0.6、冷启动 0.5 协调）。
STATE_NOVICE_MAX = 0.3     # mastery < 此值 → NOVICE
STATE_LEARNING_MAX = 0.6   # 0.3 ≤ mastery < 0.6 → LEARNING
STATE_MASTERED_MAX = 0.85  # 0.6 ≤ mastery < 0.85 → MASTERED；≥ → FLUENT


def state_of(
    mastery: float,
    retrievability: float,
    risk_threshold: float = RETRIEVAL_RISK_THRESHOLD,
) -> StudentState5:
    """由 mastery（knowledge）+ retrievability（memory）推导五态。

    AT_RISK 优先级最高：只要 retrievability < 阈值即视为「快遗忘」，无论 mastery。
    否则按 mastery 阈值划分 NOVICE/LEARNING/MASTERED/FLUENT。
    """
    if retrievability < risk_threshold:
        return StudentState5.AT_RISK
    m = _clamp01(mastery)
    if m < STATE_NOVICE_MAX:
        return StudentState5.NOVICE
    if m < STATE_LEARNING_MAX:
        return StudentState5.LEARNING
    if m < STATE_MASTERED_MAX:
        return StudentState5.MASTERED
    return StudentState5.FLUENT
