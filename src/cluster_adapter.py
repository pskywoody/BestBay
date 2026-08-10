# -*- coding: utf-8 -*-
"""
ClusterAdapter —— 词簇 → 卡片展开适配器
========================================
将 word_clusters（词簇对象数组）展开为「击杀页」可直接消费的卡片列表。
单卡对应一个单词节点（core_word 或 family_node），挂载该词簇的诊断上下文
（例句、hint、搭配、混淆对、回忆线索、TTS 配置）。

前端 Dart 版保持相同展开语义（见 frontend/lib/services/...）。
"""
from typing import Dict, List, Any


class ClusterAdapter:
    @staticmethod
    def _node_to_card(cluster: Dict[str, Any], word: str, pos: str, meaning: str) -> Dict[str, Any]:
        ex = cluster.get("exam_sentences", [{}])[0] if cluster.get("exam_sentences") else {}
        tts_cfg = cluster.get("tts_config", {})
        return {
            "card_id": f"{cluster['cluster_id']}__{word}",
            "cluster_id": cluster["cluster_id"],
            "word": word,
            "pos": pos,
            "meaning": meaning,
            "ph": cluster.get("ph", ""),
            "favorite_meaning": cluster.get("favorite_meaning", ""),
            "level": cluster.get("level", ""),
            "exam_frequency": cluster.get("exam_frequency", ""),
            "difficulty": cluster.get("difficulty", 0),
            "sentence": ex.get("stem", ""),
            "hint": ex.get("hint", ""),
            "collocation": cluster.get("writing_collocation", ""),
            "confusion_pairs": cluster.get("confusion_pairs", []),
            "recall_clue": cluster.get("recall_clue", ""),
            "tts": tts_cfg.get(word) if tts_cfg else None,
        }

    @classmethod
    def expand_cluster(cls, cluster: Dict[str, Any]) -> List[Dict[str, Any]]:
        cards = [cls._node_to_card(cluster, cluster["core_word"], "", cluster.get("favorite_meaning", ""))]
        for node in cluster.get("family_nodes", []):
            cards.append(cls._node_to_card(cluster, node["word"], node.get("pos", ""), node.get("meaning", "")))
        return cards

    @classmethod
    def expand_all(cls, clusters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        cards = []
        for c in clusters:
            cards.extend(cls.expand_cluster(c))
        return cards
