from typing import Dict, List, Optional

from .models import DiagnosisInput


def _norm(s: str) -> str:
    return (s or "").strip().lower()


class EvidenceExtractor:
    """证据抽取层（最小可用版）。

    专家系统与普通错题本的关键区别：不是「你错了」，而是
    「根据哪些证据判断你为什么错」。本层把一次作答转成结构化证据列表，
    供 Bug Matcher 与诊断引擎消费。S-Parser 句法证据接口仍预留。
    """

    def extract(
        self,
        question: str,
        answer: str,
        correct_answer: str,
        student=None,
        tp_id: Optional[str] = None,
        response_time_ms: int = 0,
        hint_used: bool = False,
        answer_changed: bool = False,
    ) -> List[Dict[str, str]]:
        ev: List[Dict[str, str]] = []

        # 1. 作答模式：答案与正确答案的偏差形态
        ev.append({
            "type": "answer_pattern",
            "value": self._classify_answer_pattern(answer, correct_answer),
        })

        # 2. 历史：同一 tp 的历史正确率（来自学生画像）
        if student is not None and tp_id is not None:
            ks = student.knowledge_state.get(tp_id)
            if ks is not None and ks.total_attempts > 0:
                fail_ratio = 1.0 - (ks.correct_count / ks.total_attempts)
                if fail_ratio >= 0.6:
                    ev.append({
                        "type": "history",
                        "value": f"past_{ks.total_attempts}_attempts_same_tp_failed",
                    })

        # 3. 时间：反应时
        if response_time_ms > 0:
            ev.append({
                "type": "time",
                "value": "answer_time < 5s" if response_time_ms < 5000 else "answer_time >= 5s",
            })

        # 4. 行为信号
        if hint_used:
            ev.append({"type": "hint", "value": "hint_used"})
        if answer_changed:
            ev.append({"type": "behavior", "value": "answer_changed"})

        return ev

    def extract_from_input(self, inp: DiagnosisInput) -> List[Dict[str, str]]:
        """兼容既有 DiagnosisInput 入参的便捷封装。"""
        return self.extract(
            question=getattr(inp, "question_id", ""),
            answer=inp.user_input,
            correct_answer=inp.correct_answer,
            response_time_ms=inp.response_time_ms,
            hint_used=inp.hint_used,
            answer_changed=inp.answer_changed,
        )

    @staticmethod
    def _classify_answer_pattern(answer: str, correct_answer: str) -> str:
        a, c = _norm(answer), _norm(correct_answer)
        if a == c:
            return "correct"
        # 非谓语形态混淆（最小启发式，后续可接 S-Parser）
        if a.endswith("ing") and c.endswith("ed"):
            return "doing/done confusion"
        if a.endswith("ed") and c.endswith("ing"):
            return "done/doing confusion"
        if a.endswith("s") and not c.endswith("s"):
            return "plural/agreement confusion"
        if c.endswith("ed") and not a.endswith("ed"):
            return "tense missing -ed"
        return f"mismatch:{a}!={c}"
