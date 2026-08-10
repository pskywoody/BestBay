from typing import Any, Dict, List, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Status

# ==========================================
# 1. 数据契约定义 (Data Models)
# ==========================================

class Operator(str, Enum):
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    LT = "lt"
    GTE = "gte"
    LTE = "lte"
    CONTAINS = "contains"
    IN = "in"

class Condition(BaseModel):
    fact: str  # 支持点号路径，如 "context.pos_after"
    operator: Operator
    value: Any

class ShowDiagnosisAction(BaseModel):
    text: str

class ScheduleAction(BaseModel):
    action: str  # schedule_word, schedule_cluster, schedule_confusion_pair
    target: str
    delay: Union[int, str] = 0

class Conclusions(BaseModel):
    show_diagnosis: Optional[ShowDiagnosisAction] = None
    add_tag: Optional[str] = None
    schedule_word: Optional[ScheduleAction] = None
    schedule_cluster: Optional[ScheduleAction] = None
    schedule_confusion_pair: Optional[ScheduleAction] = None
    add_to_weekend_pack: Optional[bool] = False
    force_quiz: Optional[bool] = False

class Rule(BaseModel):
    rule_id: str
    name: str
    priority: int = Field(..., ge=1, le=3)  # P1, P2, P3
    enabled: bool = True
    conditions: List[Condition]
    conclusions: Conclusions

class Fact(BaseModel):
    word: str
    current_word: Optional[str] = None
    correct_answer: Optional[str] = None
    user_answer: Optional[str] = None
    dwell_time_ms: int = 0
    is_correct: bool
    context: Dict[str, Any] = Field(default_factory=dict)
    historical_behavior: Dict[str, Any] = Field(default_factory=dict)

class JudgeResponse(BaseModel):
    matched_rules: List[str]
    merged_output: Dict[str, Any]

# ==========================================
# 2. 决策层 4 大核心模块实现
# ==========================================

class VariableResolver:
    """模块 3：变量解析器"""
    @staticmethod
    def resolve(template: str, fact: Fact, knowledge_base: Any) -> str:
        if not template:
            return ""
        
        result = template
        # 常见占位符替换
        if "{{current_word}}" in result and fact.current_word:
            result = result.replace("{{current_word}}", fact.current_word)
        if "{{correct_answer}}" in result and fact.correct_answer:
            result = result.replace("{{correct_answer}}", fact.correct_answer)
        if "{{target_word}}" in result:
            result = result.replace("{{target_word}}", fact.word)
        if "{{confusion_pair_partner}}" in result:
            partner = knowledge_base.get_confusion_partner(fact.word)
            result = result.replace("{{confusion_pair_partner}}", partner or "")
            
        return result

class RuleMatcher:
    """模块 1：规则匹配引擎"""
    @staticmethod
    def _resolve_path(data: Dict[str, Any], path: str) -> Any:
        """解析点号路径（如 context.pos_after）"""
        keys = path.split('.')
        curr = data
        for key in keys:
            if isinstance(curr, dict) and key in curr:
                curr = curr[key]
            else:
                return None
        return curr

    @classmethod
    def _evaluate_condition(cls, fact_value: Any, operator: Operator, cond_value: Any) -> bool:
        """运算符逻辑判断"""
        if fact_value is None:
            return False
        
        if operator == Operator.EQ:
            return fact_value == cond_value
        elif operator == Operator.NE:
            return fact_value != cond_value
        elif operator == Operator.GT:
            return fact_value > cond_value
        elif operator == Operator.LT:
            return fact_value < cond_value
        elif operator == Operator.GTE:
            return fact_value >= cond_value
        elif operator == Operator.LTE:
            return fact_value <= cond_value
        elif operator == Operator.CONTAINS:
            return cond_value in fact_value if hasattr(fact_value, '__contains__') else False
        elif operator == Operator.IN:
            return fact_value in cond_value if hasattr(cond_value, '__contains__') else False
        return False

    @classmethod
    def match(cls, fact: Fact, rules: List[Rule]) -> List[Rule]:
        matched = []
        fact_dict = fact.model_dump()

        for rule in rules:
            if not rule.enabled:
                continue
                
            all_match = True
            for cond in rule.conditions:
                fact_val = cls._resolve_path(fact_dict, cond.fact)
                if not cls._evaluate_condition(fact_val, cond.operator, cond.value):
                    all_match = False
                    break
            
            if all_match:
                matched.append(rule)

        # 约束 2：按优先级排序（Priority 小的优先，即 P1 > P2 > P3），最多取 3 条
        matched.sort(key=lambda x: x.priority)
        return matched[:3]

