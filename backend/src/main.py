# -*- coding: utf-8 -*-
"""
main.py —— 决策层后端主入口（FastAPI）
======================================
参考《决策层规格说明书_V1.0.md》第 4 章（API 接口规格）。

POST /api/v1/engine/judge
  Request : Fact（session_id, user_id, current_word, user_input, action_type,
                   dwell_time, context, historical_behavior）
  Response: EngineResponse（status, matched_rules, merged_output）

集成：规则匹配引擎(rule_matcher) + 分层决断链(cascade_processor) + 变量解析器。
"""
import json
import os
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

from rule_matcher import match_rules, resolve_path
from cascade_processor import process as cascade_process
from core.runtime import Runtime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RULES_PATH = os.path.join(ROOT, "data", "rules_v1.json")

# ---------- 请求 / 响应模型 ----------
class Fact(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    session_id: str = ""
    user_id: str = ""
    # 兼容说明书 Phase 4.3 的 current_word 字段（与 word 等价）
    word: str = Field(alias="current_word")
    user_input: str = ""
    action_type: str = "stuck"   # "known"(认识) / "stuck"(卡壳)
    # 兼容旧引擎 / 测试脚本的 dwell_time_ms 字段
    dwell_time: int = Field(default=0, alias="dwell_time_ms")
    # 供 C 类混淆对联动：用户作答 vs 正确答案，用于推导 context.confusion_pair
    user_answer: str = ""
    correct_answer: str = ""
    context: Dict[str, Any] = {}
    historical_behavior: Dict[str, Any] = {}
    is_correct: Optional[bool] = None

    def to_fact_dict(self) -> Dict[str, Any]:
        d = self.model_dump()
        d["current_word"] = self.word  # 供变量解析器 {{current_word}} 使用
        if self.is_correct is None:
            d["is_correct"] = self.action_type in ("known", "认识", "pass", "过", "correct", "answer_submit")
        return d


class EngineResponse(BaseModel):
    status: str = "ok"
    matched_rules: List[str]
    merged_output: Dict[str, Any]


class JudgeRequest(BaseModel):
    """v4 核心闭环请求（替代旧 Fact 的 symptoms 视角，直接接收作答信号）。"""
    user_id: str
    question_id: str = ""
    user_input: str = ""
    correct_answer: str = ""
    response_time_ms: int = 0
    hint_used: bool = False
    answer_changed: bool = False
    tp_id: Optional[str] = None


# ---------- 知识库（Mock）----------
class MockKnowledgeBase:
    def __init__(self, rules_path: str = RULES_PATH):
        with open(rules_path, "r", encoding="utf-8") as f:
            self._rules = json.load(f)["rules"]
        self._confusion_map = {
            "affect": "effect", "effect": "affect",
            "adapt": "adopt", "adopt": "adapt",
            "quite": "quiet", "quiet": "quite",
            "lie": "lay", "lay": "lie",
        }
        # 规范化混淆对（用于从 user_answer/correct_answer 反推 context.confusion_pair）
        self._confusion_pairs = {
            "affect_effect": ("affect", "effect"),
            "adapt_adopt": ("adapt", "adopt"),
            "quite_quiet": ("quite", "quiet"),
            "lie_lay": ("lie", "lay"),
        }

    def get_enabled_rules(self) -> List[Dict[str, Any]]:
        return [r for r in self._rules if r.get("enabled", True)]

    def get_confusion_partner(self, word: str) -> Optional[str]:
        return self._confusion_map.get(word)

    def resolve_confusion_pair(self, a: str, b: str) -> Optional[str]:
        """若 (a,b) 构成已知混淆对，返回规范化 key（如 'adapt_adopt'），否则 None。"""
        if not a or not b:
            return None
        sa, sb = a.strip().lower(), b.strip().lower()
        for key, (x, y) in self._confusion_pairs.items():
            if {sa, sb} == {x, y}:
                return key
        return None


kb = MockKnowledgeBase()
runtime = Runtime()
app = FastAPI(title="BestBay 决策层引擎", version="v1")

# 允许前端（Web / 桌面 / 模拟器）跨域访问决策层接口。开发期放开全部来源。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/v1/engine/judge", response_model=EngineResponse)
def judge(fact: Fact):
    try:
        fact_dict = fact.to_fact_dict()
        # 从 user_answer / correct_answer 推导混淆对（context 未显式给出时）
        ctx = fact_dict.get("context")
        if isinstance(ctx, dict) and "confusion_pair" not in ctx:
            pair = kb.resolve_confusion_pair(fact.user_answer, fact.correct_answer)
            if pair:
                ctx["confusion_pair"] = pair
        rules = kb.get_enabled_rules()
        matched = match_rules(fact_dict, rules)
        merged = cascade_process(matched, fact_dict, kb)
        return EngineResponse(
            status="ok",
            matched_rules=[r["rule_id"] for r in matched],
            merged_output=merged,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"engine error: {e}")


@app.get("/health")
def health():
    return {"status": "ok", "rules_loaded": len(kb.get_enabled_rules())}


@app.post("/api/v1/judge", response_model=dict)
def judge_v4(req: JudgeRequest):
    """v4 核心闭环入口：返回 diagnosis / root_cause / mastery / next_action。

    对比旧 /api/v1/engine/judge：不依赖 cascade_processor，直接走 core.Runtime。
    """
    try:
        question = req.model_dump()
        return runtime.process(req.user_id, question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"v4 engine error: {e}")


@app.get("/api/v1/student/{user_id}/summary", response_model=dict)
def student_summary(user_id: str):
    """A2：学生认知记忆摘要 —— 直接回答『这个学生最主要的问题是什么？』。"""
    try:
        return runtime.summarize(user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"summary error: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
