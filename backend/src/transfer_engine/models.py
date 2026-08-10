"""Transfer Engine 数据模型（Track B）。

TransferEvidence：从跨域事件派生出的「原始证据」（只读消费 StudentModel / EventBus，
不持久化 transfer 值，只存事实事件，派生计算交由引擎）。
TransferResult：迁移诊断结果（分数、分级、诊断文案、推荐动作）。
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TransferEvidence:
    """某 (source_tp, source_domain → target_domain) 的迁移原始证据。

    对应文档 phase1.3_cognitive_os.md §3 的 Raw Memory 原则：transfer 是结果不是事实，
    本结构只承载可在目标域统计到的原始计数；transfer_score / level / action 全部由引擎派生。
    """

    source_tp: str                # 源知识点，如 "TP005"（非谓语）
    source_domain: str            # 源域，如 "grammar"
    target_domain: str            # 目标域，如 "reading"
    attempts: int = 0             # 该知识点在目标域出现/作答次数
    correct: int = 0              # 其中正确迁移次数
    avg_response_time: float = 0.0  # 目标域平均反应时（毫秒）
    stability: float = 0.0        # 目标域跨时间保持度（0-1）

    @property
    def accuracy(self) -> float:
        """目标域作答正确率 = correct / attempts。"""
        if self.attempts <= 0:
            return 0.0
        return self.correct / self.attempts


@dataclass
class TransferResult:
    """迁移诊断结果（文档 §4 输出 schema 的扩展）。"""

    knowledge_id: str             # 如 "TP005"
    source_mastery: float         # 源域掌握度（来自 StudentModel，只读）
    target_domain: str            # 目标域
    transfer_score: float         # 迁移分 0-1
    level: str                    # 分级：weak_transfer / moderate_transfer / strong_transfer / low_mastery
    diagnosis: str                # 人类可读诊断文案
    recommendation: str           # 推荐动作（enter_reading_lab / repair_foundation / advance / ...）
    source_domain: str = ""       # 源域（冗余携带，便于上层编排）
    action: str = ""              # 兼容 B2 通用动作字段（= recommendation）
    evidence: Optional[TransferEvidence] = None
