from typing import Callable, Dict, List


class EventBus:
    """极简发布订阅，用于解耦诊断 / 学习 / 分析。

    Track B 的实验引擎、分析看板可订阅以下事件而不侵入核心链路：
    - question_answered / diagnosed / model_updated / policy_decided
    - training_ready  (src 世界 orchestrator 暴露裸 TA_* 训练信号，MIG-04)
    - practice_ready  (backend 世界消费 training_ready，发布练习题，MIG-05)
    - feedback_ready  (backend 世界折回练习后发布更新学生 + 下一 plan，MIG-05)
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
