"""test_policy_stars.py — W6-POL2 验收：V7.1 §6.2 排序稳定 + 星级（★★★★★）口径对齐。

覆盖：
  * `priority_stars` 单调、有界 [1,5]、确定性（由权威 Priority / WordPriority 映射）。
  * `recommend`（单 sink）输出含 `stars`；`to_dict` 导出 `stars`。
  * `rank` 返回**全候选确定性有序**列表（同输入同序）；`rank()[0]` 即 `recommend` 焦点。
  * 星级仅为紧迫度指示，**绝不输出「预计 +N 分」**（§6.2 红线）。

Run from anywhere: backend/src 与 backend 置于 sys.path（与 W6-POL1 测试一致）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "src"))
sys.path.insert(0, BACKEND)

from learning_policy.learning_policy import recommend, rank, Plan, priority_stars
from knowledge_graph.error_topic_map import ERROR_TOPIC_MAP
from student_model.models import StudentModel


# ---------------------------------------------------------------------------
# 星级映射：单调 / 有界 / 确定性
# ---------------------------------------------------------------------------
def test_stars_monotone_bounded_deterministic():
    assert priority_stars(0.0) == 1
    assert priority_stars(0.1) == 1
    # 单调非减：分值越高星越多
    prev = 0
    for s in [0.0, 0.2, 0.4, 0.8, 1.5, 2.6, 5.0]:
        st = priority_stars(s)
        assert 1 <= st <= 5
        assert st >= prev
        prev = st
    assert priority_stars(5.0) == 5
    # 确定性：同输入同输出
    assert priority_stars(0.6) == priority_stars(0.6)
    # 阈值阶跃（V1 固定 rubric）
    assert priority_stars(0.6) == 2
    assert priority_stars(1.0) == 3
    assert priority_stars(2.0) == 4
    assert priority_stars(3.0) == 5


# ---------------------------------------------------------------------------
# recommend（单 sink）含 stars
# ---------------------------------------------------------------------------
def test_recommend_includes_stars():
    eid = "ERR_TENSE_FORM"
    topic = ERROR_TOPIC_MAP[eid]
    sm = StudentModel(user_id="rs", mastery={topic: 0.4},
                      errors={eid: {"count": 3, "last_seen": "2026-08-14"}})
    plan = recommend(sm)
    assert isinstance(plan, Plan)
    assert 1 <= plan.stars <= 5
    d = plan.to_dict()
    assert "stars" in d and isinstance(d["stars"], int)
    assert d["stars"] == plan.stars
    # 星级与 priority_score 单调同序（高分不致低星）
    assert d["priority_breakdown"]["stars"] == plan.stars


# ---------------------------------------------------------------------------
# rank：全候选确定性有序 + 与 recommend 焦点一致
# ---------------------------------------------------------------------------
def test_rank_ordered_and_top_matches_recommend():
    # 选 3 个不同 topic 的 canonical error
    chosen, seen = [], set()
    for e in ERROR_TOPIC_MAP:
        t = ERROR_TOPIC_MAP[e]
        if t not in seen:
            seen.add(t)
            chosen.append(e)
        if len(chosen) == 3:
            break
    e_a, e_b, e_c = chosen
    sm = StudentModel(
        user_id="rk",
        mastery={ERROR_TOPIC_MAP[e_a]: 0.2, ERROR_TOPIC_MAP[e_b]: 0.5, ERROR_TOPIC_MAP[e_c]: 0.8},
        errors={
            e_a: {"count": 5, "last_seen": "2026-08-14"},
            e_b: {"count": 3, "last_seen": "2026-08-13"},
            e_c: {"count": 1, "last_seen": "2026-08-12"},
        },
    )
    plans = rank(sm)
    assert len(plans) == 3
    # 有序：按 priority_score 降序
    scores = [p.priority_score for p in plans]
    assert scores == sorted(scores, reverse=True)
    # 每个都带合法 stars
    for p in plans:
        assert 1 <= p.stars <= 5
    # rank()[0] 即 recommend 焦点
    assert plans[0].priority == recommend(sm).priority


def test_rank_stable_same_input_same_order():
    chosen, seen = [], set()
    for e in ERROR_TOPIC_MAP:
        t = ERROR_TOPIC_MAP[e]
        if t not in seen:
            seen.add(t)
            chosen.append(e)
        if len(chosen) == 3:
            break
    e_a, e_b, e_c = chosen
    mk = lambda: StudentModel(
        user_id="rk2",
        mastery={ERROR_TOPIC_MAP[e_a]: 0.3, ERROR_TOPIC_MAP[e_b]: 0.6, ERROR_TOPIC_MAP[e_c]: 0.9},
        errors={
            e_a: {"count": 4, "last_seen": "2026-08-14"},
            e_b: {"count": 2, "last_seen": "2026-08-13"},
            e_c: {"count": 1, "last_seen": "2026-08-12"},
        },
    )
    order1 = [p.priority for p in rank(mk())]
    order2 = [p.priority for p in rank(mk())]
    assert order1 == order2  # 同输入同序（确定性）


def test_rank_no_predicted_score_output():
    """§6.2 红线：星级为紧迫度，绝不输出「预计 +N 分」式 Score Benefit。"""
    chosen, seen = [], set()
    for e in ERROR_TOPIC_MAP:
        t = ERROR_TOPIC_MAP[e]
        if t not in seen:
            seen.add(t)
            chosen.append(e)
        if len(chosen) == 2:
            break
    e_a, e_b = chosen
    sm = StudentModel(
        user_id="np",
        mastery={ERROR_TOPIC_MAP[e_a]: 0.3, ERROR_TOPIC_MAP[e_b]: 0.7},
        errors={
            e_a: {"count": 3, "last_seen": "2026-08-14"},
            e_b: {"count": 1, "last_seen": "2026-08-13"},
        },
    )
    for p in rank(sm):
        assert "预计" not in p.reason
        assert "stars" in p.priority_breakdown
        # 不出现虚假分数增益措辞
        assert "+3.2" not in p.reason