class CascadeProcessor:
    """模块 2：分层决断链"""
    @staticmethod
    def process(matched_rules: List[Rule], fact: Fact, knowledge_base: Any) -> Dict[str, Any]:
        p1_rules = [r for r in matched_rules if r.priority == 1]
        p2_rules = [r for r in matched_rules if r.priority == 2]
        p3_rules = [r for r in matched_rules if r.priority == 3]

        merged_tags = []
        merged_schedules = []
        primary_diag = ""
        secondary_diag_list = []
        show_popup = False
        popup_style = "none"
        force_quiz = False

        # --- P1 处理（考点规则：主文本与强弹窗） ---
        if p1_rules:
            top_p1 = p1_rules[0]
            if top_p1.conclusions.show_diagnosis:
                raw_text = top_p1.conclusions.show_diagnosis.text
                primary_diag = VariableResolver.resolve(raw_text, fact, knowledge_base)
            
            show_popup = True
            popup_style = "diagnostic_red" if not fact.is_correct else "diagnostic_green"
            
            # P1 规则的标签与调度
            if top_p1.conclusions.add_tag:
                merged_tags.append(top_p1.conclusions.add_tag)
            
            for sched_attr in ['schedule_word', 'schedule_cluster', 'schedule_confusion_pair']:
                sched_item = getattr(top_p1.conclusions, sched_attr)
                if sched_item:
                    merged_schedules.append(sched_item.model_dump())

        # --- P2 处理（顽固死角：追加标签和调度） ---
        for rule in p2_rules:
            if rule.conclusions.add_tag:
                merged_tags.append(rule.conclusions.add_tag)
            if rule.conclusions.force_quiz:
                force_quiz = True
            for sched_attr in ['schedule_word', 'schedule_cluster', 'schedule_confusion_pair']:
                sched_item = getattr(rule.conclusions, sched_attr)
                if sched_item:
                    merged_schedules.append(sched_item.model_dump())

        # --- P3 处理（行为规则：追加状态栏文本，不覆盖 P1） ---
        for rule in p3_rules:
            if rule.conclusions.show_diagnosis:
                raw_text = rule.conclusions.show_diagnosis.text
                resolved = VariableResolver.resolve(raw_text, fact, knowledge_base)
                secondary_diag_list.append(resolved)
            
            if rule.conclusions.add_tag:
                merged_tags.append(rule.conclusions.add_tag)
            
            for sched_attr in ['schedule_word', 'schedule_cluster', 'schedule_confusion_pair']:
                sched_item = getattr(rule.conclusions, sched_attr)
                if sched_item:
                    merged_schedules.append(sched_item.model_dump())

        # 组合诊断文本（约束 1：诊断合而不丢）
        final_diagnosis = primary_diag
        if secondary_diag_list:
            sec_text = " | ".join(secondary_diag_list)
            final_diagnosis = f"{primary_diag} | {sec_text}" if primary_diag else sec_text

        # 标签去重
        dedup_tags = list(dict.fromkeys(merged_tags))

        return {
            "diagnosis_text": final_diagnosis,
            "tags": dedup_tags,
            "schedules": merged_schedules,
            "ui_trigger": {
                "show_popup": show_popup,
                "popup_style": popup_style,
                "force_quiz": force_quiz
            }
        }

# ==========================================
# 3. 知识库 Mock 服务与 API 路由注册
# ==========================================

class MockKnowledgeBase:
    """模拟知识库热加载与辅助数据服务"""
    def __init__(self):
        # 预载入示例规则（生产环境中支持 5 分钟热加载/Redis PubSub）
        self.rules = [
            Rule(
                rule_id="TC-D001",
                name="词性转换错选",
                priority=1,
                conditions=[
                    Condition(fact="is_correct", operator=Operator.EQ, value=False),
                    Condition(fact="context.error_type", operator=Operator.EQ, value="POS_MISMATCH")
                ],
                conclusions=Conclusions(
                    show_diagnosis=ShowDiagnosisAction(text="【得分规则】{{context.pos_before}}→{{context.pos_after}} 转换考点！"),
                    add_tag="形副转换薄弱",
                    schedule_cluster=ScheduleAction(action="schedule_cluster", target="adj_family", delay=0)
                )
            ),
            Rule(
                rule_id="TC-B001",
                name="答题犹疑",
                priority=3,
                conditions=[
                    Condition(fact="dwell_time_ms", operator=Operator.GT, value=3000)
                ],
                conclusions=Conclusions(
                    show_diagnosis=ShowDiagnosisAction(text="⚠️ 检测到犹豫"),
                    add_tag="高频卡壳待观察",
                    schedule_word=ScheduleAction(action="schedule_word", target="{{target_word}}", delay="4h")
                )
            )
        ]

    def get_enabled_rules(self) -> List[Rule]:
        return self.rules

    def get_confusion_partner(self, word: str) -> Optional[str]:
        confusion_map = {"adapt": "adopt", "affect": "effect"}
        return confusion_map.get(word)

kb_service = MockKnowledgeBase()
router = APIRouter(prefix="/api/v1/engine", tags=["Inference Engine"])

@router.post("/judge", response_model=JudgeResponse, status_code=Status.HTTP_200_OK)
async def judge_fact(fact: Fact):
    """
    模块 4：执行器 (Actuator) API 入口
    """
    try:
        rules = kb_service.get_enabled_rules()
        
        # 1. 匹配规则
        matched_rules = RuleMatcher.match(fact, rules)
        matched_ids = [r.rule_id for r in matched_rules]
        
        # 2. 分层决断与变量解析
        merged_output = CascadeProcessor.process(matched_rules, fact, kb_service)
        
        return JudgeResponse(
            matched_rules=matched_ids,
            merged_output=merged_output
        )
    except Exception as e:
        raise HTTPException(
            status_code=Status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference Engine processing error: {str(e)}"
        )