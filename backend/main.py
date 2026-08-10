# -*- coding: utf-8 -*-
"""
main.py —— BestBay 决策层后端主入口（FastAPI）
=============================================
对外契约严格对齐《前端接入方案》与 docs/judge_payload_sample.json /
docs/judge_resp.json：

  POST /api/v1/engine/judge
      Request : JudgeRequest（session_id, user_id, current_word, user_input,
                              action_type, dwell_time, context, historical_behavior）
      Response: JudgeResponse（status, matched_rules, merged_output）

  GET  /api/v1/srs/today        —— 今日待办（供前端击杀页拉取）
  POST /api/v1/srs/feedback     —— 提交复习结果（驱动 SM-2 记忆调度）

设计要点：
  * judge 委托给项目既有的真实引擎（backend/src 的 rule_matcher + cascade_processor +
    MockKnowledgeBase），复用 data/rules_v1.json，不重复造轮子、不打断已有实现。
  * 真实引擎产出的 merged_output 会被“翻译”为用户契约里的 MergedOutput 形状
    （primary_diagnosis / secondary_diagnosis / tags / schedules / ui_trigger）。
  * 设置环境变量 BESTBAY_MOCK=1 可切回纯 Mock（离线演示，无需真实引擎）。
"""
import json
import os
import sys
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 复用项目既有决策层引擎（backend/src 下的真实实现）
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from rule_matcher import match_rules                       # noqa: E402
from cascade_processor import process as cascade_process   # noqa: E402

# 通过 importlib 以独立模块名加载 backend/src/main.py，避免与运行中的 "main" 自身互相导入
import importlib.util as _ilu                              # noqa: E402

_src_main_spec = _ilu.spec_from_file_location(
    "bk_src_main", os.path.join(SRC, "main.py"))           # noqa: E402
_src_main = _ilu.module_from_spec(_src_main_spec)          # noqa: E402
_src_main_spec.loader.exec_module(_src_main)               # noqa: E402
MockKnowledgeBase = _src_main.MockKnowledgeBase           # noqa: E402

ROOT = os.path.dirname(HERE)
RULES_PATH = os.path.join(ROOT, "data", "rules_v1.json")
CLUSTERS_PATH = os.path.join(ROOT, "data", "word_clusters.json")

USE_MOCK = os.environ.get("BESTBAY_MOCK", "0") in ("1", "true", "True")

# 模块级缓存：规则库 + 知识库 + 词簇
_KB = MockKnowledgeBase(RULES_PATH)
_RULES = _KB.get_enabled_rules()
with open(CLUSTERS_PATH, encoding="utf-8") as _f:
    _CLUSTERS = json.load(_f)

# 全量词簇库（116 个，含 family_nodes / exam_sentences / confusion_pairs 等完整字段），
# 供『军火库』词簇进度页与『周末急救包』反查词义使用。
CLUSTERS_EXTENDED_PATH = os.path.join(ROOT, "data", "word_clusters_extended.json")
try:
    with open(CLUSTERS_EXTENDED_PATH, encoding="utf-8") as _f:
        _CLUSTERS_EXT = json.load(_f)
except FileNotFoundError:
    _CLUSTERS_EXT = _CLUSTERS

# 词簇按 cluster_id 反查表（供今日待办卡透传音标 / 例句 / 考点提示）
_CLUSTERS_EXT_BY_ID = {c.get("cluster_id"): c for c in _CLUSTERS_EXT}

# 周末急救包：收集用户在击杀中“挣扎过”的词（由 judge 把命中诊断的词写入）。
# 结构 {word: reason}，reason 取命中规则的诊断正文，便于前端展示“为什么进包”。
_WEEKEND_PACK: Dict[str, str] = {}

# 错词本：记录用户答错 / 卡壳过的词（MVP 内存态，全局按 card_id 索引）。
# 结构 {card_id: {word, meaning, pos, ph, example, hint, error_count, last_wrong_at}}。
_WEAK_WORDS: Dict[str, Dict[str, Any]] = {}

