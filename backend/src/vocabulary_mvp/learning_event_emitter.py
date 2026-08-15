"""learning_event_emitter.py — M4 LEARNING_EVENT 发射器（Wave 1，Vocab MVP）。

职责：按 `docs/event_contract_v1.md`（v1.0）发射合法 `LEARNING_EVENT`，domain=vocab。
append-only 落 `data/events/vocab_fastpass_<user>.jsonl`。

设计约束（PO LOCKED）：
  * Fast Pass 每个自评都 emit 一条合法 LEARNING_EVENT（验收 #2 要求）。
  * 仅构造契约合法 JSON，不触发 diagnosis / evidence / ERR_VOCAB_*。
  * 事件流 append-only（契约 §7），派生值不落库。
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Dict, Optional

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DEFAULT_EVENTS_DIR = os.path.join(_REPO_ROOT, "data", "events")

REQUIRED_TOP = {"event", "version", "type", "user_id", "timestamp", "domain", "tp_id", "result", "context"}
REQUIRED_RESULT = {"outcome"}


class LearningEventEmitter:
    def __init__(self, events_dir: str = DEFAULT_EVENTS_DIR):
        self.events_dir = events_dir
        os.makedirs(self.events_dir, exist_ok=True)

    def emit(
        self,
        *,
        user_id: str,
        session_id: str,
        domain: str,
        tp_id: Optional[str],
        outcome: str,
        context: Optional[Dict] = None,
        event_type: str = "answer_result",
    ) -> Dict:
        """构造并（append-only）落盘一条合法 LEARNING_EVENT，返回该事件 dict。"""
        event = {
            "event": "LEARNING_EVENT",
            "version": "1.0",
            "type": event_type,
            "user_id": user_id,
            "session_id": session_id,
            "timestamp": datetime.now().astimezone().isoformat(),
            "domain": domain,
            "tp_id": tp_id,
            "result": {
                "outcome": outcome,
                "attempts": 1,
                "hint_used": False,
            },
            "context": context or {},
        }
        self.validate(event)
        # append-only
        path = os.path.join(self.events_dir, f"vocab_fastpass_{user_id}.jsonl")
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    @staticmethod
    def validate(event: Dict) -> None:
        """校验契约最小集（必须字段齐全）。非法则抛 ValueError。"""
        missing = REQUIRED_TOP - set(event.keys())
        if missing:
            raise ValueError(f"LEARNING_EVENT 缺字段: {sorted(missing)}")
        if not isinstance(event.get("result"), dict) or (REQUIRED_RESULT - set(event["result"].keys())):
            raise ValueError("LEARNING_EVENT.result 缺 outcome")
        if event.get("event") != "LEARNING_EVENT":
            raise ValueError("LEARNING_EVENT.event 必须为 'LEARNING_EVENT'")
        if event.get("version") != "1.0":
            raise ValueError("LEARNING_EVENT.version 必须为 '1.0'")
        if event.get("domain") != "vocab":
            raise ValueError("本发射器只发 domain=vocab 事件")
