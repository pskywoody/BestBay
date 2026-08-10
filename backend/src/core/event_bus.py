from typing import Callable, Dict, List


class EventBus:
    """极简发布订阅，用于解耦诊断 / 学习 / 分析。

    Track B 的实验引擎、分析看板可订阅以下事件而不侵入核心链路：
    - question_answered / diagnosed / model_updated / policy_decided
    订阅者异常不应中断主流程。
    """

    def __init__(self):
        self._subs: Dict[str, List[Callable]] = {}

    def subscribe(self, event: str, fn: Callable) -> None:
        self._subs.setdefault(event, []).append(fn)

    def publish(self, event: str, payload) -> None:
        for fn in self._subs.get(event, []):
            try:
                fn(payload)
            except Exception:
                # 订阅者失败不得影响主闭环
                pass
