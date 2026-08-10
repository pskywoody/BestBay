from dataclasses import dataclass, field
from typing import Dict


@dataclass
class Goal:
    target_score: int = 120
    days_left: int = 60
    current: Dict[str, float] = field(default_factory=dict)  # {"Grammar": 85, "Reading": 65, "Writing": 55}
