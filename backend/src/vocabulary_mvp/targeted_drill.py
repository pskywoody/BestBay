"""targeted_drill.py — Wave 2 M7 Targeted Drill 编排（Vocab MVP 薄层）。

🔴 硬约束（plan §2.4 / §4）：
  * 仅在此处出现 ask(user_answer)（经 session_io.ask）；复用既有 ProductLoop.run_step。
  * 不创建第二套 StudentModel；不新增 mastery / EMA / priority / word_state。
  * 不接 ERR_VOCAB_* diagnosis（那属 M8 接线）—— 仅复用 run_step 既有行为，
    运行结果里的 ERR_VOCAB_* 归因来自 run_step 内部既有诊断链，非本模块新增。
  * 题目来源为 REAL 题库（默认 data/questions/vocab_bank.json）；
    经 question_validator 校验 + classify_bank 排除破损 FIXTURE（16 个 exam_like/*.json）。

流程：
  load_drill_questions(bank_path) -> 仅取 REAL 且校验通过的题目
  questions_for_words(words, items) -> 按目标弱信号词（confusion_pair / answer 命中）筛选
  run_drill(session, loop, items, ask_fn) -> 逐题 ask -> run_step -> 收集 rec
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Callable, Dict, List, Tuple

from .question_validator import classify_bank, validate_vocab_question
from .session_io import ask
from .diagnosis_bridge import diagnose_vocab

# 默认 REAL 题库（仓库根 data/questions/vocab_bank.json）。
# __file__ 位于 backend/src/vocabulary_mvp/targeted_drill.py，需 4 级 dirname 回到仓库根。
_DEFAULT_BANK = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "data", "questions", "vocab_bank.json",
)


def load_drill_questions(bank_path: str = None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """从题库加载 REAL 且校验通过的 drill 题目。

    返回 (items, skipped_reasons)。
      - 破损 FIXTURE 题库整体排除（classify_bank != "REAL"）；
      - 单题校验失败（validate_vocab_question）被跳过并记录原因；
      - 仅返回可安全用于 Targeted Drill 的 REAL 题目（已标注 _domain / question_type / tp_id）。
    """
    bank_path = bank_path or _DEFAULT_BANK
    skipped: List[str] = []
    kind = classify_bank(bank_path)
    if kind != "REAL":
        skipped.append(f"FIXTURE excluded: {bank_path} (classify_bank={kind})")
        return [], skipped

    with open(bank_path, encoding="utf-8") as f:
        data = json.load(f)

    items: List[Dict[str, Any]] = []
    for qid, it in data.items():
        if qid == "_meta" or not isinstance(it, dict):
            continue
        item = dict(it)
        item["_domain"] = item.get("_domain") or "vocab"
        item.setdefault("question_type", item.get("question_type") or "vocab_confusion")
        tp = item.get("tp_id") or item.get("misconception_target")
        if tp:
            item["tp_id"] = tp
        ok, errs = validate_vocab_question(item)
        if not ok:
            skipped.append(f"{qid}: " + "; ".join(errs))
            continue
        items.append(item)
    return items, skipped


def questions_for_words(words: List[str], items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按目标词筛选 drill 题目：confusion_pair 含该词，或 answer / options 命中该词。

    words 为空时返回全部 items（无筛选）。
    """
    if not words:
        return list(items)
    words_l = [w.strip().lower() for w in words if w]
    if not words_l:
        return list(items)
    out: List[Dict[str, Any]] = []
    for it in items:
        pair = (it.get("confusion_pair") or "").lower()
        answer = (it.get("correct_answer") or it.get("answer") or "").lower()
        opts = " ".join(str(o).lower() for o in (it.get("options") or []))
        blob = f"{pair} {answer} {opts}"
        if any(w and w in blob for w in words_l):
            out.append(it)
    return out


def run_drill(session, loop, items: List[Dict[str, Any]],
             ask_fn: Callable[[Dict[str, Any]], str] = ask,
             today: str = None) -> List[Dict[str, Any]]:
    """逐题：ask 真实作答 -> 复用既有 ProductLoop.run_step -> M8 诊断桥 -> 收集 rec。

    不在此处写 StudentModel；run_step 内部经 canonical StudentModel.update 唯一 sink 落库
    （单 StudentModel，无第二套状态）。M8 诊断桥仅向既有 model.misconception_memory
    追加跨错题稳定错误模式（不调 model.update，避免双写 BKT）。调用方负责 save 持久化。
    """
    today = today or datetime.now().date().isoformat()
    recs: List[Dict[str, Any]] = []
    for item in items:
        user_answer = ask_fn(item)
        rec = loop.run_step(session, item, user_answer)
        # M8：仅对 vocab 域题接 ERR_VOCAB_* 确定性诊断（附加键，不覆盖 run_step 既有产出）。
        domain = item.get("_domain") or item.get("domain") or "vocab"
        if str(domain).startswith("vocab"):
            m8 = diagnose_vocab(item, user_answer, session.model, today=today)
            rec["m8_diagnosis"] = m8
            rec["canonical_error_id"] = m8["canonical_error_id"]
            rec["vocab_evidence"] = m8["evidence"]
            rec["misconception_recorded"] = m8["misconception_recorded"]
        recs.append(rec)
    return recs
