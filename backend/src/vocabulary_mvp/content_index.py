"""content_index.py — M1 词汇内容索引（Wave 1，Vocab MVP）。

职责：从 `data/kg/vocabulary_highvalue.json` 构建 `word_id -> VocabEntry` 稳定索引，
只读消费现有高价值词表，不修改任何核心模块、不新建 Student Model。

设计约束（PO LOCKED）：
  * 只读 `data/kg/vocabulary_highvalue.json`（KG 冻结，ADR-001/008 不碰）。
  * 保留全部 raw entries；`word` 作主键，`confusion_pair` 可聚合易混组。
  * 不引入任何掌握度 / EMA / word_state / priority 字段——本模块只是「内容目录」。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# backend/src/vocabulary_mvp/content_index.py -> 4 层到仓库根 (content_index.py -> vocabulary_mvp -> src -> backend -> bestbay)
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DEFAULT_HIGVALUE_PATH = os.path.join(_REPO_ROOT, "data", "kg", "vocabulary_highvalue.json")


@dataclass
class VocabEntry:
    """单个高价值词的内容记录（来自 vocabulary_highvalue.json 的 words 条目）。"""

    word: str
    pos: str = ""
    sense: str = ""
    collocation: str = ""
    level: str = ""
    exam_frequency: str = ""
    confusion_pair: str = ""
    family: List[str] = field(default_factory=list)
    source: str = ""
    form: List[str] = field(default_factory=list)
    recognition_cues: List[str] = field(default_factory=list)
    # homograph 多义保留（本数据集以 word 为键天然去重，留 senses 槽位供后续精细使用）
    senses: List[dict] = field(default_factory=list)

    @property
    def partner(self) -> Optional[str]:
        """易混词对中的「另一个词」（如 effect 的搭档是 affect）。无则 None。"""
        if not self.confusion_pair:
            return None
        a, _, b = self.confusion_pair.partition("/")
        if a == self.word:
            return b or None
        if b == self.word:
            return a or None
        return None


class VocabIndex:
    """word_id -> VocabEntry 的稳定索引。"""

    def __init__(self, entries: Dict[str, VocabEntry]):
        self.entries: Dict[str, VocabEntry] = entries

    @property
    def words(self) -> List[str]:
        return list(self.entries.keys())

    def get(self, word: str) -> Optional[VocabEntry]:
        return self.entries.get(word)

    def by_confusion_pair(self, pair: str) -> List[str]:
        """返回属于该易混组（如 'affect/effect'）的全部 word_id。"""
        return [w for w, e in self.entries.items() if e.confusion_pair == pair]

    def partner_of(self, word: str) -> Optional[str]:
        """返回 word 的易混搭档（来自其 confusion_pair 字段）。"""
        e = self.entries.get(word)
        return e.partner if e else None

    def exam_frequency_of(self, word: str) -> str:
        e = self.entries.get(word)
        return e.exam_frequency if e else ""

    def level_of(self, word: str) -> str:
        e = self.entries.get(word)
        return e.level if e else ""

    def subset(self, n: Optional[int] = None) -> List[str]:
        """确定性取前 n 个词（首轮产品验证用 curated subset）。"""
        ws = self.words
        return ws[:n] if n is not None else ws

    def to_dict(self) -> Dict:
        return {w: e.__dict__ for w, e in self.entries.items()}


def _entry_from_raw(word: str, raw: dict) -> VocabEntry:
    return VocabEntry(
        word=word,
        pos=raw.get("pos", "") or "",
        sense=raw.get("sense", "") or "",
        collocation=raw.get("collocation", "") or "",
        level=raw.get("level", "") or "",
        exam_frequency=raw.get("exam_frequency", "") or "",
        confusion_pair=raw.get("confusion_pair", "") or "",
        family=list(raw.get("family") or []),
        source=raw.get("source", "") or "",
        form=list(raw.get("form") or []),
        recognition_cues=list(raw.get("recognition_cues") or []),
        senses=[raw] if raw else [],
    )


def load_highvalue(path: str = DEFAULT_HIGVALUE_PATH) -> VocabIndex:
    """从 vocabulary_highvalue.json 构建 VocabIndex。

    顶层结构 `{_meta, words}`；`words` 是以 word 为键的 dict。
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    words = data.get("words", {})
    entries: Dict[str, VocabEntry] = {}
    for word, raw in words.items():
        if not isinstance(raw, dict):
            continue
        entries[word] = _entry_from_raw(word, raw)
    return VocabIndex(entries)
