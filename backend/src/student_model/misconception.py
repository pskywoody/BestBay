"""misconception.py —— 错误模式记忆（Misconception Memory）。

跨 TP 聚合「反复出现的 bug 类错误」，形成对学生稳定错误模式的记忆。
这是 A2 验收「连续 10 题后系统能回答：这个学生最主要的问题是什么？」的核心。

设计要点：
- 以 primary_bug 为聚合键（一个 bug 可跨多个 TP 触发）。
- frequency 累计触发次数；confidence 采用 1 - 0.5**frequency 的置信增长，
  即第 1 次 0.50、第 2 次 0.75、第 3 次 0.875、第 4 次 0.9375……与验收示例中
  "frequency:8 → confidence:0.91" 的数量级一致，且天然要求多次复现才高置信，
  避免单次错题就误判为「固有错误模式」。
- 为避免 student_model 与 diagnosis_engine 形成导入环，bug 名称/描述在
  record() 运行时惰性读取 bug_library（仅只读消费，符合双轨契约）。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass
class Misconception:
    bug_id: str
    name: str = ""
    description: str = ""
    frequency: int = 0
    confidence: float = 0.0
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    tp_ids: List[str] = field(default_factory=list)

    @property
    def weight(self) -> float:
        """排序权重：普遍度 × 置信度。"""
        return self.frequency * self.confidence


@dataclass
class MisconceptionMemory:
    by_bug: Dict[str, Misconception] = field(default_factory=dict)

    def record(self, bug_id: str, tp_id: Optional[str], timestamp: str) -> None:
        if not bug_id:
            return
        m = self.by_bug.get(bug_id)
        if m is None:
            m = Misconception(bug_id=bug_id)
            self.by_bug[bug_id] = m
        m.frequency += 1
        m.confidence = 1.0 - 0.5 ** m.frequency
        m.last_seen = timestamp
        if m.first_seen is None:
            m.first_seen = timestamp
        if tp_id and tp_id not in m.tp_ids:
            m.tp_ids.append(tp_id)
        # 惰性读取 bug 名称与描述（仅只读消费 bug_library）
        if not m.name:
            m.name, m.description = self._resolve_bug(bug_id)

    def top_issue(self) -> Optional[Misconception]:
        """返回权重最高的错误模式（即『最主要的问题』）。"""
        if not self.by_bug:
            return None
        return max(self.by_bug.values(), key=lambda m: m.weight)

    def describe_top_issue(self) -> Optional[str]:
        """自然语言回答：这个学生最主要的问题是什么？"""
        top = self.top_issue()
        if top is None:
            return None
        desc = f"「{top.name}」"
        if top.description:
            desc += f"（{top.description}）"
        tp_txt = "、".join(top.tp_ids) if top.tp_ids else "多知识点"
        return (f"最主要的问题是{desc}：已出现 {top.frequency} 次，"
                f"置信度 {top.confidence:.0%}，涉及 {tp_txt}。")

    @staticmethod
    def _resolve_bug(bug_id: str):
        """只读消费 bug_library，返回 (name, description) 元组。"""
        try:
            import os
            import json
            _here = os.path.dirname(os.path.abspath(__file__))
            _backend = os.path.dirname(os.path.dirname(_here))
            _path = os.path.join(_backend, "data", "bug_library.json")
            with open(_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for b in data.get("bugs", []):
                if b.get("bug_id") == bug_id:
                    name = b.get("name", bug_id)
                    symptoms = b.get("symptoms") or []
                    desc = symptoms[0] if symptoms else b.get("teaching_hint", "")
                    return name, desc
        except Exception:
            pass
        return bug_id, ""
