"""memory_event.py —— Raw Memory 的原始事件单元 MemoryEvent。

Learning Memory 层只持久化「原始事件流」。MemoryEvent 是构造一笔事件的便捷
dataclass；LearningMemory.append_event 接受普通 dict（也可由 MemoryEvent.to_dict()
生成），统一规范化为内部存储结构。所有事件均可 JSON 序列化。

设计原则（见 phase1.3_cognitive_os.md §3）：Raw Memory 是唯一事实来源，
绝不把推断结果（misconception / weakness / transfer 等）当事实存储。
"""
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class MemoryEvent:
    """一笔学习事件（原始、不可变事实）。

    Attributes:
        tp_id: 知识点标识（如 "TP005"）。
        correct: 该次作答是否正确。
        response_time_ms: 作答反应时长（毫秒）。
        bug_id: 命中的 Bug 库编号（仅错误时可能有值）。
        timestamp: ISO 格式时间戳。
        root_cause_tp: 认知根因知识点（由诊断引擎在写入时附带，可空）。
    """

    tp_id: str
    correct: bool
    response_time_ms: int
    bug_id: Optional[str] = None
    timestamp: str = ""
    root_cause_tp: Optional[str] = None

    def to_dict(self) -> dict:
        """序列化为普通 dict（供 LearningMemory 存储）。"""
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "MemoryEvent":
        """从普通 dict 反序列化，缺失字段回退默认值。"""
        return MemoryEvent(
            tp_id=d.get("tp_id", ""),
            correct=bool(d.get("correct", False)),
            response_time_ms=int(d.get("response_time_ms", 0)),
            bug_id=d.get("bug_id"),
            timestamp=d.get("timestamp", ""),
            root_cause_tp=d.get("root_cause_tp"),
        )
