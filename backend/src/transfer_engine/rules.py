"""Transfer Engine 规则常量与阈值（Track B）。

所有阈值集中在此，便于教研校准；不引用/修改 Track A 的 knowledge_graph。
"""

# 反应时参考上限（毫秒）：avg_time >= 此值时 speed=0；越快越接近 1。
SPEED_REFERENCE_MS: int = 30000

# Transfer Score 维度权重（文档 §4：T = 0.5*Accuracy + 0.3*Speed + 0.2*Stability）
W_ACCURACY: float = 0.5
W_SPEED: float = 0.3
W_STABILITY: float = 0.2

# 迁移分级阈值（作用于 transfer_score）
THRESHOLD_WEAK: float = 0.5       # score < 0.5 → 弱迁移
THRESHOLD_STRONG: float = 0.8     # score >= 0.8 → 强迁移

# 源域掌握度阈值（作用于 source_mastery）
THRESHOLD_SOURCE_LOW: float = 0.5  # source_mastery < 0.5 → 源域基础薄弱

# 决策动作（文档 §4 / 用户 B3 验收）
ACTION_ADVANCE = "advance"                          # 源域稳、迁移强 → 同域进阶
ACTION_ENTER_READING_LAB = "enter_reading_lab"      # 源域稳、迁移弱 → 转目标域（阅读）训练
ACTION_REPAIR_FOUNDATION = "repair_foundation"      # 源域本身弱 → 先补基础
ACTION_CONTINUE_TARGET = "continue_target_training" # 中等迁移 → 继续目标域

# 迁移分级标签
LEVEL_WEAK = "weak_transfer"
LEVEL_MODERATE = "moderate_transfer"
LEVEL_STRONG = "strong_transfer"
LEVEL_LOW_MASTERY = "low_mastery"

# 计算器层面的通用动作（与 B2 示例一致）
GENERIC_ACTION_SWITCH = "switch_training_domain"
GENERIC_ACTION_CONTINUE = "continue_target_training"
GENERIC_ACTION_ADVANCE = "advance"
