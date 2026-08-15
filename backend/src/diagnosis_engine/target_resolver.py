"""target_resolver — MIG-01 Runtime 衔接胶水：tp_id → (domain, target)。

Runtime（``core/orchestrator``）只持有 ``tp_id`` + 作答；而规则引擎（``rule_engine``）
按 **细粒度 target**（如 ``present_perfect`` / ``relative_clause``）命中 v3.1 error_id。
本模块把 40 个 KG 节点解析为规则引擎可消费的 ``(domain, target)``，并对无法解析到
细粒度的节点提供 subdomain 级别的 v3.1 error_id 兜底，确保 Runtime 诊断路径稳定产出
v3.1 canonical error_id（绝不回退到 legacy bug_id 空间）。

约束：
  * 确定性、无 ML；仅 READ-ONLY 读取 KG（经 ``knowledge_graph.domain_taxonomy``）。
  * 不修改任何 KG 文件。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .rule_engine import ERR_UNCLASSIFIED, RuleEngine

# 策划映射：KG 节点 → 规则引擎细粒度 target（仅列出能干净对应到诊断规则的节点；
# 未列出的节点返回 None，由 subdomain 兜底处理）。依据 backend/data/knowledge_graph.json
# 的 name / sub_domain 人工对齐到 rule_engine 的 target token。
TP_TARGET_MAP: Dict[str, str] = {
    # --- grammar / verb_system ---
    "TP002": "tense",            # 谓语识别
    "TP004": "tense",            # 时态基础
    "TP005": "non_finite",       # 非谓语
    "TP006": "voice",            # 被动语态
    "TP034": "non_finite",       # 分词短语
    "TP035": "non_finite",       # 不定式短语
    "TP036": "non_finite",       # 动名词短语
    # --- grammar / agreement ---
    "TP003": "agreement",        # 主谓一致
    # --- grammar / clause ---
    "TP009": "relative_clause",  # 定语从句
    "TP010": "noun_clause",      # 名词性从句
    "TP037": "noun_clause",      # 同位语从句
    "TP038": "relative_clause",  # 非限制性定语从句
    # --- reading ---
    "TP015": "inference",        # 逻辑关系
    "TP025": "inference",        # 完形逻辑
    "TP026": "detail",           # 阅读定位
    "TP027": "main_idea",        # 七选五
    # --- vocabulary ---
    "TP017": "pos",              # 词性转换
    "TP018": "collocation",      # 固定搭配
    "TP019": "word_sense",       # 近义辨析
    "TP020": "word_sense",       # 语境推断
}

# subdomain → v3.1 error_id 兜底（细粒度 target 无法解析时使用）。
# 属于“分类级别”的 canonical 诊断，仍是 v3.1 命名空间，不退回 legacy bug_id。
SUBDOMAIN_ERROR_FALLBACK: Dict[str, str] = {
    "tense": "ERR_TENSE_FORM",
    "agreement": "ERR_SV_3RD_S",
    "verb_system": "ERR_TENSE_FORM",
    "clause": "ERR_RELATIVE_PRONOUN",
    "collocation": "ERR_COLLOC_PAY_ATTENTION",
    "word_family": "ERR_POS_ADVICE_ADVISE",
    "meaning": "ERR_WORD_UNKNOWN_1",
    "inference": "ERR_INFERENCE",
    "structure": "ERR_DETAIL_MISREAD",
    "attitude": "ERR_INFERENCE",
    "sentence_parsing": "ERR_DETAIL_MISREAD",
}


def _taxonomy_index() -> Dict[str, Tuple[str, str]]:
    """tp_id -> (domain, sub_domain)，惰性加载避免模块级重依赖。"""
    from knowledge_graph.domain_taxonomy import build_taxonomy_index
    return build_taxonomy_index()


def target_of(tp_id: Optional[str], graph=None) -> Tuple[Optional[str], Optional[str]]:
    """返回 (domain, target)。

    domain 优先取 ``graph.get_domain(tp_id)``（经 normalize_domain），否则取分类法；
    target 取 ``TP_TARGET_MAP``（细粒度），未命中返回 None（交由调用方 subdomain 兜底）。
    """
    if not tp_id:
        return None, None
    domain = None
    if graph is not None:
        try:
            domain = graph.get_domain(tp_id)
        except Exception:
            domain = None
    target = TP_TARGET_MAP.get(tp_id)
    if domain is None:
        try:
            idx = _taxonomy_index()
            dom_sub = idx.get(tp_id)
            if dom_sub:
                domain = dom_sub[0]
        except Exception:
            pass
    return domain, target


def subdomain_of(tp_id: Optional[str], graph=None) -> Optional[str]:
    """返回 tp_id 的 sub_domain（用于兜底 error_id 解析）。"""
    if not tp_id:
        return None
    try:
        idx = _taxonomy_index()
        dom_sub = idx.get(tp_id)
        if dom_sub:
            return dom_sub[1]
    except Exception:
        pass
    return None


def fallback_error_id(tp_id: Optional[str], graph=None) -> Optional[str]:
    """细粒度 target 无法解析时，按 subdomain 给出 v3.1 error_id 兜底。"""
    sd = subdomain_of(tp_id, graph=graph)
    if sd is None:
        return None
    return SUBDOMAIN_ERROR_FALLBACK.get(sd)


def resolve_cause_distribution(tp_id: Optional[str], student_answer: str,
                               correct_answer: str,
                               graph=None) -> List[Dict[str, Any]]:
    """W6-DX2：tp_id 视角下的「多因分布」诊断。

    把 ``tp_id`` 经 ``target_of`` 解析为 ``(domain, target)``，再交给 ``RuleEngine``
    产出同一 evidence 的 canonical 概率分布（确定性、无 ML、ADR-001/002 合规）。

    - 解析到细粒度 ``(domain, target)`` → 直接返回规则引擎的分布。
    - 仅能 subdomain 兜底（无细粒度 target）→ 以兜底 error_id 作为单点分布（诚实、可审计）。
    - 完全无法解析 → 单点 ``ERR_UNCLASSIFIED``。
    """
    domain, target = target_of(tp_id, graph=graph)
    if domain is not None and target is not None:
        return RuleEngine().diagnose_distribution(domain, target, student_answer, correct_answer)
    fid = fallback_error_id(tp_id, graph=graph)
    if fid is not None:
        return [{
            "error_id": fid,
            "probability": 1.0,
            "confidence": 0.9,
            "reason": f"subdomain 兜底（tp_id={tp_id} 无法解析细粒度 target）",
            "related_tp_ids": [],
        }]
    return [{
        "error_id": ERR_UNCLASSIFIED,
        "probability": 1.0,
        "confidence": 0.5,
        "reason": f"无法解析 tp_id={tp_id}",
        "related_tp_ids": [],
    }]
