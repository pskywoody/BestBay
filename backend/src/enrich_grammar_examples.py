"""
enrich_grammar_examples.py
---------------------------
为 word_clusters_extended.json 标注 G 类语法规则所需字段。

设计原则（非破坏性）：
1. 保留原有 110 个词簇及其 exam_sentences 不变 —— 仅追加新记录，不修改/删除已有内容。
2. 若某触发词本身是词簇 core_word（如 avoid -> c0009），则把该例句直接挂到对应词簇。
3. 其余触发词（多为语法功能词/常见动词，不在 110 个词汇词簇中）统一收进 6 个
   清晰标注的「语法锚点词簇」(g001_anchor ... g006_anchor)，按 G 规则族分组，
   既不污染无关词汇词簇，也便于前端/覆盖率统计检索。
4. 每条新增 exam_sentences 携带 error_type + trigger_word，使前端在 G 规则命中时
   能直接取用对应例句，并能驱动 rule_coverage_report 中 G 类的覆盖率统计。

运行：
  python backend/src/enrich_grammar_examples.py
"""
import json
import os
import copy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "data", "word_clusters_extended.json")

# ---------------------------------------------------------------------------
# 每个 G 规则族的例句（一条 per 触发词）。error_type 对应该规则的 context.error_type。
# ---------------------------------------------------------------------------
FAMILIES = {
    "G001": {
        "error_type": "WRONG_VERB_FORM",
        "schedule_target": "to_do_family",
        "title": "非谓语·to do",
        "examples": [
            ("want",    "I _____ (want) to go to the cinema, but I had no time.", "wanted",  "（G001）want 后面接 to do，不定式作宾语"),
            ("decide",  "He _____ (decide) to study abroad next year.",            "decides", "（G001）decide 后面接 to do，不定式作宾语"),
            ("refuse",  "She _____ (refuse) to accept the gift.",                  "refused", "（G001）refuse 后面接 to do，不定式作宾语"),
            ("hope",    "We _____ (hope) to visit the Great Wall soon.",           "hope",    "（G001）hope 后面接 to do，不定式作宾语"),
            ("plan",    "They _____ (plan) to hold a party this weekend.",         "plan",    "（G001）plan 后面接 to do，不定式作宾语"),
            ("expect",  "I _____ (expect) to hear from you soon.",                 "expect",  "（G001）expect 后面接 to do，不定式作宾语"),
            ("afford",  "He can't _____ (afford) to buy a new car.",               "afford",  "（G001）afford 后面接 to do，不定式作宾语"),
        ],
    },
    "G002": {
        "error_type": "WRONG_VERB_FORM",
        "schedule_target": "doing_family",
        "title": "非谓语·doing",
        "examples": [
            # avoid 是真实词簇 c0009，单独挂到 c0009，不进锚点
            ("enjoy",    "The children _____ (enjoy) reading picture books.",        "enjoy",    "（G002）enjoy 后面接 doing，动名词作宾语"),
            ("mind",     "Do you _____ (mind) opening the window?",                 "mind",     "（G002）mind 后面接 doing，动名词作宾语"),
            ("finish",   "Have you _____ (finish) writing the report?",            "finished", "（G002）finish 后面接 doing，动名词作宾语"),
            ("practice", "We should _____ (practice) speaking English daily.",     "practice", "（G002）practice 后面接 doing，动名词作宾语"),
            ("suggest",  "He _____ (suggest) going for a walk.",                   "suggests", "（G002）suggest 后面接 doing，动名词作宾语"),
            ("consider", "I am _____ (consider) changing my job.",                "considering", "（G002）consider 后面接 doing，动名词作宾语"),
        ],
    },
    "G003": {
        "error_type": "RELATIVE_CLAUSE_ERROR",
        "schedule_target": "relative_clause_family",
        "title": "定语从句·关系代词",
        "examples": [
            ("who",   "The girl _____ is standing there is my sister.",                  "who",       "（G003）先行词是人，从句缺主语用 who"),
            ("whom",  "The man _____ we met yesterday is a doctor.",                    "whom/who",  "（G003）先行词是人，从句缺宾语用 whom（口语可用 who）"),
            ("which", "The book _____ lies on the desk is mine.",                       "which",     "（G003）先行词是物，从句缺主语用 which"),
            ("that",  "The song _____ we sang together is beautiful.",                  "that",      "（G003）先行词是物/人，从句缺宾语用 that"),
        ],
    },
    "G004": {
        "error_type": "RELATIVE_CLAUSE_ERROR",
        "schedule_target": "relative_adv_family",
        "title": "定语从句·关系副词",
        "examples": [
            ("when", "I remember the day _____ we first met.",                  "when", "（G004）主句完整，先行词表时间用 when"),
            ("where", "This is the school _____ I studied three years ago.",   "where", "（G004）主句完整，先行词表地点用 where"),
            ("why",  "Do you know the reason _____ he was late?",              "why",  "（G004）主句完整，先行词表原因用 why"),
        ],
    },
    "G005": {
        "error_type": "TENSE_ERROR",
        "schedule_target": "tense_family",
        "title": "时态·主将从现",
        "examples": [
            ("if",          "If it _____ (rain) tomorrow, we will stay at home.",        "rains",  "（G005）主将从现：主句将来时，if 时间状语从句用一般现在"),
            ("when",        "I will call you when he _____ (come) back.",                 "comes",  "（G005）主将从现：when 引导的时间状语从句用一般现在"),
            ("as soon as",  "We will start as soon as the teacher _____ (arrive).",      "arrives", "（G005）主将从现：as soon as 引导的时间状语从句用一般现在"),
        ],
    },
    "G006": {
        "error_type": "SUBJUNCTIVE_ERROR",
        "schedule_target": "subjunctive_family",
        "title": "虚拟语气·wish",
        "examples": [
            ("wish", "I wish I _____ (be) a bird flying in the sky.", "were", "（G006）wish 后接过去式，表与现在事实相反的虚拟语气"),
        ],
    },
}


