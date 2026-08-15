# -*- coding: utf-8 -*-
"""M5-2 验收：三态复测系统（Immediate / Delayed / Transfer）必须跑在真实 runtime 上，
且不得把「transfer 答错」误标为已掌握（§9 禁止假闭环 / 假 mastered）。

Gate：
  * 三态复测都诊断回同一目标机制（error_id）。
  * transfer 失败时机制不被误标 mastered。
  * 三态结果真实落盘，StudentModel.load 后存活。
  * M5-3 的 25 个机制都有可解析的真实 TrainingAction（supply 被 loop 消费）。
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
REPO = os.path.dirname(BACKEND)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)
sys.path.insert(0, REPO)

from baseline.vertical_slice import BaselineVerticalSlice
from training_loop.training_loop import TrainingLoop
from training_loop.micro_training import (
    resolve_training_action,
    is_mechanism_mastered,
    raw_mastery,
)
from error_mechanism_library.mechanisms import MECHANISMS
from student_model.models import StudentModel

TODAY = "2026-08-14"


def _run_loop(persist_path):
    bs = BaselineVerticalSlice(student_id="m5_2_test", today=TODAY)
    base = bs.run_baseline()
    tl = TrainingLoop(today=TODAY)
    report = tl.run_on_baseline(bs.session, base["records"],
                               persist_path=persist_path, n_micro=4)
    return bs, report


def test_three_state_retest_hits_mechanism():
    """三态复测（immediate/delayed/transfer）都诊断回同一目标机制。"""
    with tempfile.TemporaryDirectory() as td:
        _, report = _run_loop(os.path.join(td, "m.json"))
    target = report["target"]["error_id"]
    for state in ("immediate", "delayed", "transfer"):
        st = report[state]
        assert st is not None, f"{state} missing"
        assert st.get("hit") is True, \
            f"{state} did not route to target {target}: got {st.get('error_id')}"


def test_mastery_not_mislabeled_when_transfer_fails():
    """V7.1 §5（Error ≠ Mastery Gap）：transfer 失败时机制不得被「假闭环」标为已掌握。

    真 BKT 下，4 次微训练正确即把 knowledge mastery 推到 ≥0.8——这是 p(已学会) 的正确估计，
    并非误标（旧 EMA±0.05 弱估计才压在 0.8 下）。但 §5 要求区分 knowledge 与 transfer/signal：
    transfer 失败说明「能在新表层调用知识」这一维度未达标。本测试校验：
      (1) transfer 诚实路由回 target（hit=True，未假闭环）；
      (2) transfer 失败时，终态模型诚实记录该次错答（error_history 含 target）；
      (3) transfer 失败 → BKT 诚实压低 knowledge mastery，机制不被标 mastered；
          transfer 成功 → 机制可正当地标 mastered（非假阳性）。
    读取**终态**模型（含 transfer 复测的诚实落库），而非训练中途快照（旧断言读 bs.session.model
    仅见微训练、且按旧 EMA 弱估计校准的 0.8 阈值，与真 BKT 冲突）。
    """
    with tempfile.TemporaryDirectory() as td:
        bs, report = _run_loop(os.path.join(td, "m.json"))
        target = report["target"]["error_id"]
        transfer = report["transfer"]
        # (1) 诚实路由：transfer 诊断回同一目标机制（未假闭环）
        assert transfer.get("hit") is True

        # 终态模型（含 transfer 复测的诚实落库）
        final = StudentModel.load(report["persist_path"])
        eh_ids = {e.error_id for e in final.error_history}

        # (2) 诚实记录：transfer 错答进入 error_history（不假闭环）
        if not transfer.get("is_correct"):
            assert target in eh_ids, "failed transfer must be honestly recorded in error_history"

        # (3) transfer 失败 → 不被标 mastered（BKT 诚实压低）；成功 → 可正当代标（非假阳性）
        if not transfer.get("is_correct"):
            assert not is_mechanism_mastered(final, target), \
                f"{target} wrongly marked mastered after failed transfer"


def test_training_loop_persists():
    """三态结果真实落盘；StudentModel.load 后 delayed/transfer 结果存活。"""
    with tempfile.TemporaryDirectory() as td:
        persist = os.path.join(td, "m5_2_persist.json")
        bs, report = _run_loop(persist)
        target = report["target"]["error_id"]
        assert os.path.exists(persist)
        reloaded = StudentModel.load(persist)
        eh_ids = {e.error_id for e in reloaded.error_history}
        assert report["delayed"]["error_id"] in eh_ids
        assert report["transfer"]["error_id"] in eh_ids
        # 掌握度落盘存活
        assert abs(raw_mastery(reloaded, target) - report["mastery"]["after"]) < 1e-6


def test_training_actions_wired():
    """M5-3 的 25 个机制都有可解析的真实 TrainingAction（supply 被 loop 消费）。"""
    unwired = []
    for m in MECHANISMS:
        eid = m["error_id"]
        dom = m["domain"]
        ta = resolve_training_action(dom, eid)
        if ta is None:
            unwired.append(eid)
    assert not unwired, f"mechanisms without resolvable training action: {unwired}"
