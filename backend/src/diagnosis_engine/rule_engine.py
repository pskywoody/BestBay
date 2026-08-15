"""rule_engine — MIG-01 合并后的确定性规则诊断（canonical v3.1 error_id 生产者）。

把 A-R2 ``backend/diagnosis/rules/*`` + ``data/kg/error_patterns.json`` 分类法并入
权威 ``backend/src/diagnosis_engine/``，使 Runtime 诊断路径产出 **v3.1 canonical
error_id**（如 ``ERR_TENSE_FORM``），替换 legacy ``bug_library.json`` 的 ``bug_id`` 空间。

设计约束（与 A-R2 一致）：
  * NO machine learning — pure rule-based expert system。
  * Deterministic, auditable IF/THEN rules（见 ``GRAMMAR_RULES`` / ``VOCAB_RULES`` /
    ``READING_RULES``）。
  * Does NOT modify the KG；只 READ-ONLY 读取 classification 资产
    （``data/kg/error_patterns.json``）来富集 evidence / teaching_hint /
    related_tp_ids（``caused_by``）。``error_id`` 永远来自该分类法 —— 绝不在此发明。

典型调用（被 ``DiagnosisService.diagnose`` 使用）：：

    re = RuleEngine().diagnose(domain="grammar", target="present_perfect",
                               student_answer="went", correct_answer="gone")
    # re.error_id == "ERR_TENSE_FORM"
    # re.evidence == ["现在完成时要求 have/has + 过去分词，误用了过去式", "症状：...", ...]
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# rule_engine.py 位于 backend/src/diagnosis_engine/；向上两级到 backend/，再向上一级到仓库根 bestbay/
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(_HERE))
_REPO_ROOT = os.path.dirname(_BACKEND_DIR)
_DEFAULT_KG_DIR = os.path.join(_REPO_ROOT, "data", "kg")

ERR_UNCLASSIFIED = "ERR_UNCLASSIFIED"


# ---------------------------------------------------------------------------
# Lexicon helpers（确定性、无 ML 的语言学特征，移植自 A-R2 rules/lexicon.py）
# ---------------------------------------------------------------------------
_IRREGULAR: Dict[str, Dict[str, str]] = {
    "go": {"ed": "went", "pp": "gone"},
    "eat": {"ed": "ate", "pp": "eaten"},
    "see": {"ed": "saw", "pp": "seen"},
    "take": {"ed": "took", "pp": "taken"},
    "make": {"ed": "made", "pp": "made"},
    "do": {"ed": "did", "pp": "done"},
    "be": {"ed": "was", "pp": "been"},
    "write": {"ed": "wrote", "pp": "written"},
    "speak": {"ed": "spoke", "pp": "spoken"},
    "break": {"ed": "broke", "pp": "broken"},
    "choose": {"ed": "chose", "pp": "chosen"},
    "drive": {"ed": "drove", "pp": "driven"},
    "know": {"ed": "knew", "pp": "known"},
    "throw": {"ed": "threw", "pp": "thrown"},
    "fly": {"ed": "flew", "pp": "flown"},
    "draw": {"ed": "drew", "pp": "drawn"},
    "grow": {"ed": "grew", "pp": "grown"},
    "blow": {"ed": "blew", "pp": "blown"},
    "teach": {"ed": "taught", "pp": "taught"},
    "catch": {"ed": "caught", "pp": "caught"},
    "bring": {"ed": "brought", "pp": "brought"},
    "think": {"ed": "thought", "pp": "thought"},
    "buy": {"ed": "bought", "pp": "bought"},
    "seek": {"ed": "sought", "pp": "sought"},
    "begin": {"ed": "began", "pp": "begun"},
    "sing": {"ed": "sang", "pp": "sung"},
    "ring": {"ed": "rang", "pp": "rung"},
    "drink": {"ed": "drank", "pp": "drunk"},
    "come": {"ed": "came", "pp": "come"},
    "become": {"ed": "became", "pp": "become"},
    "run": {"ed": "ran", "pp": "run"},
    "fall": {"ed": "fell", "pp": "fallen"},
    "forget": {"ed": "forgot", "pp": "forgotten"},
    "give": {"ed": "gave", "pp": "given"},
}

_IRREGULAR_ED = {v["ed"] for v in _IRREGULAR.values()}
_IRREGULAR_PP = {v["pp"] for v in _IRREGULAR.values()}

KNOWN_VOCAB: set = {
    "receive", "accept", "believe", "achieve", "decide", "practice",
    "finish", "enjoy", "suggest", "consider", "refuse", "expect",
    "mistake", "decision", "problem", "answer", "question", "music",
    "listen", "read", "write", "speak", "go", "gone", "went", "make",
    "do", "who", "which", "that", "whether", "when", "where", "why",
}

_VERB_LEMMAS = set(_IRREGULAR.keys()) | {
    "play", "watch", "study", "try", "cry", "love", "help", "look",
    "want", "need", "eat", "see", "take", "come", "get", "put", "cut",
}

_PREP = {"to", "of", "in", "on", "at", "for", "with", "by", "from", "about"}

# Relative pronouns (canonical set used by relative-clause diagnosis).
_REL_PRON = {"which", "that", "who", "whom", "whose"}


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def form_of(word: str) -> str:
    """Return a coarse verb-form tag for ``word``."""
    w = _norm(word)
    if not w:
        return "EMPTY"
    if w.startswith("to ") and len(w.split()) == 2:
        return "V-inf"
    if w in _IRREGULAR_ED:
        return "V-ed"
    if w in _IRREGULAR_PP:
        return "V-p.p"
    if w.endswith("ing"):
        return "V-ing"
    if w.endswith("ed") or (w.endswith("d") and not w.endswith("id")):
        return "V-ed"
    if w.endswith("es") or (w.endswith("s") and not w.endswith("ss")):
        return "V-s"
    return "V-base"


def pos_of(word: str) -> str:
    """Coarse part-of-speech tag."""
    w = _norm(word)
    if not w:
        return "EMPTY"
    if w in _PREP:
        return "PREP"
    if form_of(w) != "V-base" or w in _VERB_LEMMAS:
        return "VERB"
    if w in ("receive", "mistake", "decision", "problem", "answer",
             "question", "music", "practice", "help", "look"):
        return "NOUN"
    if w in ("happy", "big", "small", "red", "blue", "good", "bad"):
        return "ADJ"
    return "OTHER"


def lemma_of(word: str) -> str:
    """Best-effort base form (for matching make/do etc.)."""
    w = _norm(word)
    for lemma, forms in _IRREGULAR.items():
        if w in (forms["ed"], forms["pp"]):
            return lemma
    if w.endswith("ing"):
        return w[:-3]
    if w.endswith("ed"):
        return w[:-2]
    if w.endswith("es"):
        return w[:-2]
    if w.endswith("s"):
        return w[:-1]
    return w


def first_word(phrase: str) -> str:
    return _norm(phrase).split()[0] if _norm(phrase).split() else ""


def is_known_word(word: str) -> bool:
    return _norm(word) in KNOWN_VOCAB or lemma_of(word) in _VERB_LEMMAS


def normalized(answer: str) -> str:
    return _norm(answer)


# ---------------------------------------------------------------------------
# Rule type
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    rule_id: str
    error_id: str
    confidence: float
    reason: str
    when: Any  # Callable[[Dict[str, Any]], bool]

    def matches(self, context: Dict[str, Any]) -> bool:
        try:
            return bool(self.when(context))
        except Exception:
            return False


# ---------------------------------------------------------------------------
# Rule sets（error_id 全部来自 data/kg/error_patterns.json，绝不在此发明）
# ---------------------------------------------------------------------------
def _t(ctx: Dict[str, Any], *names: str) -> bool:
    t = (ctx.get("target") or "").lower()
    return t in {n.lower() for n in names}


GRAMMAR_RULES: List[Rule] = [
    Rule(
        rule_id="R_TENSE_PRESENT_PERFECT",
        error_id="ERR_TENSE_FORM",
        confidence=0.92,
        reason="现在完成时要求 have/has + 过去分词，误用了过去式",
        when=lambda c: (
            _t(c, "present_perfect", "tense")
            and c["answer_form"] == "V-ed"
            and c["expected_form"] == "V-p.p"
        ),
    ),
    Rule(
        rule_id="R_TENSE_PAST_SIMPLE",
        error_id="ERR_TENSE_FORM",
        confidence=0.90,
        reason="一般过去时要求动词过去式，误用了动词原形",
        when=lambda c: (
            _t(c, "past_simple", "tense")
            and c["answer_form"] == "V-base"
            and c["expected_form"] == "V-ed"
        ),
    ),
    Rule(
        rule_id="R_NONFINITE_INFINITIVE",
        error_id="ERR_TO_VS_ING",
        confidence=0.88,
        reason="此处需动词不定式(to do)，误用了动名词(-ing)",
        when=lambda c: (
            _t(c, "infinitive", "non_finite", "to_vs_ing")
            and c["answer_form"] == "V-ing"
            and c["expected_form"] == "V-inf"
        ),
    ),
    Rule(
        rule_id="R_NONFINITE_GERUND",
        error_id="ERR_TO_VS_ING",
        confidence=0.88,
        reason="此处需动名词(-ing)，误用了动词不定式(to do)",
        when=lambda c: (
            _t(c, "gerund", "non_finite", "to_vs_ing")
            and c["answer_form"] == "V-inf"
            and c["expected_form"] == "V-ing"
        ),
    ),
    Rule(
        rule_id="R_AGREEMENT_SVA",
        error_id="ERR_SV_3RD_S",
        confidence=0.89,
        reason="主语为第三人称单数时，谓语动词需加 -s，误用原形",
        when=lambda c: (
            _t(c, "agreement", "sv", "subject_verb")
            and c["answer_form"] == "V-base"
            and c["expected_form"] == "V-s"
        ),
    ),
    Rule(
        rule_id="R_CLAUSE_RELATIVE_PRONOUN",
        error_id="ERR_RELATIVE_PRONOUN",
        confidence=0.85,
        reason="关系从句中关系代词误用（which/that/who/whom/whose 错配）",
        when=lambda c: (
            _t(c, "relative_clause", "relative")
            and (c["answer_lemma"] in _REL_PRON)
            and (c["expected_lemma"] in _REL_PRON)
            and c["answer_lemma"] != c["expected_lemma"]
        ),
    ),
    Rule(
        rule_id="R_CLAUSE_NOUN_MARKER",
        error_id="ERR_NOUN_CLAUSE_THAT_WHAT",
        confidence=0.84,
        reason="名词性从句表达‘是否’应用 whether，误用了 that",
        when=lambda c: (
            _t(c, "noun_clause")
            and lemma_of(c["student_answer"]) == "that"
            and lemma_of(c["correct_answer"]) == "whether"
        ),
    ),
    Rule(
        rule_id="R_VOICE_ACTIVE_PASSIVE",
        error_id="ERR_ACTIVE_PASSIVE_CONFUSION",
        confidence=0.86,
        reason="语态错误：主动与被动混淆（该用被动时用了主动，或反之）",
        when=lambda c: (
            (c.get("domain") or "").lower() == "grammar"
            and _t(c, "voice", "active_passive")
            and not c["is_correct"]
        ),
    ),
    # --- K-T01 KG Ontology Expansion: article / preposition / mood ----------
    # 以下三类 grammar sub_category 先前无确定性规则（诊断兜底 ERR_UNCLASSIFIED），
    # 现补确定性 Rule：error_id 取自 data/kg/error_patterns.json（绝不在此发明），
    # training_actions.json 已含对应 target_error（TA_* 映射就绪）。
    Rule(
        rule_id="R_ARTICLE_MISSING",
        error_id="ERR_ARTICLE_MISSING",
        confidence=0.85,
        reason="冠词缺失/误用：该用 a/an/the 处缺省或错用（如泛指缺 a、专有名词误加 the）",
        when=lambda c: (
            _t(c, "article")
            and not c["is_correct"]
        ),
    ),
    Rule(
        rule_id="R_PREP_IN_ON_AT",
        error_id="ERR_PREP_IN_ON_AT",
        confidence=0.85,
        reason="介词混淆：in/on/at 等时间/地点介词误用（如 at Monday / in the morning 错配）",
        when=lambda c: (
            _t(c, "preposition")
            and not c["is_correct"]
        ),
    ),
    Rule(
        rule_id="R_MOOD_PARALLEL",
        error_id="ERR_CONJ_PARALLEL",
        confidence=0.84,
        reason="并列/语气一致：并列结构不对称、连词误用（如 he likes swimming and to fish）",
        when=lambda c: (
            _t(c, "mood")
            and not c["is_correct"]
        ),
    ),
]

VOCAB_RULES: List[Rule] = [
    Rule(
        rule_id="R_COLLOC_MAKE_DO",
        error_id="ERR_COLLOC_MAKE_PROGRESS",
        confidence=0.90,
        reason="固定搭配错误：此处应为 make + 名词，误用了 do",
        when=lambda c: (
            _t(c, "collocation")
            and first_word(c["student_answer"]) == "do"
            and first_word(c["correct_answer"]) == "make"
        ),
    ),
    Rule(
        rule_id="R_COLLOC_GENERIC",
        error_id="ERR_COLLOC_PAY_ATTENTION",
        confidence=0.86,
        reason="固定搭配错误：动词/形容词与介词或搭档词不匹配",
        when=lambda c: (
            _t(c, "collocation")
            and not c["is_correct"]
        ),
    ),
    Rule(
        rule_id="R_VOCAB_WORD_SENSE",
        error_id="ERR_WORD_CONFUSION_AE",
        confidence=0.85,
        reason="词义混淆：近形/近义单词误用（如 affect/effect）",
        when=lambda c: (
            _t(c, "word_sense", "word_confusion")
            and not c["is_correct"]
        ),
    ),
    Rule(
        rule_id="R_VOCAB_POS",
        error_id="ERR_POS_ADVICE_ADVISE",
        confidence=0.85,
        reason="词性错误：名词/动词或形容词/副词混淆（如 advice/advise）",
        when=lambda c: (
            _t(c, "pos", "part_of_speech")
            and not c["is_correct"]
        ),
    ),
    Rule(
        rule_id="R_VOCAB_UNKNOWN",
        error_id="ERR_WORD_UNKNOWN_1",
        confidence=0.80,
        reason="生词/未识别词：作答词不在已知词汇表中",
        when=lambda c: (
            _t(c, "word_unknown")
            and not c["is_correct"]
            and not is_known_word(c["student_answer"])
        ),
    ),
]

# reading 技能题：failed skill 由 question target 给定（确定性映射，无 NLP/ML）
READING_MAP = {
    "detail": "ERR_DETAIL_MISREAD",
    "inference": "ERR_INFERENCE",
    "main_idea": "ERR_MAIN_IDEA",
    "purpose": "ERR_DETAIL_MISREAD",
    "reference": "ERR_DETAIL_MISREAD",
    "word_guess": "ERR_DETAIL_MISREAD",
    "logic_relation": "ERR_INFERENCE",
    "tone": "ERR_INFERENCE",
}


def _make_reading(rule_id: str, target: str, error_id: str, reason: str) -> Rule:
    return Rule(
        rule_id=rule_id,
        error_id=error_id,
        confidence=0.82,
        reason=reason,
        when=(lambda c, _tgt=target: (
            (c.get("domain") or "").lower() == "reading"
            and (c.get("target") or "").lower() == _tgt
            and not c["is_correct"]
        )),
    )


READING_RULES: List[Rule] = [
    _make_reading("R_READ_DETAIL", "detail",
                  "ERR_DETAIL_MISREAD",
                  "细节题错误：未能根据题干关键词回原文定位具体信息"),
    _make_reading("R_READ_INFERENCE", "inference",
                  "ERR_INFERENCE",
                  "推断题错误：未能基于原文隐含逻辑推断言外之意/作者态度"),
    _make_reading("R_READ_MAIN_IDEA", "main_idea",
                  "ERR_MAIN_IDEA",
                  "主旨题错误：未能概括全文/段落主旨（topic sentence / summary）"),
]

# 全部规则：grammar -> vocabulary -> reading（优先级）
ALL_RULES: List[Rule] = GRAMMAR_RULES + VOCAB_RULES + READING_RULES


# ---------------------------------------------------------------------------
# Rule engine
# ---------------------------------------------------------------------------
@dataclass
class RuleResult:
    error_id: Optional[str]
    confidence: float
    evidence: List[str] = field(default_factory=list)
    is_correct: bool = False
    teaching_hint: str = ""
    related_tp_ids: List[str] = field(default_factory=list)
    # W6-DX2：多因分布（同一 evidence 可指向多个 canonical 机制，各带概率）。
    # diagnose() 仍返回「单点」error_id（取分布 argmax，保持下游兼容），
    # 但把完整可审计分布附在此字段供调用方按需消费（不假闭环、可归一化）。
    candidates: List[Dict[str, Any]] = field(default_factory=list)


class RuleEngine:
    """Deterministic rule-based diagnoser producing v3.1 canonical error_id."""

    def __init__(self, rules: Optional[List[Rule]] = None,
                 kg_dir: str = _DEFAULT_KG_DIR):
        self.rules = rules if rules is not None else ALL_RULES
        self.taxonomy = self._load_taxonomy(kg_dir)

    # ---- read-only taxonomy enrichment --------------------------------
    @staticmethod
    def _load_taxonomy(kg_dir: str) -> Dict[str, Dict[str, Any]]:
        path = os.path.join(kg_dir, "error_patterns.json")
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return {}
        out: Dict[str, Dict[str, Any]] = {}
        for e in data.get("errors", []):
            out[e.get("id")] = {
                "name": e.get("name", ""),
                "symptom": e.get("symptom", ""),
                "caused_by": e.get("caused_by", []),
                "category": e.get("category", ""),
                "sub_category": e.get("sub_category", ""),
                "fixed_by": e.get("fixed_by", []),
            }
        return out

    # ---- context -------------------------------------------------------
    def _build_context(self, domain: str, target: str,
                       student_answer: str, correct_answer: str) -> Dict[str, Any]:
        sa = normalized(student_answer)
        ca = normalized(correct_answer)
        return {
            "domain": domain,
            "target": target,
            "student_answer": student_answer,
            "correct_answer": correct_answer,
            "student_norm": sa,
            "correct_norm": ca,
            "is_correct": sa == ca,
            "answer_form": form_of(student_answer),
            "expected_form": form_of(correct_answer),
            "answer_lemma": lemma_of(student_answer),
            "expected_lemma": lemma_of(correct_answer),
            "answer_pos": pos_of(student_answer),
            "expected_pos": pos_of(correct_answer),
        }

    # ---- diagnose ------------------------------------------------------
    def diagnose(self, domain: str, target: str,
                 student_answer: str, correct_answer: str) -> RuleResult:
        ctx = self._build_context(domain, target, student_answer, correct_answer)
        dist = self.diagnose_distribution(domain, target, student_answer, correct_answer)
        if ctx["is_correct"]:
            return RuleResult(
                error_id=None,
                confidence=1.0,
                evidence=["作答正确，无误判"],
                is_correct=True,
                candidates=dist,
            )
        for rule in self.rules:
            if rule.matches(ctx):
                res = self._to_result(rule, ctx)
                res.candidates = dist
                return res
        return RuleResult(
            error_id=ERR_UNCLASSIFIED,
            confidence=0.5,
            evidence=[
                "未归类的错误（无匹配规则）",
                f"作答='{student_answer}' 正确='{correct_answer}'",
            ],
            is_correct=False,
            candidates=dist,
        )

    # ---- diagnose_distribution（W6-DX2：多因分布）-------------------------
    def diagnose_distribution(self, domain: str, target: str,
                              student_answer: str,
                              correct_answer: str) -> List[Dict[str, Any]]:
        """W6-DX2：返回「同一 evidence → 多 canonical 机制」的概率分布（非 greedy 单点）。

        与 ``diagnose`` 同源、确定性、可审计、无 ML（ADR-002）；所有 ``error_id`` 仍来自
        ``data/kg/error_patterns.json``（绝不在此发明，ADR-001 合规）。

        - 作答正确 → 单点 ``{error_id: None, probability: 1.0}``（无误判）。
        - 无匹配规则 → 单点 ``ERR_UNCLASSIFIED``（诚实兜底，非假闭环）。
        - 命中 ≥1 条规则 → 按 **canonical error_id** 聚合（多条规则可映射到同一 error_id），
          权重取各规则 ``confidence``，按总权重归一化为概率分布；可审计（每候选带 confidence + reason）。

        :return: 已归一化、按概率降序的候选列表 ``[{error_id, probability, confidence,
                 reason, related_tp_ids}, ...]``（``sum(probability) == 1.0``）。
        """
        ctx = self._build_context(domain, target, student_answer, correct_answer)
        if ctx["is_correct"]:
            return [{
                "error_id": None,
                "probability": 1.0,
                "confidence": 1.0,
                "reason": "作答正确，无误判",
                "related_tp_ids": [],
            }]
        matched = [r for r in self.rules if r.matches(ctx)]
        if not matched:
            return [{
                "error_id": ERR_UNCLASSIFIED,
                "probability": 1.0,
                "confidence": 0.5,
                "reason": "未归类（无匹配规则）",
                "related_tp_ids": [],
            }]
        # 聚合到 canonical error_id：多条规则可指向同一 error_id（多因）
        by_eid: Dict[str, Dict[str, Any]] = {}
        for r in matched:
            info = self.taxonomy.get(r.error_id, {})
            entry = by_eid.setdefault(r.error_id, {
                "error_id": r.error_id,
                "weight": 0.0,
                "confidence": 0.0,
                "reasons": [],
                "related_tp_ids": [],
            })
            entry["weight"] += r.confidence
            entry["confidence"] = max(entry["confidence"], r.confidence)
            entry["reasons"].append(r.reason)
            entry["related_tp_ids"].extend(info.get("caused_by", []))
        total = sum(e["weight"] for e in by_eid.values()) or 1.0
        dist: List[Dict[str, Any]] = []
        for e in by_eid.values():
            dist.append({
                "error_id": e["error_id"],
                "probability": round(e["weight"] / total, 4),
                "confidence": round(e["confidence"], 4),
                "reason": "；".join(e["reasons"]),
                "related_tp_ids": sorted(set(e["related_tp_ids"])),
            })
        dist.sort(key=lambda c: (-c["probability"], -c["confidence"]))
        return dist

    def _to_result(self, rule: Rule, ctx: Dict[str, Any]) -> RuleResult:
        ev = [rule.reason]
        info = self.taxonomy.get(rule.error_id, {})
        if info.get("symptom"):
            ev.append(f"症状：{info['symptom']}")
        if info.get("name"):
            ev.append(f"类型：{info['name']}")
        ev.append(f"作答='{ctx['student_answer']}' 正确='{ctx['correct_answer']}'")
        return RuleResult(
            error_id=rule.error_id,
            confidence=rule.confidence,
            evidence=ev,
            is_correct=False,
            teaching_hint=(info.get("symptom") or rule.reason),
            related_tp_ids=list(info.get("caused_by", [])),
        )


# Convenience alias kept for A-R2-era callers/tests.
Diagnoser = RuleEngine
