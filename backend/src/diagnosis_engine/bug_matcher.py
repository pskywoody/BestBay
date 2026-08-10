import json
import os
from typing import Dict, List, Optional

# bug_matcher.py 位于 backend/src/diagnosis_engine/，向上两级得到 backend/
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(_HERE))
_DEFAULT_LIB_PATH = os.path.join(_BACKEND_DIR, "data", "bug_library.json")


class BugMatcher:
    """Bug Library 匹配：把一次作答 / 知识点映射到具体的语法 Bug 定义。"""

    def __init__(self, lib_path: str = _DEFAULT_LIB_PATH):
        with open(lib_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.bugs: Dict[str, dict] = {b['bug_id']: b for b in data.get('bugs', [])}

    def match_by_tp(self, tp_id: Optional[str]) -> Optional[dict]:
        """按知识点 tp_id 命中其关联 Bug（取第一个）。"""
        if not tp_id:
            return None
        for bug in self.bugs.values():
            if tp_id in (bug.get('tp_ids') or []):
                return bug
        return None

    def match_by_error_type(self, error_type: str) -> Optional[dict]:
        """按错误类型（rule_missing / concept_confusion / careless_error）命中 Bug。"""
        for bug in self.bugs.values():
            if bug.get('error_type') == error_type:
                return bug
        return None

    def match(self, tp_id: Optional[str] = None, error_type: Optional[str] = None) -> Optional[dict]:
        """组合匹配：优先 tp_id，其次 error_type，最后回退到库内第一条。"""
        bug = self.match_by_tp(tp_id)
        if bug is None and error_type:
            bug = self.match_by_error_type(error_type)
        if bug is None and self.bugs:
            bug = next(iter(self.bugs.values()))
        return bug

    def all_bugs(self) -> List[dict]:
        return list(self.bugs.values())
