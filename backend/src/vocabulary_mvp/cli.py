"""cli.py — M4 集成入口（Wave 1，Vocab MVP）。

最小 CLI，串起：索引 -> 会话 -> Fast Pass -> 落盘 -> 候选选择。
Fast Pass 流**不调用 ask()**（自评由 --assessments-file 或内置 demo 序列提供，模拟 UI 点击）。

子命令：
  study --user ID --n K [--assessments-file PATH]
  demo  --user ID --n 20 --out DIR     # 跑 20 词 Fast Pass Product Test 并产出数据链证据
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

# 允许直接 `python cli.py` 运行（src 世界绝对导入）
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))   # backend/src （src 世界）
sys.path.insert(0, os.path.dirname(os.path.dirname(_HERE)))  # backend （backend 世界：product_loop 经 backend.src.* 导入）
sys.path.insert(0, _HERE)

from student_model.repository import StudentRepository  # noqa: E402
from core.session import Session  # noqa: E402
from product_loop.product_loop import ProductLoop  # noqa: E402
from .content_index import load_highvalue  # noqa: E402
from .fast_pass import FastPass  # noqa: E402
from .learning_event_emitter import LearningEventEmitter  # noqa: E402
from .persistence import load_or_init, save_session  # noqa: E402
from .candidate_selection_adapter import select_today_set, status_snapshot  # noqa: E402
from .weak_signal import weak_signal_trigger  # noqa: E402
from .session_io import ask, present_feedback  # noqa: E402
from .targeted_drill import load_drill_questions, questions_for_words, run_drill  # noqa: E402


def _demo_assessments(words, pattern=("known", "fuzzy", "unknown")):
    return [pattern[i % len(pattern)] for i in range(len(words))]


def cmd_study(args):
    index = load_highvalue()
    words = index.subset(args.n)
    if args.assessments_file:
        with open(args.assessments_file, encoding="utf-8") as f:
            assessments = json.load(f)
    else:
        assessments = _demo_assessments(words)
    assessments = (assessments + ["unknown"] * len(words))[: len(words)]

    repo = StudentRepository()
    model = load_or_init(repo, args.user)
    fp = FastPass()
    out = fp.run(
        model, words, assessments,
        user_id=args.user,
        session_id=f"fp_{datetime.now().strftime('%Y%m%d%H%M%S')}",
    )
    save_session(repo, model)
    after = select_today_set(model, index, args.n)
    print(f"[study] 完成 {len(words)} 词；事件 {len(out['events'])} 条；候选(下次) = {after}")
    return 0


def cmd_demo(args):
    """运行 20 词 Fast Pass Product Test 并落盘数据链证据（隔离目录，不污染 data/users）。"""
    out = args.out
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(out, "users"), exist_ok=True)
    os.makedirs(os.path.join(out, "events"), exist_ok=True)

    index = load_highvalue()
    words = index.subset(args.n)
    assessments = _demo_assessments(words)

    repo = StudentRepository(users_dir=os.path.join(out, "users"))
    emitter = LearningEventEmitter(events_dir=os.path.join(out, "events"))

    # ---- persistence BEFORE（空白模型） ----
    model = load_or_init(repo, args.user)
    before_model = model.to_dict()
    before_candidate = status_snapshot(model, index)

    # ---- 跑 Fast Pass（写既有 StudentModel 唯一 sink + 发射 LE） ----
    fp = FastPass(emitter=emitter)
    run_out = fp.run(
        model, words, assessments,
        user_id=args.user,
        session_id=f"fp_demo_{args.user}",
    )

    # ---- persistence AFTER ----
    save_session(repo, model)
    after_model = model.to_dict()
    after_candidate = status_snapshot(model, index)

    # ---- 落证据 ----
    def _strip_model(d):
        # 仅保留 vocab:: 相关掌握度，便于审阅（不丢全量）
        return d

    with open(os.path.join(out, "persistence_before.json"), "w", encoding="utf-8") as f:
        json.dump(before_model, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "persistence_after.json"), "w", encoding="utf-8") as f:
        json.dump(after_model, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "candidate_before.json"), "w", encoding="utf-8") as f:
        json.dump(before_candidate, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "candidate_after.json"), "w", encoding="utf-8") as f:
        json.dump(after_candidate, f, ensure_ascii=False, indent=2)

    # 事件已 append-only 落 out/events/vocab_fastpass_<user>.jsonl
    print(f"[demo] 用户={args.user} 词数={len(words)} 自评={assessments}")
    print(f"[demo] 事件数={len(run_out['events'])}（domain 应全为 vocab）")
    print(f"[demo] 候选 BEFORE(new 数)={sum(1 for v in before_candidate.values() if v=='new')}")
    print(f"[demo] 候选 AFTER(weak/due 数)={sum(1 for v in after_candidate.values() if v in ('weak','due'))}")
    print(f"[demo] 证据已落 {out}")
    return 0


def cmd_weak(args):
    """M6 weak_signal_trigger 证据产出：读既有模型，落弱信号词集（weak/due）。"""
    index = load_highvalue()
    repo = StudentRepository(users_dir=args.users_dir) if args.users_dir else StudentRepository()
    model = load_or_init(repo, args.user)
    today = args.today or datetime.now().date().isoformat()
    weak = weak_signal_trigger(model, index, today)

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "weak_signal.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"user": args.user, "today": today, "weak_signal": weak, "count": len(weak)},
            f, ensure_ascii=False, indent=2,
        )
    print(f"[weak] 用户={args.user} today={today} 弱信号词数={len(weak)}")
    return 0


def cmd_drill(args):
    """M7 Targeted Drill：复用既有 ProductLoop.run_step，接真实 user_answer。

    题目来源为 REAL 题库（默认 vocab_bank.json），经 question_validator 校验 +
    classify_bank 排除破损 FIXTURE。靶词来自 --words；缺省时用 M6 弱信号（weak/due）。
    Fast Pass（study/demo）路径保持 LOCKED：本命令不调用 ask 之外的 Fast Pass 逻辑。
    """
    today = args.today or datetime.now().date().isoformat()
    index = load_highvalue()
    repo = StudentRepository(users_dir=args.users_dir) if args.users_dir else StudentRepository()
    sess = Session(args.user, repo)
    loop = ProductLoop(today=today)

    # 靶词：--words 优先；否则用 M6 弱信号（weak/due）
    if args.words:
        words = [w.strip() for w in args.words.split(",") if w.strip()]
    else:
        words = weak_signal_trigger(sess.model, index, today)
        print(f"[drill] 未指定 --words，使用弱信号词 {len(words)} 个: {words[:10]}")

    # 加载 REAL 题库 + 校验（FIXTURE 自动排除）
    items, skipped = load_drill_questions(args.bank)
    if skipped:
        print(f"[drill] 跳过 {len(skipped)} 条: {skipped[:3]}")

    drill_items = questions_for_words(words, items)[: args.n]
    if not drill_items:
        print("[drill] 无可用 drill 题目（靶词在 REAL 题库中无匹配，或题库为空）；退出。")
        return 0

    print(f"[drill] 开始 {len(drill_items)} 题 targeted drill（真实作答）")
    recs = run_drill(sess, loop, drill_items, ask_fn=ask)
    for rec in recs:
        present_feedback(rec)
        # M8：展示 canonical 诊断 + 是否写入跨错题错误模式记忆（LOCKED：仅 drill 路径）
        if rec.get("m8_diagnosis"):
            m8 = rec["m8_diagnosis"]
            tag = "正确" if m8["is_correct"] else f"错因={m8['canonical_error_id']}"
            mark = "（已记入 MisconceptionMemory）" if m8["misconception_recorded"] else ""
            print(f"    [M8] {tag}{mark}")

    sess.save()  # run_step 已通过 canonical StudentModel.update 唯一 sink 落库，此处持久化
    correct = sum(1 for r in recs if r.get("is_correct"))
    print(f"[drill] 完成 {len(recs)} 题；正确 {correct} / {len(recs)}；已落盘用户={args.user}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="vocab_mvp", description="BestBay Vocab MVP (Wave 1+2)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("study", help="跑 Fast Pass 并落盘")
    sp.add_argument("--user", required=True)
    sp.add_argument("--n", type=int, default=20)
    sp.add_argument("--assessments-file", default=None)
    sp.set_defaults(func=cmd_study)

    dp = sub.add_parser("demo", help="跑 20 词 Fast Pass Product Test 并产出证据")
    dp.add_argument("--user", default="vocab_wave1_demo")
    dp.add_argument("--n", type=int, default=20)
    dp.add_argument("--out", default="data/vocab_mvp_wave1")
    dp.set_defaults(func=cmd_demo)

    wp = sub.add_parser("weak", help="M6 产出弱信号词集（weak/due）证据")
    wp.add_argument("--user", required=True)
    wp.add_argument("--users-dir", default=None)
    wp.add_argument("--today", default=None)
    wp.add_argument("--out", default="data/vocab_mvp_wave2")
    wp.set_defaults(func=cmd_weak)

    dr = sub.add_parser("drill", help="M7 Targeted Drill（真实作答，复用 run_step）")
    dr.add_argument("--user", required=True)
    dr.add_argument("--words", default=None, help="靶词逗号分隔；缺省用 M6 弱信号")
    dr.add_argument("--bank", default=None, help="REAL 题库路径（默认 vocab_bank.json）")
    dr.add_argument("--n", type=int, default=10)
    dr.add_argument("--users-dir", default=None)
    dr.add_argument("--today", default=None)
    dr.set_defaults(func=cmd_drill)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
