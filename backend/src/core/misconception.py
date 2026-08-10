"""misconception.py —— 概念误区**派生/检测**层（即时计算，绝不持久化）。

只消费 raw memory 里的「错题库事件」（correct==False 且 bug_id 非空），
按 bug_id 聚合为 DetectedMisconception（**瞬时检测结果**，非持久事实）。

⚠️ 架构卫生约定（Foundation Freeze 后、GoalSelector 前确认）：
- 本模块的类 `DetectedMisconception` 是**检测层瞬时产物**，每次 analyze() 重新计算；
- 持久化的「错误模式记忆」唯一正规来源是 `student_model.misconception.Misconception`
  （由 `MisconceptionMemory` 累积，供 `Runtime.summarize()` 暴露给 Goal Engine）。
- Goal Engine 只能消费 `Runtime.summarize()` 暴露的 canonical `Misconception`，
  不得直接消费本模块的 `DetectedMisconception`，避免「同一输入双实现」污染评估。

关键约束：
- 这是「派生」层，不保存任何推断结果。每次 analyze() 调用都会重新计算，
  因此时间衰减、置信度永远反映最新状态。
- 时间衰减使近期错误贡献更大的证据权重（见 event_weight）。
"""
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from diagnosis_engine.bug_matcher import BugMatcher


# 时间衰减半衰期参数：单个事件权重 = e^(-days_since / DECAY_HORIZON_DAYS)
DECAY_HORIZON_DAYS = 30.0
# 置信度平滑项：confidence = decayed / (decayed + CONFIDENCE_PSEUDOCOUNT)
CONFIDENCE_PSEUDOCOUNT = 1.5


def event_weight(timestamp: Optional[str], now: Optional[datetime] = None) -> float:
    """单个事件对「证据强度」的贡献权重（带时间衰减）。

    weight = e^(-days_since / 30)，days_since 为今天 − 事件日期的自然日差。
    近期事件 ≈ 1.0，30 天前 ≈ e^-1 ≈ 0.368，越久越弱。

    Args:
        timestamp: 事件的 ISO 时间戳；为空或非法则返回 0.0。
        now: 计算基准时间（默认当前时刻），便于测试注入。
    """
    if not timestamp:
        return 0.0
    try:
        et = datetime.fromisoformat(timestamp)
    except (ValueError, TypeError):
        return 0.0
    base = now or datetime.now()
    days_since = (base.date() - et.date()).days
    if days_since < 0:
        days_since = 0
    return math.exp(-days_since / DECAY_HORIZON_DAYS)


@dataclass
class DetectedMisconception:
    """一条被派生的概念误区（**非持久化、瞬时检测产物**，见模块 docstring 顶部约定）。

    Attributes:
        concept: 该 bug 对应的概念名（来自 bug_library 的 name）。
        bug_id: 关联的 Bug 编号；未匹配已知 Bug 时为 None。
        confidence: 置信度 0~1，由衰减证据量推算。
        evidence_count: 该 bug 的原始错误事件数（非衰减计数）。
    """

    concept: str
    bug_id: Optional[str] = None
    confidence: float = 0.0
    evidence_count: int = 0


class MisconceptionDetector:
    """把「错题库事件」按 bug_id 聚合 → 返回按 confidence 降序的 List[DetectedMisconception]。"""

    def __init__(self, bug_matcher: Optional[BugMatcher] = None):
        # BugMatcher 懒加载，避免模块级与 diagnosis_engine 形成耦合
        self._matcher = bug_matcher

    def _resolve_name(self, bug_id: str) -> str:
        if not bug_id:
            return "未匹配已知Bug"
        if self._matcher is None:
            self._matcher = BugMatcher()
        bug = self._matcher.bugs.get(bug_id)
        if bug is None:
            return "未匹配已知Bug"
        return bug.get("name") or "未匹配已知Bug"

    def detect(self, error_events: List[dict]) -> List[DetectedMisconception]:
        """聚合错误事件为概念误区列表（按 confidence 降序）。

        Args:
            error_events: 已筛选出的「correct==False 且 bug_id 非空」事件列表。
        """
        decayed: Dict[str, float] = {}
        counts: Dict[str, int] = {}
        for e in error_events:
            bug_id = e.get("bug_id")
            if not bug_id:
                continue
            w = event_weight(e.get("timestamp"))
            decayed[bug_id] = decayed.get(bug_id, 0.0) + w
            counts[bug_id] = counts.get(bug_id, 0) + 1

        result: List[DetectedMisconception] = []
        for bug_id, decayed_evidence in decayed.items():
            confidence = decayed_evidence / (decayed_evidence + CONFIDENCE_PSEUDOCOUNT)
            result.append(DetectedMisconception(
                concept=self._resolve_name(bug_id),
                bug_id=bug_id,
                confidence=confidence,
                evidence_count=counts[bug_id],
            ))
        result.sort(key=lambda m: m.confidence, reverse=True)
        return result
