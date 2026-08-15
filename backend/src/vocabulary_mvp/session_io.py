"""session_io.py — Wave 2 M7 Targeted Drill 的真实用户面 I/O（Stream B，Vocab MVP 薄层）。

🔴 硬约束（PO LOCKED，来自 plan §2.4 / §4）：
  * 本文件只承载 Targeted Drill 的真实用户面 I/O（Stream B）。
    Fast Pass（Stream A：present_word→reveal→self_assess）在 fast_pass.py，
    **保持无 ask / 无 user_answer / 无诊断 / 无 evidence**，本文件不改动它。
  * 不创建第二套 StudentModel；不新增 mastery / EMA / priority / word_state。
  * 不调用 vocabulary_expert.diagnose / extract_evidence（那属 M8 接线）；
    本流只负责「收集真实作答」并「展示 run_step 返回的既有结果」，不写入任何状态。
  * ask() 仅在 M7 Targeted Drill 出现；Fast Pass study 路径永不调用本模块。

Stream B：
  present_question(item)                       # 打印题干与选项
  ask(item, input_fn=input) -> user_answer      # 从 stdin 读真实作答文本
  present_feedback(rec)                         # 打印 run_step 返回的 diagnosis / 定向训练
"""
from __future__ import annotations

from typing import Any, Callable, Dict


def present_question(item: Dict[str, Any]) -> None:
    """打印题干与选项（供 CLI 展示用）。"""
    stem = item.get("stem") or item.get("question") or item.get("text") or ""
    options = item.get("options") or []
    print(stem)
    for i, opt in enumerate(options):
        print(f"  {i + 1}. {opt}")


def ask(item: Dict[str, Any], input_fn: Callable[[str], str] = input) -> str:
    """Stream B：呈现题目并从 stdin 读取真实作答文本。

    input_fn 可注入（测试用），默认 input()。返回去除首尾空白的学生作答。
    这是 M7 Targeted Drill 首次出现 ask(user_answer) 之处；Fast Pass 不调用。
    """
    present_question(item)
    ans = input_fn("你的答案> ")
    return (ans or "").strip()


def present_feedback(rec: Dict[str, Any]) -> None:
    """打印 run_step 返回的诊断 / 定向训练结果（只读展示，不写入任何状态）。

    rec 为 ProductLoop.run_step 的返回字典（domain / is_correct / error_id /
    diagnosis / training 等），本函数仅格式化输出，不触达 StudentModel。
    """
    is_correct = rec.get("is_correct")
    mark = "OK" if is_correct else "X"
    diag = rec.get("diagnosis") or {}
    title = diag.get("title") or rec.get("error_id") or ""
    desc = diag.get("description") or ""
    remediation = diag.get("remediation") or ""
    print(f"[{mark}] {title}")
    if desc:
        print(f"    说明: {desc}")
    if remediation:
        print(f"    定向训练: {remediation}")
