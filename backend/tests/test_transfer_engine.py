# -*- coding: utf-8 -*-
"""Transfer Engine 单元测试（Workbuddy B — Phase 1.3.2）。

运行：在 backend/ 目录下执行
    python -m pytest tests/test_transfer_engine.py -v

验收目标：3 个用例全部通过（计算器 B2 复现 + 合成用例决策矩阵 + 端到端管道）。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/
sys.path.insert(0, os.path.join(ROOT, "src"))

from transfer_engine.calculator import evaluate_evidence, compute_transfer_score
from transfer_engine.analyzer import analyze, evaluate
from transfer_engine.models import TransferEvidence

DATA_PATH = os.path.join(ROOT, "data", "test_transfer_cases.json")


def test_b2_calculator_reproduces_0_35():
    """B2 示例：source_mastery=0.9, attempts=10, correct=3,
    avg_time=18000, stability=0.4 → {transfer_score:0.35, level:weak_transfer,
    action:switch_training_domain}。"""
    out = evaluate_evidence(
        attempts=10, correct=3,
        avg_response_time_ms=18000, stability=0.4,
        source_tp="TP005", source_domain="grammar", target_domain="reading",
    )
    assert abs(out["transfer_score"] - 0.35) < 1e-9, out
    assert out["level"] == "weak_transfer"
    assert out["action"] == "switch_training_domain"


def test_synthetic_transfer_cases():
    """B3：3 个合成用例 → enter_reading_lab / repair_foundation / advance。"""
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    for case in data["cases"]:
        result = analyze(
            source_mastery=case["source_mastery"],
            transfer_score=case["transfer_score"],
            target_domain=case["target_domain"],
            knowledge_id=case["knowledge_id"],
            source_domain=case["source_domain"],
        )
        assert result.level == case["expected_level"], (case["id"], result.level)
        assert result.recommendation == case["expected_action"], (
            case["id"], result.recommendation)


def test_full_pipeline_with_evidence():
    """端到端：构造证据 → 计算迁移分 → 决策，验证与 B2 数值一致。"""
    ev = TransferEvidence(
        source_tp="TP005", source_domain="grammar", target_domain="reading",
        attempts=10, correct=3, avg_response_time=18000.0, stability=0.4,
    )
    # 计算分应与 B2 一致
    score = compute_transfer_score(ev)
    assert abs(score - 0.35) < 1e-9
    # 端到端决策（source_mastery 高、迁移分弱 → 转目标域训练）
    result = evaluate(ev, source_mastery=0.9)
    assert result.transfer_score == score
    assert result.level == "weak_transfer"
    assert result.recommendation == "enter_reading_lab"
    assert "无法迁移" in result.diagnosis
