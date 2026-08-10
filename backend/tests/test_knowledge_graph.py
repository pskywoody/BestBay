# test_knowledge_graph.py — Phase 1.3.0-A 验收测试
"""
覆盖：
  - KnowledgeGraph v2 语义 API（get_domain / get_exam_weight /
    get_transfer_targets / get_unlocks / validate）
  - validator 验收红线（40/40 domain 非空、requires 环=0、transfer>=10、unlock>=20）
  - 一级域已从 lexical 重命名为 vocabulary
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from knowledge_graph.graph import KnowledgeGraph
from knowledge_graph.validator import validate_graph
from knowledge_graph.domain_taxonomy import ALLOWED_DOMAINS


def _kg():
    return KnowledgeGraph()


def test_load_and_api():
    kg = _kg()
    # get_domain
    assert kg.get_domain("TP005") == "grammar"
    assert kg.get_domain("TP017") == "vocabulary"
    assert kg.get_domain("NOPE") is None
    # get_exam_weight -> dict
    ew = kg.get_exam_weight("TP005")
    assert isinstance(ew, dict) and "grammar_fill" in ew
    assert ew["grammar_fill"] == 0.95
    # get_transfer_targets -> weighted list
    tt = kg.get_transfer_targets("TP005")
    assert isinstance(tt, list) and len(tt) >= 1
    assert all("tp" in t and "weight" in t for t in tt)
    # get_unlocks -> derived reverse edges
    # TP009 requires TP002 -> TP002 unlocks TP009
    assert "TP009" in kg.get_unlocks("TP002")
    # validate signature
    ok, errors, metrics = kg.validate()
    assert isinstance(ok, bool)
    assert isinstance(metrics, dict)


def test_validate_acceptance():
    kg = _kg()
    ok, errors, metrics = kg.validate()
    assert ok, errors
    assert metrics["domain_non_null"] == 40, metrics
    assert metrics["requires_cycles"] == 0, metrics
    assert metrics["transfer_links"] >= 10, metrics
    assert metrics["unlock_links"] >= 20, metrics


def test_no_lexical_domain():
    kg = _kg()
    domains = {kg.get_domain(t) for t in kg.nodes}
    assert "lexical" not in domains
    assert "vocabulary" in domains
    assert set(ALLOWED_DOMAINS) == {"grammar", "reading", "writing", "vocabulary"}


def test_validator_pure_function_on_dict():
    # 直接对 dict 调用 validator 也应通过
    kg = _kg()
    raw = {
        "version": kg.version,
        "layers": kg.layers,
        "nodes": kg.nodes,
        "dependencies": kg.dependencies,
    }
    result = validate_graph(raw)
    assert result.ok, result.errors
