# -*- coding: utf-8 -*-
"""
Phase 1.3 基础冻结闸门 (Freeze Gate)
====================================

通过即标记 Phase 1.3 底座冻结；任何破坏以下契约的改动都必须先经过评审，
而非直接放宽测试。

本闸门钉死 Cognitive OS 底座 5 个稳定契约（详见用户 Freeze Hardening 验收）：
  1. KG canonical path      —— 唯一权威图谱位于 backend/data/，禁止 src/data/ 副本回潮
  2. Memory namespace       —— 禁止重新出现同名 memory.py（core/ 与 student_model/）
  3. CognitiveProfile 契约  —— Runtime.summarize() 输出含 root_cause_tp / weakness_ranking / misconceptions
  4. Raw Memory 原则        —— LearningMemory 只 append(event)，不固化任何推断事实
  5. B-side 只读边界        —— KnowledgeGraph 对下游只读，无写回方法（防 Goal Engine 反向污染认知层）

PHASE_1_3_FROZEN = True
"""
import os
import sys

# 必须在业务包导入前把 src/ 与后端根加入 sys.path
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from core.memory_projection import LearningMemory
from knowledge_graph.graph import KnowledgeGraph
from core.runtime import Runtime

PHASE_1_3_FROZEN = True

KG_CANONICAL = os.path.join(BACKEND, "data", "knowledge_graph.json")
KG_DUP = os.path.join(BACKEND, "src", "data", "knowledge_graph.json")
CORE_MEMORY = os.path.join(BACKEND, "src", "core", "memory.py")
SM_MEMORY = os.path.join(BACKEND, "src", "student_model", "memory.py")


def test_kg_canonical_path():
    """契约 1：唯一权威图谱在 backend/data/，且 src/data/ 副本不存在。"""
    assert os.path.exists(KG_CANONICAL), f"缺失唯一权威图谱: {KG_CANONICAL}"
    assert not os.path.exists(KG_DUP), f"发现重复 KG 副本（应已删除）: {KG_DUP}"


def test_memory_namespace():
    """契约 2：core/memory.py 与 student_model/memory.py 不得重新出现。"""
    assert not os.path.exists(CORE_MEMORY), f"同名冲突文件应已重命名: {CORE_MEMORY}"
    assert not os.path.exists(SM_MEMORY), f"同名冲突文件应已重命名: {SM_MEMORY}"


def test_cognitive_profile_contract():
    """契约 3：Runtime.summarize() 冻结为 Goal Engine 消费的 CognitiveProfile。"""
    rt = Runtime()
    uid = "freeze_gate_probe_001"
    q = lambda tp: {
        "tp_id": tp, "user_input": "wrong_form",
        "correct_answer": "to do", "response_time_ms": 3000,
        "question_id": f"q_{tp}",
    }
    for _ in range(3):
        rt.process(uid, q("TP005"))
    for _ in range(5):
        rt.process(uid, q("TP002"))
    summ = rt.summarize(uid)
    for key in ("root_cause_tp", "weakness_ranking", "misconceptions"):
        assert key in summ, f"CognitiveProfile 缺少契约键: {key}"
    # 清理 probe 用户文件（沙箱 safe-delete 会拦截 os.remove，忽略即可）
    p = os.path.join(BACKEND, "data", "users", f"{uid}.json")
    if os.path.exists(p):
        try:
            os.remove(p)
        except OSError:
            pass


def test_raw_memory_append_only():
    """契约 4：LearningMemory 只 append(event)，不暴露写事实方法。"""
    assert hasattr(LearningMemory, "append_event")
    forbidden = ("set_root_cause", "set_confidence",
                 "set_weakness_ranking", "set_misconception")
    for m in forbidden:
        assert not hasattr(LearningMemory, m), \
            f"LearningMemory 不应暴露写事实方法 {m}（违反 Raw Memory 原则）"


def test_bside_readonly_boundary():
    """契约 5：KnowledgeGraph 对下游只读，无写回方法（防反向污染认知层）。"""
    read_methods = ("get_domain", "get_prerequisites",
                    "get_transfer_targets", "get_unlocks", "validate")
    for m in read_methods:
        assert hasattr(KnowledgeGraph, m), f"KnowledgeGraph 缺少读方法 {m}"
    write_methods = ("save", "write", "update", "persist", "add_node", "set_node")
    for m in write_methods:
        assert not hasattr(KnowledgeGraph, m), \
            f"KnowledgeGraph 不应暴露写回方法 {m}（B-side 只读边界）"
