# -*- coding: utf-8 -*-
"""diagnosis_bridge.py — Wave 2 M8 Diagnosis 桥（Vocab MVP 薄层）。

把 Vocab 域的**确定性**诊断接到既有的单一 StudentModel 记忆层：

  * ``vocabulary_expert.diagnose(question_type, user_answer, correct_answer, context)``
    -> 实例级 ``ERR_VOCAB_*``（纯函数、无 KG 副作用、确定性）。
  * ``id_resolver.instance_to_canonical`` 映射 实例级 -> canonical 机制
    （如 ERR_VOCAB_AFFECT_EFFECT -> ERR_VOCAB_CONFUSION_PAIR）。
  * ``normalize_evidence(extract_evidence_fn=vocabulary_expert.extract_evidence)``
    富化 canonical Evidence（confusion_pair / 描述 / 训练动作，conform evidence.schema.v1）。
  * 仅错误答案时 ``model.misconception_memory.record(bug_id=canonical_eid, tp_id, timestamp)``，
    把跨错题的稳定错误模式写入既有单一 MisconceptionMemory。

🔴 硬约束（plan §2.4 / Readiness Check / ADR-001·007·008）：
  * 不创建第二套 StudentModel；只写既有 ``model.misconception_memory``（单一记忆层 sink）。
  * **不调用** ``model.update``：掌握度落库由 run_step 既有的 canonical
    ``StudentModel.update`` 负责（M8 只补「跨错题错误模式记忆」，避免双写 BKT）。
  * 只读消费 ``vocabulary_expert`` / ``error_mechanism_library.id_resolver`` /
    ``product_loop.evidence.normalize_evidence``；**不修改** 这三个文件。
  * Fast Pass（study/demo）路径保持 LOCKED：本桥只在 drill（run_drill）内被调用，
    不进入 ask / user_answer / diagnosis / evidence 之外的任何路径。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from vocabulary_expert.expert import (
    diagnose as _vocab_diagnose,
    extract_evidence as _vocab_extract_evidence,
    ERROR_LIBRARY,
    ERR_VOCAB_NONE,
    ERR_VOCAB_UNCLASSIFIED,
)
from error_mechanism_library.id_resolver import instance_to_canonical


def _correct_answer_of(item: Dict[str, Any]) -> str:
    """从题库 item 解析正确作答文本（兼容 correct_answer / answer 字段）。"""
    ca = item.get("correct_answer")
    if ca not in (None, ""):
        return str(ca)
    ans = item.get("answer")
    return str(ans) if ans not in (None, "") else ""


def diagnose_vocab(
    item: Dict[str, Any],
    user_answer: str,
    model: Any,
    today: Optional[str] = None,
) -> Dict[str, Any]:
    """对单题单作答做 Vocab 确定性诊断，并（仅错答）写入单一 MisconceptionMemory。

    参数
    ----
    item        : REAL 题库 item（含 question_type / correct_answer / confusion_pair /
                  tp_id / misconception_target 等标注）。
    user_answer : 学生本次真实作答文本。
    model       : 既有唯一 StudentModel（仅用其 .misconception_memory，不调 .update）。
    today       : ISO 日期（默认今天）；用于 MisconceptionMemory.record 时间戳。

    返回
    ----
    结构化 dict：
      error_id           实例级 ERR_VOCAB_*（diagnose 直接产出）
      canonical_error_id canonical 机制（id_resolver 映射；缺失时回退到实例 id 自身）
      is_correct         是否答对
      domain / question_type / tp_id / confusion_pair
      evidence           canonical Evidence v1 列表（normalize_evidence 富化）
      misconception_recorded  是否写入了 MisconceptionMemory
    """
    today = today or datetime.now().date().isoformat()

    question_type = item.get("question_type") or "vocab_confusion"
    correct = _correct_answer_of(item)
    stem = item.get("stem") or item.get("question") or item.get("text") or ""
    tp_id = item.get("tp_id") or item.get("misconception_target")
    confusion_pair = item.get("confusion_pair")

    # context：优先用题库标注的 misconception_target（若属 ERROR_LIBRARY）做确定性命中，
    # 其次 confusion_pair；diagnose 内部仍按「词对匹配 > 题型主因」兜底，确保确定性。
    context: Dict[str, Any] = {"tp_id": tp_id}
    if confusion_pair:
        context["confusion_pair"] = confusion_pair
    mc = item.get("misconception_target")
    if mc and mc in ERROR_LIBRARY:
        context["error_id"] = mc

    eid = _vocab_diagnose(question_type, user_answer, correct, context)
    canonical = instance_to_canonical(eid) or eid
    is_correct = (eid == ERR_VOCAB_NONE)

    # 富化 canonical Evidence（注入 vocab_expert.extract_evidence；不修改 evidence.py）。
    # 延迟 import：仅本函数触发 product_loop 依赖，避免 vocabulary_mvp 包加载即拖入重依赖。
    from product_loop.evidence import normalize_evidence  # 只读消费，sanctioned 注入点
    error_meta = ERROR_LIBRARY.get(canonical, {})
    evidence = normalize_evidence(
        domain="vocab",
        question_type=question_type,
        error_id=canonical,
        is_correct=is_correct,
        raw_evidence=None,
        error_meta=error_meta,
        student_answer=user_answer,
        correct_answer=correct,
        context={"tp_id": tp_id},
        extract_evidence_fn=_vocab_extract_evidence,
        question_text=stem,
    )

    recorded = False
    if (not is_correct) and canonical not in (ERR_VOCAB_NONE, ERR_VOCAB_UNCLASSIFIED):
        # 单一记忆层 sink：跨错题稳定错误模式。不调 model.update（避免双写 BKT）。
        model.misconception_memory.record(bug_id=canonical, tp_id=tp_id, timestamp=today)
        recorded = True

    return {
        "error_id": eid,
        "canonical_error_id": canonical,
        "is_correct": is_correct,
        "domain": "vocab",
        "question_type": question_type,
        "tp_id": tp_id,
        "confusion_pair": confusion_pair,
        "evidence": evidence,
        "misconception_recorded": recorded,
    }