# word -> meaning 查表（覆盖基础库 + 全量库，供急救包/进度页反查释义）
_WORD_MEANING: Dict[str, str] = {}

def _index_meanings(clusters):
    for c in clusters:
        for fn in c.get("family_nodes", []):
            w = fn.get("word")
            if w and w not in _WORD_MEANING:
                _WORD_MEANING[w] = fn.get("meaning", "")

_index_meanings(_CLUSTERS)
_index_meanings(_CLUSTERS_EXT)

# 轻量内存态 SRS（MVP；生产态换 PostgreSQL + Redis，见需求规格 §九）
_SRS: Dict[str, Dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# 请求 / 响应模型（用户契约）
# ---------------------------------------------------------------------------
class Context(BaseModel):
    pos_before: Optional[str] = None
    pos_after: Optional[str] = None
    semantic_tags: List[str] = []


class Historical(BaseModel):
    consecutive_fast_know: int = 0
    error_count_24h: int = 0
    # 兼容真实引擎的扩展字段（前端可选上报，便于触发 P002/P003）
    repeated_errors: int = 0
    total_correct: int = 0


class JudgeRequest(BaseModel):
    session_id: str = ""
    user_id: str = ""
    current_word: str = ""
    user_input: str = ""
    action_type: str = "answer_submit"   # "answer_submit" | "flip" | "know"
    dwell_time: int = 0                  # ms
    context: Context = Context()
    historical_behavior: Historical = Historical()


class ScheduleItem(BaseModel):
    action: str
    target: str
    delay: int


class MergedOutput(BaseModel):
    primary_diagnosis: str
    secondary_diagnosis: Optional[str] = ""
    tags: List[str] = []
    schedules: List[ScheduleItem] = []
    ui_trigger: Dict[str, Any] = {}


class JudgeResponse(BaseModel):
    status: str = "success"              # "success" | "error"
    matched_rules: List[str] = []
    merged_output: MergedOutput


# ---------------------------------------------------------------------------
# 工具：把用户契约 Fact → 真实引擎期望的 fact_dict
# ---------------------------------------------------------------------------
def _build_fact_dict(req: JudgeRequest) -> Dict[str, Any]:
    is_correct = req.action_type in ("know", "correct", "pass", "过", "认识")
    ctx = req.context.model_dump()
    hb = req.historical_behavior.model_dump()
    return {
        "session_id": req.session_id,
        "user_id": req.user_id,
        "word": req.current_word,            # 真实引擎用 word 匹配 S/C 类规则
        "current_word": req.current_word,
        "user_input": req.user_input,
        "action_type": req.action_type,
        "dwell_time": req.dwell_time,
        "user_answer": req.user_input,
        "correct_answer": "",
        "context": ctx,
        "historical_behavior": hb,
        "is_correct": is_correct,
    }


def _coerce_delay(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        s = value.strip()
        try:
            if s.endswith("h"):
                return int(s[:-1])
            if s.endswith("d"):
                return int(s[:-1])
            return int(s)
        except ValueError:
            return 0
    return 0


def _translate(merged: Dict[str, Any], matched_rules: List[str]) -> MergedOutput:
    schedules = [
        ScheduleItem(
            action=s.get("action", ""),
            target=s.get("target", ""),
            delay=_coerce_delay(s.get("delay", 0)),
        )
        for s in merged.get("schedules", [])
    ]
    ui = dict(merged.get("ui_trigger", {}))
    ui.setdefault("popup_duration", 3000)   # 用户契约字段，补默认值
    return MergedOutput(
        primary_diagnosis=merged.get("primary_diagnosis", ""),
        secondary_diagnosis=merged.get("secondary_diagnosis", ""),
        tags=merged.get("tags", []),
        schedules=schedules,
        ui_trigger=ui,
    )


def _mock_response(req: JudgeRequest) -> JudgeResponse:
    """纯 Mock（BESTBAY_MOCK=1 时启用）：保证前端离线也能跑通。"""
    return JudgeResponse(
        status="success",
        matched_rules=["D001"],
        merged_output=MergedOutput(
            primary_diagnosis="【得分规则】冠词 + 形容词 + 名词 → 填形容词！",
            secondary_diagnosis="⚠️ 检测到犹豫（>3秒）→ 已标记",
            tags=["形副转换薄弱"],
            schedules=[ScheduleItem(action="schedule_cluster", target="adj_family", delay=0)],
            ui_trigger={"show_popup": True, "popup_style": "diagnostic_red", "popup_duration": 3000},
        ),
    )


# ---------------------------------------------------------------------------
# 轻量内存态 SRS
# ---------------------------------------------------------------------------
def _build_today_items(limit: int = 20) -> List[Dict[str, Any]]:
    """返回今日待办卡片列表，含音标、例句、考点提示。

    卡片来自基础词簇库 _CLUSTERS；音标 / 例句 / 提示则从全量富集库
    _CLUSTERS_EXT 按 cluster_id 反查（基础库不含 exam_sentences）。
    """
    items = []
    for c in _CLUSTERS:
        cid = c.get("cluster_id", "")
        ext = _CLUSTERS_EXT_BY_ID.get(cid, {})
        exam_sentences = ext.get("exam_sentences", [])
        example = exam_sentences[0].get("stem", "") if exam_sentences else ""
        hint = exam_sentences[0].get("hint", "") if exam_sentences else ""
        ph = ext.get("ph", "") or c.get("ph", "")
        for fn in c.get("family_nodes", []):
            items.append({
                "card_id": f"{cid}_{fn['word']}",
                "word": fn.get("word", ""),
                "meaning": fn.get("meaning", ""),
                "pos": fn.get("pos", ""),
                "ph": ph,
                "example": example,
                "hint": hint,
            })
            if len(items) >= limit:
                return items
    return items


def _track_weak_word(card_id: str, result: str) -> None:
    """维护错词本：wrong/hesitated 累加错误次数与最后答错时间；correct 递减/移除。

    反查逻辑与 _build_today_items 对称：card_id 形如 {cluster_id}_{word}，
    其中 cluster_id 本身也可能含 '_'（如 c0001），word 为单个词，故按【第一个】'_'
    切分，再从富集库取释义/音标/例句/考点。
    """
    if result == "correct":
        rec = _WEAK_WORDS.get(card_id)
        if rec:
            rec["error_count"] = max(0, rec.get("error_count", 0) - 1)
            if rec["error_count"] <= 0:
                _WEAK_WORDS.pop(card_id, None)
            else:
                _WEAK_WORDS[card_id] = rec
        return
    if result not in ("wrong", "hesitated"):
        return
    cid, _, w = card_id.partition("_")  # 第一个 '_' 之前是 cluster_id
    ext = _CLUSTERS_EXT_BY_ID.get(cid, {})
    exam_sentences = ext.get("exam_sentences", [])
    example = exam_sentences[0].get("stem", "") if exam_sentences else ""
    hint = exam_sentences[0].get("hint", "") if exam_sentences else ""
    ph = ext.get("ph", "") or ""
    # 在词簇的 family_nodes 里精确定位该 word 的释义
    meaning = ""
    for fn in ext.get("family_nodes", []):
        if fn.get("word") == w:
            meaning = fn.get("meaning", "")
            break
    if not meaning:
        meaning = _WORD_MEANING.get(w, "")
    rec = _WEAK_WORDS.get(card_id) or {
        "card_id": card_id,
        "word": w,
        "meaning": meaning,
        "pos": "",
        "ph": ph,
        "example": example,
        "hint": hint,
        "error_count": 0,
        "last_wrong_at": "",
    }
    rec["error_count"] = rec.get("error_count", 0) + 1
    rec["last_wrong_at"] = datetime.now().isoformat()
    _WEAK_WORDS[card_id] = rec


def _srs_feedback(card_id: str, result: str, dwell_time: int) -> Dict[str, Any]:
    st = _SRS.get(card_id) or {"interval": 1, "ease": 2.5, "level": 0}
    correct = result == "correct"
    if correct:
        st["level"] += 1
        st["ease"] = min(3.0, st["ease"] + 0.1)
        st["interval"] = max(1, round(st["interval"] * st["ease"])) if st["level"] > 1 else (6 if st["level"] == 1 else 1)
    else:
        st["level"] = max(0, st["level"] - 1)
        st["ease"] = max(1.3, st["ease"] - 0.2)
        st["interval"] = max(1, round(st["interval"] * 0.5))
    _SRS[card_id] = st

    # 错词本：记录答错 / 卡壳过的词；答对则递减 / 移除。
    _track_weak_word(card_id, result)

    next_review = (date.today() + timedelta(days=st["interval"])).isoformat()
    return {
        "card_id": card_id,
        "result": result,
        "srs_level": st["level"],
        "interval_days": st["interval"],
        "ease_factor": round(st["ease"], 3),
        "next_review_date": next_review,
        "dwell_time": dwell_time,
    }


# ---------------------------------------------------------------------------
# 军火库词簇进度 / 周末急救包 辅助
# ---------------------------------------------------------------------------
_FREQ_BASE = {"high": 0.55, "中": 0.5, "medium": 0.42,
              "low": 0.28, "低": 0.25}


def _deterministic_baseline(cluster: Dict[str, Any]) -> float:
    """未学习词簇的确定性估值（稳定可复现，避免进度页全空）。

    依据 cluster_id 散列 + 难度 + 考频给出 0~0.95 的稳定基线，
    刷新页面不会跳动，便于演示『军火库』进度页。
    """
    seed = sum(ord(ch) for ch in cluster.get("cluster_id", ""))
    try:
        seed += int(cluster.get("difficulty", 3)) * 7
    except (ValueError, TypeError):
        seed += 21  # 难度字段缺失/非数字（如 '—'）时的兜底
    base = _FREQ_BASE.get(str(cluster.get("exam_frequency", "")).lower(), 0.35)
    jitter = (seed % 20) / 100.0          # 0.00 ~ 0.19
    return round(min(0.95, base + jitter), 2)


def _cluster_mastery(cluster: Dict[str, Any]):
    """返回 (studied, mastered, total, rate, status)。"""
    family = cluster.get("family_nodes", [])
    total = len(family) or 1
    studied = 0
    mastered = 0
    for fn in family:
        cid = f"{cluster.get('cluster_id', '')}_{fn.get('word', '')}"
        st = _SRS.get(cid)
        if st:
            studied += 1
            if st.get("level", 0) >= 3:
                mastered += 1
    if studied > 0:
        rate = round(mastered / total, 2)
        status = "mastered" if rate >= 0.8 else "learning"
    else:
        rate = _deterministic_baseline(cluster)
        status = "learning" if rate > 0 else "new"
    return studied, mastered, total, rate, status


# ---------------------------------------------------------------------------
# 应用
# ---------------------------------------------------------------------------
app = FastAPI(title="BestBay Engine", version="1.0")

# 允许前端（Web / 桌面 / 模拟器）跨域访问决策层接口。
# 开发期放开全部来源；生产应收窄为受信域名。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/v1/engine/judge", response_model=JudgeResponse)
def judge_endpoint(req: JudgeRequest) -> JudgeResponse:
    if USE_MOCK:
        return _mock_response(req)
    try:
        fact_dict = _build_fact_dict(req)
        # 从 user_answer / correct_answer 反推混淆对（context 未显式给出时）
        ctx = fact_dict.get("context")
        if isinstance(ctx, dict) and "confusion_pair" not in ctx:
            pair = _KB.resolve_confusion_pair(req.user_input, "")
            if pair:
                ctx["confusion_pair"] = pair
        matched = match_rules(fact_dict, _RULES)
        merged = cascade_process(matched, fact_dict, _KB)
        # 兜底：项目既有 cascade_processor 仅对 P1 规则产出 primary_diagnosis，
        # P2/P3（如 S001 多音词）的诊断文本被丢弃。为让前端弹窗有正文，这里把
        # 命中规则里第一条 show_diagnosis 文本补回 primary_diagnosis（仅作展示层补全）。
        if not merged.get("primary_diagnosis") and matched:
            sd = (
                matched[0]
                .get("conclusions", {})
                .get("show_diagnosis", {})
                .get("text", "")
            )
            if sd:
                merged["primary_diagnosis"] = sd.replace(
                    "{{current_word}}", req.current_word
                )
        # 周末急救包：把“用户挣扎过且命中诊断”的词收进待清剿列表。
        # 优先采用引擎显式置位 ui_trigger.add_to_weekend_pack；
        # 否则以“命中规则且有诊断正文”作为兜底判定（击杀页仅在错/犹豫时调 judge）。
        add_flag = merged.get("ui_trigger", {}).get("add_to_weekend_pack")
        if add_flag or (matched and merged.get("primary_diagnosis")):
            _WEEKEND_PACK[req.current_word] = merged.get(
                "primary_diagnosis", "易错 / 需巩固"
            )
        return JudgeResponse(
            status="success",
            matched_rules=[r["rule_id"] for r in matched],
            merged_output=_translate(merged, matched),
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"engine error: {e}")


@app.get("/api/v1/srs/today")
def srs_today(user_id: str = "demo") -> Dict[str, Any]:
    items = _build_today_items()
    return {"date": date.today().isoformat(), "total": len(items), "items": items}


class FeedbackBody(BaseModel):
    user_id: str = "demo"
    card_id: str
    result: str = "correct"     # correct | wrong | hesitated
    dwell_time: int = 0


@app.post("/api/v1/srs/feedback")
def srs_feedback(body: FeedbackBody) -> Dict[str, Any]:
    card = _srs_feedback(body.card_id, body.result, body.dwell_time)
    return {"status": "ok", "card": card}


@app.get("/api/v1/srs/weekend_pack")
def srs_weekend_pack(user_id: str = "demo") -> Dict[str, Any]:
    """周末急救包：返回被 judge 标记进待清剿列表的词（用户挣扎过的词）。"""
    items = [
        {"word": w, "meaning": _WORD_MEANING.get(w, ""), "reason": r}
        for w, r in _WEEKEND_PACK.items()
    ]
    return {
        "date": date.today().isoformat(),
        "total": len(items),
        "items": items,
    }


@app.get("/api/v1/srs/weak_words")
def srs_weak_words(user_id: str = "demo") -> Dict[str, Any]:
    """错词本（C 功能）：返回用户答错 / 卡壳过的单词（含错误次数、最后答错时间）。

    按错误次数降序、其次最后答错时间降序排列。数据来自内存态 SRS（MVP）。
    """
    items = sorted(
        _WEAK_WORDS.values(),
        key=lambda r: (r.get("error_count", 0), r.get("last_wrong_at", "")),
        reverse=True,
    )
    return {"total": len(items), "items": items}


@app.get("/api/v1/srs/cluster_progress")
def srs_cluster_progress(user_id: str = "demo") -> Dict[str, Any]:
    """军火库词簇进度页：返回 116 个词簇的掌握率。

    已学习的词簇按 SRS 真实进度（level>=3 记为掌握）计算；未学习词簇用确定性
    基线估值，保证进度页稳定可复现、非空。
    """
    clusters = []
    for c in _CLUSTERS_EXT:
        studied, mastered, total, rate, status = _cluster_mastery(c)
        clusters.append({
            "cluster_id": c.get("cluster_id", ""),
            "core_word": c.get("core_word", ""),
            "ph": c.get("ph", ""),
            "level": c.get("level", ""),
            "exam_frequency": c.get("exam_frequency", ""),
            "difficulty": c.get("difficulty", 0),
            "mastered_cards": mastered,
            "total_cards": total,
            "studied": studied,
            "mastery_rate": rate,
            "status": status,
        })
    clusters.sort(key=lambda x: x["mastery_rate"], reverse=True)
    return {"total_clusters": len(clusters), "clusters": clusters}


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "mode": "mock" if USE_MOCK else "real",
        "rules_loaded": len(_RULES),
        "clusters_loaded": len(_CLUSTERS),
        "clusters_ext_loaded": len(_CLUSTERS_EXT),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
