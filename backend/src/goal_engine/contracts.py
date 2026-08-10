# -*- coding: utf-8 -*-
"""
Phase 1.3.3 Goal Engine —— 契约层代码（contract layer only）

本文件只承载**契约定义 + 参考评分模型**，不含运行时集成、不接 UI：
  - StudentState        —— Goal Engine 的输入状态（来自已冻结契约）
  - ScoreBreakdown      —— 5 维信号的分拆（可解释性）
  - GoalDecision        —— Goal Engine 的输出契约（前额叶决策，不是「下一题」）
  - GoalSelector        —— 生产级接口（Protocol）
  - score_candidate     —— 参考评分函数（纯函数，对 kg 只读）
  - reference_select    —— 参考级 select 实现（演示评分模型，可被 Phase 1.3.3 生产实现替换）

所有下游输入来自已冻结契约（见 tests/test_phase13_freeze.py）：
  - CognitiveProfile: Runtime.summarize() 输出 root_cause_tp / weakness_ranking / misconceptions
  - Knowledge Graph : 下游只读（get_prerequisites / get_transfer_targets / get_exam_weight /
                      get_unlocks / get_generated_edges）；无写回方法
  - Raw Memory      : LearningMemory 只 append_event，本层不读推断事实

Epistemic discount（关键）：任何源自 AI 生成边（knowledge_graph_meta.json）的信号，
乘以其 confidence（0.6）；专家边用权重 1.0。这样 Goal Engine 不会把 AI 补全边误当专家事实。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Protocol, Sequence

# ---------------------------------------------------------------------------
# 冻结常量（与文档 docs/phase1.3.3_goal_engine_contract.md 保持一致）
# ---------------------------------------------------------------------------

# 参考默认权重（可调）；总和 = 1.0
DEFAULT_WEIGHTS: Dict[str, float] = {
    "root_cause": 0.35,   # w_rc
    "prereq": 0.20,       # w_pr
    "exam": 0.20,         # w_ew
    "transfer": 0.15,     # w_tr
    "misconception": 0.10,  # w_mc
}

# 信号「非零」阈值：用于 confidence 的 coverage 计算
SIGNAL_ACTIVE_THRESHOLD = 0.05

# 掌握度分级阈值（用于 goal_type / horizon 推导）
REMEDIATION_MAX_MASTERY = 0.6
REINFORCEMENT_MAX_MASTERY = 0.8
ADVANCEMENT_TRANSFER_FLOOR = 0.3

# 归一化分母（参考值；生产实现可改为自适应）
EXAM_WEIGHT_NORM = 2.0     # exam_usage 各题型权重之和的经验上限
TRANSFER_WEIGHT_NORM = 1.0  # transfer_targets 权重上限


# ---------------------------------------------------------------------------
# 只读知识图谱接口（Goal Engine 只用到这些读方法 —— 冻结边界 #5）
# ---------------------------------------------------------------------------
class KGReadable(Protocol):
    """Goal Engine 对 KG 的只读视图；任何写回方法都不在此声明。"""

    def get_prerequisites(self, tp_id: str) -> List[str]: ...
    def get_transfer_targets(self, tp_id: str) -> List[dict]: ...
    def get_exam_weight(self, tp_id: str) -> Dict[str, float]: ...
    def get_unlocks(self, tp_id: str) -> List[str]: ...
    def get_generated_edges(self) -> List[dict]: ...


# ---------------------------------------------------------------------------
# 输入状态
# ---------------------------------------------------------------------------
@dataclass
class StudentState:
    """Goal Engine 的输入状态（来自已冻结契约的聚合）。

    - mastery          : tp_id -> 掌握度 0..1（来自 knowledge_state）
    - root_cause_tp    : weakness_ranking[0].tp_id（认知级根因）
    - weakness_ranking : [{"tp_id", "blame"}]，blame 降序
    - misconceptions   : [{"bug_id","name","confidence","tp_ids",...}]
    - transfer         : 可选，tp_id -> 迁移潜力 0..1（来自 transfer_engine）

    from_profile() 可从 Runtime.summarize() 的 dict + mastery 构造，
    无需在契约层导入 core.runtime（保持轻量、可独立测试）。
    """

    mastery: Dict[str, float] = field(default_factory=dict)
    root_cause_tp: Optional[str] = None
    weakness_ranking: List[dict] = field(default_factory=list)
    misconceptions: List[dict] = field(default_factory=list)
    transfer: Dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_profile(
        cls,
        profile: dict,
        mastery: Dict[str, float],
        transfer: Optional[Dict[str, float]] = None,
    ) -> "StudentState":
        """从 Runtime.summarize() 的 CognitiveProfile dict + mastery 构造。"""
        return cls(
            mastery=dict(mastery or {}),
            root_cause_tp=profile.get("root_cause_tp"),
            weakness_ranking=list(profile.get("weakness_ranking", []) or []),
            misconceptions=list(profile.get("misconceptions", []) or []),
            transfer=dict(transfer or {}),
        )

    def blame_of(self, tp_id: str) -> float:
        for w in self.weakness_ranking:
            if w.get("tp_id") == tp_id:
                return float(w.get("blame", 0.0))
        return 0.0

    def max_blame(self) -> float:
        if not self.weakness_ranking:
            return 0.0
        return float(max(w.get("blame", 0.0) for w in self.weakness_ranking))


# ---------------------------------------------------------------------------
# 可解释性分拆
# ---------------------------------------------------------------------------
@dataclass
class ScoreBreakdown:
    """5 维信号分拆 + 总评（用于 UI / Orchestrator 解释「为什么是这个目标」）。"""

    root_cause_signal: float = 0.0
    prereq_readiness: float = 0.0
    exam_weight: float = 0.0
    transfer_potential: float = 0.0
    misconception_alignment: float = 0.0

    weighted_sum: float = 0.0  # Σ w_i * signal_i（未 clamp）
    coverage: float = 0.0      # 5 个信号中非零(>阈值)的比例 0..1
    action_confidence: float = 0.0  # = clamp(coverage * min(1, weighted_sum))；行动可信度（见 ConfidenceBreakdown）

    def normalized_signals(self) -> Dict[str, float]:
        return {
            "root_cause": self.root_cause_signal,
            "prereq": self.prereq_readiness,
            "exam": self.exam_weight,
            "transfer": self.transfer_potential,
            "misconception": self.misconception_alignment,
        }


# ---------------------------------------------------------------------------
# 输出决策
# ---------------------------------------------------------------------------
@dataclass
class ConfidenceBreakdown:
    """Confidence 三概念拆分（Goal Engine「前额叶」决策的可解释性核心）。

    单一 confidence 会把三类正交语义压成一个标量，导致 1.3.4 Orchestrator 无法解释。
    拆分后每条决策可独立驱动行为：
      - knowledge_confidence : 知识可信度。所用 KG 边中专家边占比 / (1 - epistemic discount 暴露度)。
                               命中 AI 生成边越多、折扣越大，此值越低 → 应标记待人工校验。
      - diagnosis_confidence: 诊断可信度。root_cause/weakness_ranking 与 misconception 判定的可靠度
                               （misconception.confidence 与 blame 集中度）。误诊风险高时此值低 →
                               应先采集更多数据，而非直接干预。
      - action_confidence   : 行动可信度。本次 selection 的证据覆盖×强度 = 原单一 confidence。
    """

    knowledge_confidence: float = 0.0
    diagnosis_confidence: float = 0.0
    action_confidence: float = 0.0


@dataclass
class InterventionPlan:
    """教学法干预序列（与 knowledge_path 正交）。

    当前 Phase 1.3.3 **仅定义契约、不填充**；真实填充由后续 pedagogical 模块负责。
    Goal Engine 只产出 knowledge_path（认知依赖拓扑），不负责编排练习/上课顺序。
    """

    steps: List[str] = field(default_factory=list)  # 面向学生的练习/干预步骤（占位，1.3.3 不填充）
    note: str = ""                                   # 教学法说明（占位）


@dataclass
class GoalDecision:
    """Goal Engine 的输出契约（Cognitive OS 的「前额叶」决策，非 scheduler）。

    绝不输出「下一题是什么」；只输出下一步最值得优化的目标技能及其可解释依据。
    """

    target_skill: str                 # 下一步要优化的 tp_id
    knowledge_path: List[str]         # KG 前置依赖链（含 target，最底层前置在前）；认知依赖，不可违背
    reason: List[str]                 # 可解释性标签（top-2 贡献信号）
    confidence: float                 # 便捷标量 = confidence_detail.action_confidence（向后兼容）
    confidence_detail: ConfidenceBreakdown   # 必填：knowledge/diagnosis/action 三概念拆分
    horizon: str                      # short_term | mid_term | long_term
    goal_type: str                    # remediation | reinforcement | advancement
    expected_impact: float            # 估算掌握度收益*代理值*（未校准；校准钩子留待后续）
    score_breakdown: ScoreBreakdown   # 必填：5 维信号明细，使决策自解释
    weights_used: Dict[str, float] = field(default_factory=dict)  # 排序所用权重（依据自描述）
    intervention_plan: Optional[InterventionPlan] = None          # 教学法层（1.3.3 不填充）


# ---------------------------------------------------------------------------
# 生产级接口（Phase 1.3.3 实现 / Phase 1.3.4 Orchestrator 接入）
# ---------------------------------------------------------------------------
class GoalSelector(Protocol):
    """Goal Engine 的生产级接口。

    实现必须对 kg 与 LearningMemory **只读**（冻结边界 #5），
    只写 GoalState，不反向污染认知层。
    """

    def select(self, state: StudentState, kg: KGReadable) -> Optional[GoalDecision]: ...


# ---------------------------------------------------------------------------
# 参考评分模型（纯函数，对 kg 只读）
# ---------------------------------------------------------------------------
def _build_ai_conf_map(kg: KGReadable) -> Dict[tuple, float]:
    """构建 {(tp, requires): confidence} 的 AI 生成边溯源表。

    仅记录 AI 生成边（knowledge_graph_meta.json），供 epistemic discount 使用。
    专家边不会出现在此表，默认权重 1.0。
    """
    m: Dict[tuple, float] = {}
    for e in kg.get_generated_edges():
        tp = e.get("tp")
        req = e.get("requires")
        if tp and req:
            conf = float(e.get("confidence", 1.0))
            key = (tp, req)
            m[key] = min(m.get(key, conf), conf)
    return m


def _root_cause_signal(state: StudentState, tp: str) -> float:
    """blame[T] 归一化到 0..1；T 是根因或在其路径上则自然偏高。"""
    max_b = state.max_blame()
    if max_b <= 0.0:
        return 0.0
    return min(1.0, state.blame_of(tp) / max_b)


def _prereq_readiness(
    state: StudentState, kg: KGReadable, tp: str, ai_map: Dict[tuple, float]
) -> float:
    """1 - max(mastery of unmet requires)；越「可立即攻克」越高。

    若 T 存在 AI 生成 requires 边，对该信号按 confidence 折扣（epistemic discount）。
    """
    requires = kg.get_prerequisites(tp)
    if not requires:
        return 1.0  # 无前置阻塞 -> 立即可攻克
    unmet = [state.mastery.get(p, 0.0) for p in requires if state.mastery.get(p, 0.0) < 0.6]
    readiness = 1.0 - max(unmet) if unmet else 1.0
    ai_confs = [ai_map[(tp, p)] for p in requires if (tp, p) in ai_map]
    if ai_confs:
        readiness *= min(ai_confs)
    return max(0.0, min(1.0, readiness))


def _exam_weight_signal(kg: KGReadable, tp: str) -> float:
    """exam_usage 各题型权重之和，归一化到 0..1。"""
    vals = list((kg.get_exam_weight(tp) or {}).values())
    if not vals:
        return 0.0
    return max(0.0, min(1.0, sum(vals) / EXAM_WEIGHT_NORM))


def _transfer_potential(
    state: StudentState, kg: KGReadable, tp: str, ai_map: Dict[tuple, float]
) -> float:
    """从 T 可达的最大 transfer_target 权重（AI 边按 confidence 折扣）。

    优先使用实时 transfer_engine 信号（state.transfer）；否则回退到 KG 静态迁移边。
    """
    # 实时迁移潜力：取以 T 为源的最高 transfer 值
    rt = state.transfer.get(tp)
    if rt is not None:
        return max(0.0, min(1.0, rt))
    # 回退：KG 静态迁移边（本数据集为专家边，discount 不生效）
    best = 0.0
    for e in kg.get_transfer_targets(tp) or []:
        w = float(e.get("weight", 0.0))
        conf = ai_map.get((tp, e.get("tp")), 1.0)
        best = max(best, w * conf)
    return max(0.0, min(1.0, best / TRANSFER_WEIGHT_NORM))


def _misconception_alignment(state: StudentState, tp: str) -> float:
    """T 命中高置信 misconception 时偏高；取命中 bug 的最高 confidence。"""
    best = 0.0
    for m in state.misconceptions:
        tp_ids = m.get("tp_ids") or []
        if tp in tp_ids:
            best = max(best, float(m.get("confidence", 0.0)))
    return max(0.0, min(1.0, best))


def score_candidate(
    state: StudentState,
    kg: KGReadable,
    tp: str,
    *,
    weights: Optional[Dict[str, float]] = None,
    ai_map: Optional[Dict[tuple, float]] = None,
) -> ScoreBreakdown:
    """对单个候选目标技能 T 计算 5 维信号分拆（纯函数，对 kg 只读）。

    Args:
        state   : 输入状态
        kg      : 只读知识图谱视图
        tp      : 候选目标技能 tp_id
        weights : 信号权重（默认 DEFAULT_WEIGHTS）
        ai_map  : 预构建的 AI 生成边溯源表；缺省时即时构建
    """
    w = weights or DEFAULT_WEIGHTS
    am = ai_map if ai_map is not None else _build_ai_conf_map(kg)

    s_rc = _root_cause_signal(state, tp)
    s_pr = _prereq_readiness(state, kg, tp, am)
    s_ew = _exam_weight_signal(kg, tp)
    s_tr = _transfer_potential(state, kg, tp, am)
    s_mc = _misconception_alignment(state, tp)

    weighted = (
        w["root_cause"] * s_rc
        + w["prereq"] * s_pr
        + w["exam"] * s_ew
        + w["transfer"] * s_tr
        + w["misconception"] * s_mc
    )

    signals = [s_rc, s_pr, s_ew, s_tr, s_mc]
    coverage = sum(1 for s in signals if s > SIGNAL_ACTIVE_THRESHOLD) / len(signals)
    strength = min(1.0, weighted)
    confidence = max(0.0, min(1.0, coverage * strength))

    return ScoreBreakdown(
        root_cause_signal=s_rc,
        prereq_readiness=s_pr,
        exam_weight=s_ew,
        transfer_potential=s_tr,
        misconception_alignment=s_mc,
        weighted_sum=weighted,
        coverage=coverage,
        action_confidence=confidence,
    )


def candidate_pool(state: StudentState, kg: KGReadable) -> List[str]:
    """枚举候选目标技能：weakness_ranking + misconception 关联 + 其未达标前置。"""
    cands: set = set()
    for w in state.weakness_ranking:
        t = w.get("tp_id")
        if t:
            cands.add(t)
    for m in state.misconceptions:
        for t in m.get("tp_ids", []) or []:
            cands.add(t)
    # 展开未达标前置（把最底层认知缺口也纳入候选）
    extra: set = set()
    for t in list(cands):
        for p in kg.get_prerequisites(t):
            if state.mastery.get(p, 0.0) < 0.6:
                extra.add(p)
    cands |= extra
    return [c for c in cands if c]


def _decide_horizon_and_type(tp: str, mastery: float, transfer_potential: float):
    """由掌握度与迁移潜力推导 goal_type 与 horizon。"""
    if mastery < REMEDIATION_MAX_MASTERY:
        return "remediation", "short_term"
    if mastery <= REINFORCEMENT_MAX_MASTERY:
        return "reinforcement", "mid_term"
    # mastery > 0.8
    if transfer_potential >= ADVANCEMENT_TRANSFER_FLOOR:
        return "advancement", "long_term"
    return "reinforcement", "mid_term"


def _top_reasons(breakdown: ScoreBreakdown, weights: Dict[str, float]) -> List[str]:
    """取贡献权重最高的前 2 个信号标签（可解释性）。"""
    contrib = {
        name: weights[name] * getattr(breakdown, f"{_sig_attr(name)}")
        for name in weights
    }
    ranked = sorted(contrib.items(), key=lambda kv: kv[1], reverse=True)
    return [name for name, val in ranked[:2] if val > 0.0]


def _sig_attr(name: str) -> str:
    return {
        "root_cause": "root_cause_signal",
        "prereq": "prereq_readiness",
        "exam": "exam_weight",
        "transfer": "transfer_potential",
        "misconception": "misconception_alignment",
    }[name]


def _knowledge_path(kg: KGReadable, tp: str) -> List[str]:
    """到 target 的 KG 前置依赖链（最底层前置在前，末尾为 target）。

    仅表达**认知依赖拓扑**（哪些前置必须先掌握），不表达任何教学法/练习顺序。
    用 get_prerequisites 递归收集全部前置，深度优先使基础前置排在前面，再拼接 target。
    注意：这是 knowledge_path，不是 teaching intervention —— 编排练习顺序属于 intervention_plan。
    """
    return _collect_prereq_chain(kg, tp) + [tp]


def _collect_prereq_chain(kg: KGReadable, tp: str) -> List[str]:
    """递归收集 tp 的全部前置依赖，深度优先，返回去重链（深层在前）。

    纯 KG 拓扑，不含教学法含义；最终面向学生的顺序由 intervention_plan 决定。
    """
    visited: set = set()
    result: List[str] = []

    def dfs(cur: str):
        for p in kg.get_prerequisites(cur):
            if p not in visited:
                visited.add(p)
                dfs(p)
                result.append(p)

    dfs(tp)
    return result


def reference_select(
    state: StudentState,
    kg: KGReadable,
    *,
    weights: Optional[Dict[str, float]] = None,
    expected_impact_gain: float = 0.15,
) -> Optional[GoalDecision]:
    """参考级 select：枚举候选 → 评分 → 取最高分 → 构建 GoalDecision。

    这是「Goal scoring model」的参考实现，演示契约如何落地。
    生产级 select()（融合实时 transfer_engine / misconception 信号、带 GoalState 持久化）
    在 Phase 1.3.3 后续实现中替换本函数，但输入/输出契约不变。
    """
    w = weights or DEFAULT_WEIGHTS
    ai_map = _build_ai_conf_map(kg)
    cands = candidate_pool(state, kg)
    if not cands:
        return None

    scored = []
    for tp in cands:
        bd = score_candidate(state, kg, tp, weights=w, ai_map=ai_map)
        is_root = (tp == state.root_cause_tp)
        blame = state.blame_of(tp)
        scored.append((bd.weighted_sum, is_root, blame, tp, bd))

    # 排序：总分高者优先；并列时优先根因，其次高 blame
    scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    _, _, _, target, bd = scored[0]

    mastery = state.mastery.get(target, 0.0)
    goal_type, horizon = _decide_horizon_and_type(target, mastery, bd.transfer_potential)
    reasons = _top_reasons(bd, w)
    path = _knowledge_path(kg, target)

    # —— 参考级 confidence 三概念拆分（生产实现可替换为校准值）——
    # knowledge_confidence: 所用 KG 边中专家边占比（AI 生成边越多/折扣越大越低）
    requires = kg.get_prerequisites(target)
    knowledge_conf = (
        min((ai_map.get((target, p), 1.0) for p in requires), default=1.0)
        if requires else 1.0
    )
    # diagnosis_confidence: misconception 判定可信度；无命中时用根因/blame 作参考代理
    mc_hits = [
        float(m.get("confidence", 0.0))
        for m in state.misconceptions
        if target in (m.get("tp_ids") or [])
    ]
    diagnosis_conf = max(mc_hits) if mc_hits else (0.6 if target == state.root_cause_tp else 0.5)

    return GoalDecision(
        target_skill=target,
        knowledge_path=path,
        reason=reasons,
        confidence=bd.action_confidence,
        confidence_detail=ConfidenceBreakdown(
            knowledge_confidence=knowledge_conf,
            diagnosis_confidence=diagnosis_conf,
            action_confidence=bd.action_confidence,
        ),
        horizon=horizon,
        goal_type=goal_type,
        expected_impact=round(bd.weighted_sum * expected_impact_gain, 4),
        score_breakdown=bd,
        weights_used=dict(w),
        intervention_plan=None,
    )
