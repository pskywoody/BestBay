# -*- coding: utf-8 -*-
"""
cluster_adapter_demo.py —— Phase 0 校验项 4
===========================================
用 ClusterAdapter 将「种子词簇」（前 19 个）展开为卡片，输出 cards_demo.json。
（原说明书称产出 64 张；本实现按「core + 每个 family_node 一张」语义展开，
实际张数取决于种子词簇的 family_nodes 数量，详见 blockers.md B-001。）
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
from cluster_adapter import ClusterAdapter


def main():
    with open(os.path.join(DATA, "word_clusters.json"), "r", encoding="utf-8") as f:
        seeds = json.load(f)
    cards = ClusterAdapter.expand_all(seeds)
    out = os.path.join(DATA, "cards_demo.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, indent=2)
    print(f"[OK] 展开 {len(seeds)} 个种子词簇 -> {len(cards)} 张卡片")
    print(f"[OK] 输出: {out}")


if __name__ == "__main__":
    main()
