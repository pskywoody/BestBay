"""memory_projection.py —— LearningMemory（Raw Memory 是唯一事实来源）。

设计原则（见 phase1.3_cognitive_os.md §3）：
- Memory 层只持久化「原始事件流」（self.events），绝不把推断结果
  （misconception / weakness_ranking / transfer_score 等）当事实存储。
- misconception / weakness_ranking 全部由 analyze() 即时从 events 派生，
  因此时间衰减、根因权重永远反映最新状态，且不污染事实层。

与 student_model 的关系：
- LearningMemory 作为 StudentModel 的一个字段被持有（绝对导入，避免循环）。
- LearningMemory 不反向依赖 student_model；只消费 knowledge_graph（懒加载）
  与 diagnosis_engine（经 MisconceptionDetector）的只读能力。
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from core.memory_event import MemoryEvent
from core.misconception import DetectedMisconception, MisconceptionDetector, event_weight


# weakness_ranking 中：直接失败节点的责备权重
SELF_BLAME_FACTOR = 1.0
# weakness_ranking 中：每个直接前置节点的责备权重（衰减系数）
PREREQ_BLAME_FACTOR = 0.5


@dataclass
class LearningMemory:
    """学习记忆层：只持有原始事件流，派生数据即时计算。

    作为 dataclass，可被 dataclasses.asdict 递归序列化为 {"events": [...]}，
    从而随 StudentModel 一起 JSON 持久化；加载时由 repository 重建为
    LearningMemory(events=...)。
    """

    events: List[dict] = field(default_factory=list)

    # ---------------------------------------------------------------- 写入
    def append_event(self, event: dict) -> None:
        """存入一笔原始事件（做规范化）。只追加，不修改历史。

        规范化：缺失 timestamp 补 datetime.now().isoformat()；
        统一字段名为 tp_id / correct / response_time_ms / bug_id /
        timestamp / root_cause_tp。
        """
        self.events.append(self._normalize(event))

    @staticmethod
    def _normalize(event: dict) -> dict:
        ts = event.get("timestamp")
        if not ts:
            ts = datetime.now().isoformat()
        return {
            "tp_id": event.get("tp_id", ""),
            "correct": bool(event.get("correct", False)),
            "response_time_ms": int(event.get("response_time_ms", 0)),
            "bug_id": event.get("bug_id"),
            "timestamp": ts,
            "root_cause_tp": event.get("root_cause_tp"),
        }

    # ---------------------------------------------------------------- 读取
    def get_history(self, tp_id: str) -> List[dict]:
        """返回该 tp 的全部事件（按追加顺序）。"""
        return [e for e in self.events if e.get("tp_id") == tp_id]

    def get_recent_errors(self, days: int = 30) -> List[dict]:
        """返回最近 N 天内的错误事件（按自然日窗口）。"""
        now = datetime.now()
        cutoff = now - timedelta(days=days)
        result: List[dict] = []
        for e in self.events:
            if e.get("correct"):
                continue
            ts = e.get("timestamp")
            if not ts:
                continue
            try:
                et = datetime.fromisoformat(ts)
            except (ValueError, TypeError):
                continue
            if et >= cutoff:
                result.append(e)
        return result

    # ---------------------------------------------------------------- 派生
    def is_cold_start(self) -> bool:
        """True 表示尚未积累任何事件，应避免任何误诊。"""
        return len(self.events) == 0

    def get_top_misconceptions(self, k: int = 3) -> List[DetectedMisconception]:
        """返回置信度最高的前 k 个概念误区。"""
        return self.analyze().get("misconceptions", [])[:k]

    def analyze(self, mastery_matrix: Optional[dict] = None) -> dict:
        """即时派生认知诊断结果（不持久化）。

        Returns:
            {
              "status": "cold_start" | "ok",
              "misconceptions": List[DetectedMisconception],   # 概念级误区（瞬时检测产物）
              "weakness_ranking": List[dict],          # 认知级根因（blame 排序）
            }

        mastery_matrix 为预留参数（供后续 Goal/Transfer 阶段融合掌握度使用），
        当前派生完全基于事件流，不依赖它，避免误诊。
        """
        if self.is_cold_start():
            # 冷启动：绝不误诊，返回空结果
            return {"status": "cold_start", "misconceptions": [], "weakness_ranking": []}

        # 1) misconceptions：仅 correct==False 且 bug_id 非空
        error_events = [
            e for e in self.events
            if (not e.get("correct")) and e.get("bug_id")
        ]
        misconceptions = MisconceptionDetector().detect(error_events)

        # 2) weakness_ranking：认知级根因
        #    每条错误事件对「自身节点」累加 1.0*w，并沿直接前置链对「前置节点」
        #    累加 0.5*w，使根因（如 TP002）从下游失败（如 TP005）累积 blame 浮现。
        blame: Dict[str, float] = {}
        now = datetime.now()
        graph = self._load_graph()
        for e in self.events:
            if e.get("correct"):
                continue
            tp_id = e.get("tp_id", "")
            if not tp_id:
                continue
            w = event_weight(e.get("timestamp"), now)
            blame[tp_id] = blame.get(tp_id, 0.0) + SELF_BLAME_FACTOR * w
            if graph is not None:
                for prereq in graph.get_prerequisites(tp_id):
                    blame[prereq] = blame.get(prereq, 0.0) + PREREQ_BLAME_FACTOR * w

        weakness_ranking = [
            {"tp_id": tp, "blame": round(b, 6)}
            for tp, b in sorted(blame.items(), key=lambda kv: kv[1], reverse=True)
        ]
        return {
            "status": "ok",
            "misconceptions": misconceptions,
            "weakness_ranking": weakness_ranking,
        }

    @staticmethod
    def _load_graph():
        """懒加载知识图谱，避免在模块级与 knowledge_graph 耦合。"""
        try:
            from knowledge_graph.graph import KnowledgeGraph
            return KnowledgeGraph()
        except Exception:
            return None