def make_exam_sentence(rule_id, error_type, trigger_word, stem, answer, hint):
    """新增 G 类例句：保留 stem/hint/answer 原结构，附加 error_type + trigger_word。"""
    return {
        "stem": stem,
        "hint": hint,
        "answer": answer,
        "error_type": error_type,
        "trigger_word": trigger_word,
        "rule_ref": rule_id,
    }


def main():
    with open(SRC, encoding="utf-8") as f:
        data = json.load(f)

    clusters = data["clusters"] if isinstance(data, dict) and "clusters" in data else data
    n_before = len(clusters)

    # 建立 core_word -> cluster 索引，用于「命中词簇」直接挂接
    by_core = {}
    for c in clusters:
        by_core.setdefault(str(c.get("core_word", "")).lower(), []).append(c)

    added_total = 0
    hit_clusters = []  # 真实命中的词汇词簇

    # (1) avoid 命中 c0009（core_word == 'avoid'）
    avoid_hosts = by_core.get("avoid", [])
    for c in avoid_hosts:
        stem = "You should _____ (avoid) making the same mistake."
        ex = make_exam_sentence("G002", "WRONG_VERB_FORM", "avoid", stem, "avoid",
                                "（G002）avoid 后面接 doing，动名词作宾语")
        c.setdefault("exam_sentences", []).append(ex)
        added_total += 1
        hit_clusters.append(c.get("cluster_id"))

    # (2) 其余触发词 -> 各自 G 族的语法锚点词簇
    anchor_ids = []
    for fam, spec in FAMILIES.items():
        if fam == "G002":
            # avoid 已挂到 c0009，锚点只收其余 6 个触发词
            examples = spec["examples"]
        else:
            examples = spec["examples"]

        exam_sentences = [make_exam_sentence(fam, spec["error_type"], tw, st, an, hi)
                          for (tw, st, an, hi) in examples]
        anchor_id = f"{fam.lower()}_anchor"
        anchor = {
            "cluster_id": anchor_id,
            "core_word": spec["title"],
            "ph": "—",
            "level": "G",
            "exam_frequency": 0,
            "difficulty": "—",
            "favorite_meaning": f"【G 类语法锚点】{spec['title']}：例句覆盖 {spec['error_type']} 触发场景。",
            "family_nodes": [],
            "exam_sentences": exam_sentences,
            "writing_collocation": "",
            "confusion_pairs": [],
            "recall_clue": f"语法点 {fam}：{spec['title']}。",
            "category": "G",
            "grammar_anchor": True,
            "schedule_target": spec["schedule_target"],
        }
        clusters.append(anchor)
        anchor_ids.append(anchor_id)
        added_total += len(exam_sentences)

    # 写回（保持可读缩进）
    with open(SRC, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # 报告
    print(f"词簇总数: {n_before} -> {len(clusters)} (新增 {len(clusters)-n_before} 个语法锚点)")
    print(f"新增 G 类例句总数: {added_total}")
    print(f"真实命中词簇(挂接 avoid): {hit_clusters or '无'}")
    print(f"语法锚点词簇: {anchor_ids}")
    for fam, spec in FAMILIES.items():
        print(f"  {fam} {spec['title']}: {len(spec['examples'])} 条例句")


if __name__ == "__main__":
    main()
