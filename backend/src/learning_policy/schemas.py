from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MotivationSignal:
    enabled: bool = True
    type: str = "bug_kill"          # "bug_kill" | "boss_unlock" | "streak_bonus"
    level: int = 1
    message: str = ""
    score_delta: float = 0.0


@dataclass
class LearningPolicyOutput:
    learning_target: dict       # {"tp_id": "TP005", "bug_id": "BUG_SYN_001"}
    strategy: dict              # {"type": "error_contrast", "duration": 15}
    motivation_signal: Optional[MotivationSignal] = None
    next_check_hours: int = 48
