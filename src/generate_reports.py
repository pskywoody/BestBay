# -*- coding: utf-8 -*-
"""生成 rule_coverage_report.md 与 data/README.md（Phase 1.2 / 交付物）。"""
import json
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

REQUIRED_RULES = ["D001","D002","D003","D004","D005","D006",
                  "S001","S002","S003","S004",
                  "C001","C002","C003","C004",
                  "P001","P002","P003"]

RULE_FAMILY = {
    "D": "Diagnostic 考点诊断（P1 强弹窗主诊断）",
    "S": "SRS 调度指令（P2 触发复习调度）",
    "C": "Confusion 混淆对（P1/P2 诊断+调度）",
    "P": "Psych/Behavior 行为心理（P3 状态栏次诊断）",
}

RULE_NAME = {
    "D001":"形副混淆·修饰对象","D002":"冠词缺失/错用","D003":"时态误用","D004":"主谓一致错误",
    "D005":"非谓语误用","D006":"介词搭配错误",
    "S001":"多音词 address 强制高频","S002":"多音词 record 强制高频","S003":"多音词 conduct 强制高频","S004":"多音词 present 强制高频",
    "C001":"affect/effect 混淆","C002":"adapt/adopt 混淆","C003":"quite/quiet 混淆","C004":"lie/lay 混淆",
    "P001":"答题犹豫(>4s)","P002":"重复错误(>=2)","P003":"低频复习(total_correct<=1)",
}


def main():
    with open(os.path.join(DATA, "word_clusters_extended.json"), encoding="utf-8") as f:
        clusters = json.load(f)
    with open(os.path.join(DATA, "rules_v1.json"), encoding="utf-8") as f:
        rules = json.load(f)["rules"]
    rule_ids = {r["rule_id"] for r in rules}

    pat = re.compile(r"（([A-Z]\d{3})）")
    coverage = defaultdict(list)
    for c in clusters:
        for ex in c.get("exam_sentences", []):
            for rid in pat.findall(ex.get("hint", "")):
                if rid in rule_ids:
                    coverage[rid].append(c["cluster_id"])

    # ---- rule_coverage_report.md ----
    lines = []
    lines.append("# 规则覆盖报告（rule_coverage_report）\n")
    lines.append("> 生成依据：`data/word_clusters_extended.json` 的 `exam_sentences[].hint` 字段。\n")
    lines.append("## 规则家族说明\n")
    for k, v in RULE_FAMILY.items():
        lines.append(f"- **{k} 类**：{v}")
    lines.append("")
    lines.append("## 覆盖总览\n")
    lines.append("| 规则 | 名称 | 被引用词簇数 | 是否达标(>=2) | 词簇列表 |")
    lines.append("| :--- | :--- | :---: | :---: | :--- |")
    ok = True
    for rid in REQUIRED_RULES:
        ids = sorted(set(coverage.get(rid, [])))
        passed = len(ids) >= 2
        ok = ok and passed
        lines.append(f"| {rid} | {RULE_NAME[rid]} | {len(ids)} | {'✅' if passed else '❌'} | {', '.join(ids) or '—'} |")
    lines.append("")
    lines.append(f"## 结论\n{'全部 ' + str(len(REQUIRED_RULES)) + ' 条规则均满足「≥2 个不同词簇引用」✅' if ok else '⚠️ 存在未达标规则，见上表 ❌'}")
    lines.append("")
    lines.append("> 注：说明书 Phase 1.2 引用编号（D001-D006/S001-S004/C001-C004/P001-P003=17 条）"
                 "与总览表「20 条」、Phase 0「19 条」口径不一致，本库以 17 条为权威集合（见 blockers.md B-002）。")
    with open(os.path.join(DOCS, "rule_coverage_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # ---- data/README.md ----
    readme = []
    readme.append("# 词汇数据说明（data/README）\n")
    readme.append("## 词表覆盖范围\n")
    levels = defaultdict(int)
    for c in clusters:
        levels[c.get("level", "未知")] += 1
    for lv in sorted(levels):
        readme.append(f"- **{lv}**：{levels[lv]} 个词簇")
    readme.append(f"\n**合计 {len(clusters)} 个核心词簇**（覆盖人教版必修一 / 必修二 / 必修三 高频核心词）。\n")
    readme.append("## 文件清单\n")
    readme.append("| 文件 | 说明 |")
    readme.append("| :--- | :--- |")
    readme.append("| `word_clusters_extended.json` | 100+ 词簇主数据（前后端共用） |")
    readme.append("| `word_clusters.json` | 前 19 个种子词簇（兼容旧适配器） |")
    readme.append("| `words_sample.js` | 同上，JS 模块导出（Node 可 `import`） |")
    readme.append("| `cards_demo.json` | 种子词簇展开后的卡片（cluster_adapter_demo.py 产出） |")
    readme.append("| `rules_v1.json` | 决策层 17 条专家规则 |")
    readme.append("")
    readme.append("## 词簇字段\n")
    readme.append("`cluster_id, core_word, ph, level, exam_frequency, difficulty, favorite_meaning, "
                  "family_nodes(>=2), exam_sentences(>=1: stem/hint/answer), writing_collocation, "
                  "confusion_pairs, recall_clue, [tts_config]`\n")
    readme.append("## 多音词 SSML 防御\n")
    readme.append("`tts_config` 字段为 address/record/conduct/present/object/produce/content/contrast/desert/export "
                  "提供 IPA 音素标注，供前端 TTS 防御使用（见说明书 Phase 3.4）。")
    with open(os.path.join(DATA, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(readme))

    print(f"[OK] rule_coverage_report.md 生成，全部达标: {ok}")
    print(f"[OK] data/README.md 生成，词簇总数: {len(clusters)}")


if __name__ == "__main__":
    main()
