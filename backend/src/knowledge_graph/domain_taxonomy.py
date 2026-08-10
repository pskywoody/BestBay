# domain_taxonomy.py — Phase 1.3.0-A 认知操作系统知识地图 · 域名分类法 (v2)
"""
English > Grammar / Reading / Writing / Vocabulary 一级域分类法。

这是 Knowledge Graph v2（Cognitive OS 知识地图）的**唯一权威分类来源**
(single source of truth）。domain.py、apply_domain_taxonomy.py、
qa_verify_phase130.py 以及 graph / validator 都从此处取值，避免分类漂移。

相比 Phase 1.3.0 早期脚手架的 `lexical`，v2 采用用户规格指定的 `vocabulary`
作为一级域名称（见 Phase 1.3.0-A 任务规格：English > ... > Vocabulary）。
"""
from typing import Dict, List

# ---------------------------------------------------------------------------
# 一级域
# ---------------------------------------------------------------------------
ALLOWED_DOMAINS = ("grammar", "reading", "writing", "vocabulary")

DOMAIN_LABELS = {
    "grammar": "语法",
    "reading": "阅读",
    "writing": "写作",
    "vocabulary": "词汇",
}

# ---------------------------------------------------------------------------
# 向后兼容别名（Phase 1.3.0-A freeze hardening）
# ---------------------------------------------------------------------------
# 早期脚手架用 `lexical` 表示词汇域，v2 规格统一为 `vocabulary`。
# 任何读取 domain 的地方都应经过 normalize_domain()，使遗留数据（含 "lexical"）
# 不会触发校验失败，也不污染 Transfer Engine / 历史数据。
DOMAIN_ALIASES = {"lexical": "vocabulary"}


def normalize_domain(domain: str):
    """把历史别名（lexical）归一化为当前规范名（vocabulary）。

    未知值（含 None / 空串）原样返回，交由下游的 null/empty 检查处理。
    """
    if domain is None:
        return None
    return DOMAIN_ALIASES.get(domain, domain)


# 二级域（按一级域分组）。这是用户规格中的「第一版」示例 + 既有 40 节点已落地的细分，
# 不追求完整（spec: "不要追求完整"）。
ALLOWED_SUBDOMAINS = {
    "grammar": {"verb_system", "clause", "agreement", "tense", "sentence_pattern"},
    "reading": {"sentence_parsing", "inference", "attitude", "structure"},
    "writing": {"sentence_upgrade", "coherence", "argument", "expression"},
    "vocabulary": {"meaning", "collocation", "word_family"},
}

SUBDOMAIN_LABELS = {
    "verb_system": "动词系统",
    "clause": "从句",
    "agreement": "主谓一致",
    "tense": "时态",
    "sentence_pattern": "句型",
    "sentence_parsing": "句子切分",
    "inference": "推理",
    "attitude": "态度指代",
    "structure": "结构",
    "sentence_upgrade": "句型升级",
    "coherence": "连贯",
    "argument": "论证",
    "expression": "表达",
    "meaning": "词义",
    "collocation": "搭配",
    "word_family": "词族",
}

ALLOWED_SKILL_TYPES = ("recognition", "application", "production")

# ---------------------------------------------------------------------------
# 每个 TP 的 domain / sub_domain 映射（权威，覆盖全部 40 节点）
# ---------------------------------------------------------------------------
SUBDOMAIN_MAP = {
    "grammar": {
        "verb_system": ["TP002", "TP005", "TP006", "TP007", "TP008",
                         "TP029", "TP030", "TP034", "TP035", "TP036"],
        "clause": ["TP009", "TP010", "TP011", "TP012", "TP028",
                   "TP037", "TP038", "TP039", "TP040"],
        "agreement": ["TP003"],
        "tense": ["TP004"],
        "sentence_pattern": ["TP001", "TP031", "TP032", "TP033"],
    },
    "reading": {
        "sentence_parsing": ["TP013"],
        "attitude": ["TP014"],
        "inference": ["TP015", "TP025"],
        "structure": ["TP016", "TP026", "TP027"],
    },
    "writing": {
        "sentence_upgrade": ["TP021", "TP022"],
        "argument": ["TP023"],
        "coherence": ["TP024"],
    },
    "vocabulary": {
        "word_family": ["TP017", "TP019"],
        "collocation": ["TP018"],
        "meaning": ["TP020"],
    },
}

SKILL_TYPE_BY_DOMAIN = {
    "grammar": "recognition",
    "reading": "application",
    "writing": "production",
    "vocabulary": "recognition",
}

# exam_usage 按一级域的「题型权重列表」（顺序即权重降序，见 EXAM_USAGE_WEIGHT_LADDER）
EXAM_USAGE_BY_DOMAIN = {
    "grammar": ["grammar_fill", "reading", "writing"],
    "reading": ["reading"],
    "writing": ["writing"],
    "vocabulary": ["reading", "writing", "cloze"],
}
# 特殊覆盖：TP025 完形逻辑 -> [cloze, reading]；TP028 语法填空预测 -> [grammar_fill]
EXAM_USAGE_OVERRIDE = {
    "TP025": ["cloze", "reading"],
    "TP028": ["grammar_fill"],
}

# 题型权重阶梯：列表第 i 项权重 = LADDER[i]（超出长度则截断）
EXAM_USAGE_WEIGHT_LADDER = [0.95, 0.70, 0.55, 0.40, 0.30]

# 迁移边默认权重（占位，后续可按实证调参；用户规格仅要求骨架）
TRANSFER_DEFAULT_WEIGHT = 0.7


def exam_usage_to_weights(sections: List[str]) -> Dict[str, float]:
    """把题型列表转换为 {题型: 权重} 映射。权重按列表顺序降序。"""
    return {
        s: EXAM_USAGE_WEIGHT_LADDER[i]
        for i, s in enumerate(sections)
        if i < len(EXAM_USAGE_WEIGHT_LADDER)
    }


def transfer_to_weighted(tp_ids: List[str],
                         weight: float = TRANSFER_DEFAULT_WEIGHT) -> List[dict]:
    """把下游 tp 列表转换为 [{tp, weight}] 加权迁移边。"""
    return [{"tp": t, "weight": weight} for t in tp_ids]


def build_taxonomy_index() -> Dict[str, tuple]:
    """tp_id -> (domain, sub_domain)。"""
    index: Dict[str, tuple] = {}
    for domain, subs in SUBDOMAIN_MAP.items():
        for sub_domain, tp_ids in subs.items():
            for tp_id in tp_ids:
                index[tp_id] = (domain, sub_domain)
    return index


def get_taxonomy_tree() -> dict:
    """序列化为树形结构，供文档/前端使用。

    返回：{"English": {domain: {"label": ..., "sub_domains": {sd: label, ...}}, ...}}
    """
    return {
        "English": {
            d: {
                "label": DOMAIN_LABELS[d],
                "sub_domains": {
                    sd: SUBDOMAIN_LABELS.get(sd, sd)
                    for sd in sorted(ALLOWED_SUBDOMAINS[d])
                },
            }
            for d in ALLOWED_DOMAINS
        }
    }
