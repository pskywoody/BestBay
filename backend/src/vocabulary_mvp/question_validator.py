"""question_validator.py — Wave 2 M7 按需 vocab 题目校验（薄层，非基础设施）。

🔴 硬约束（plan §2.7）：
  * 仅当 M7 Targeted Drill 需要题目时校验对应题目；不前置成基础设施。
  * classify_bank(path) 将非 vocab 的 exam_like/*.json（16 个破损夹具）标 FIXTURE 并排除出 MVP 题库。
  * 不修改 product_loop.py / product_loop/evidence.py；不接 ERR_VOCAB_* diagnosis。

validate_vocab_question(item) -> (ok, errors)：
  校验 question_id / question_type / stem / options / correct_answer 自洽：
    - options 为非空 list；
    - correct_answer（或 answer）在 options 内；
    - stem 非空；
    - 若含 mechanism / m5_mechanism，需与 domain=vocab 自洽。

classify_bank(path) -> "REAL" | "FIXTURE"：
  REAL    = 扁平题库（顶层为 question_id -> 题目 item，含 question_id / stem / options / correct_answer）
  FIXTURE = 破损夹具（顶层含 mechanism / m5_mechanism / training / transfer / exam_like 等非题库结构）
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

# 破损夹具（exam_like/*.json）的顶层标记键：非扁平题库结构
_FIXTURE_MARKERS = ("mechanism", "m5_mechanism", "training", "transfer", "exam_like")


def validate_vocab_question(item: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """校验单个 vocab 题目自洽性。返回 (ok, errors)。"""
    errors: List[str] = []
    if not isinstance(item, dict):
        return False, ["item 不是 dict"]

    if not item.get("question_id"):
        errors.append("缺少 question_id")

    qtype = item.get("question_type") or item.get("domain")
    if not qtype:
        errors.append("缺少 question_type/domain")

    stem = item.get("stem") or item.get("question") or item.get("text")
    if not stem or not str(stem).strip():
        errors.append("缺少 stem/题干")

    options = item.get("options")
    if not isinstance(options, list) or len(options) == 0:
        errors.append("options 必须为非空 list")
    else:
        ca = item.get("correct_answer")
        ans = item.get("answer")
        correct = ca if ca not in (None, "") else ans
        if correct is None or correct == "":
            errors.append("缺少 correct_answer/answer")
        elif correct not in options:
            errors.append(f"correct_answer({correct!r}) 不在 options 内")

    # mechanism / m5_mechanism 若存在，需与 domain=vocab 自洽（vocab 域允许）
    mech = item.get("mechanism")
    m5 = item.get("m5_mechanism")
    domain = item.get("domain")
    if (mech or m5) and domain and domain != "vocab":
        errors.append(f"mechanism 标注({mech or m5}) 与 domain({domain}) 不一致")

    return (len(errors) == 0, errors)


def classify_bank(path: str) -> str:
    """将题库文件分类为 REAL（可用扁平题库）或 FIXTURE（破损夹具，排除）。

    判定：
      - 文件不存在 / 非 dict / 解析失败             -> FIXTURE
      - 顶层含 mechanism/m5_mechanism/training/...  -> FIXTURE（破损夹具结构）
      - 含至少一个 question_id + options 的题目 item -> REAL
      - 否则                                      -> FIXTURE
    """
    if not os.path.exists(path):
        return "FIXTURE"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return "FIXTURE"

    if not isinstance(data, dict):
        return "FIXTURE"

    # 破损夹具：顶层含机制/训练/迁移等非题库标记
    if any(k in data for k in _FIXTURE_MARKERS):
        return "FIXTURE"

    # REAL：至少含一个具 question_id + options 的题目 item
    for val in data.values():
        if isinstance(val, dict) and val.get("question_id") and isinstance(val.get("options"), list):
            return "REAL"
    return "FIXTURE"
