import json
import os
from dataclasses import asdict
from typing import Dict, Optional

from .models import StudentModel, KnowledgeState, CognitiveProfile, ErrorProfile
from .history import AttemptHistory, AttemptRecord
from .cognitive_memory import CognitiveHistory, TPCognitiveHistory
from .misconception import MisconceptionMemory, Misconception
# Phase 1.3.1 Learning Memory Layer（Raw Memory 唯一事实来源，绝对导入避免循环）
from core.memory_projection import LearningMemory

# repository.py 位于 backend/src/student_model/，向上两级得到 backend/
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(_HERE))
_USERS_DIR = os.path.join(_BACKEND_DIR, "data", "users")


class StudentRepository:
    """学生画像读写服务：持久化到 data/users/{user_id}.json。"""

    def __init__(self, users_dir: str = _USERS_DIR):
        self.users_dir = users_dir
        os.makedirs(self.users_dir, exist_ok=True)

    def _path(self, user_id: str) -> str:
        return os.path.join(self.users_dir, f"{user_id}.json")

    def load(self, user_id: str) -> Optional[StudentModel]:
        p = self._path(user_id)
        if not os.path.exists(p):
            return None
        with open(p, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return self._from_dict(data)

    def save(self, model: StudentModel) -> None:
        with open(self._path(model.user_id), 'w', encoding='utf-8') as f:
            json.dump(asdict(model), f, ensure_ascii=False, indent=2)

    def exists(self, user_id: str) -> bool:
        return os.path.exists(self._path(user_id))

    def touch(self, user_id: str) -> StudentModel:
        """若不存在则创建一个空白画像并返回。"""
        existing = self.load(user_id)
        if existing is None:
            model = StudentModel(user_id=user_id)
            self.save(model)
            return model
        return existing

    @staticmethod
    def _from_dict(data: Dict) -> StudentModel:
        knowledge_state = {
            k: KnowledgeState(**v)
            for k, v in data.get('knowledge_state', {}).items()
        }
        # 向后兼容：旧画像可能没有三层记忆结构
        attempt_history = AttemptHistory(
            records=[
                AttemptRecord(**r)
                for r in data.get('attempt_history', {}).get('records', [])
            ],
            max_len=data.get('attempt_history', {}).get('max_len', 100),
        )
        cognitive_history = CognitiveHistory(
            by_tp={
                k: TPCognitiveHistory(
                    tp_id=v.get('tp_id', k),
                    attempts=v.get('attempts', 0),
                    first_error=v.get('first_error'),
                    last_error=v.get('last_error'),
                    first_seen_at=v.get('first_seen_at'),
                    last_seen_at=v.get('last_seen_at'),
                    error_type_counts=v.get('error_type_counts', {}),
                    correct_count=v.get('correct_count', 0),
                    wrong_count=v.get('wrong_count', 0),
                )
                for k, v in data.get('cognitive_history', {}).get('by_tp', {}).items()
            }
        )
        misconception_memory = MisconceptionMemory(
            by_bug={
                k: Misconception(
                    bug_id=v.get('bug_id', k),
                    name=v.get('name', ''),
                    description=v.get('description', ''),
                    frequency=v.get('frequency', 0),
                    confidence=v.get('confidence', 0.0),
                    first_seen=v.get('first_seen'),
                    last_seen=v.get('last_seen'),
                    tp_ids=list(v.get('tp_ids', [])),
                )
                for k, v in data.get('misconception_memory', {}).get('by_bug', {}).items()
            }
        )
        return StudentModel(
            user_id=data['user_id'],
            knowledge_state=knowledge_state,
            cognitive_profile=CognitiveProfile(**data.get('cognitive_profile', {})),
            error_profile=ErrorProfile(**data.get('error_profile', {})),
            behavior=data.get('behavior', {}),
            attempt_history=attempt_history,
            cognitive_history=cognitive_history,
            misconception_memory=misconception_memory,
            # Phase 1.3.1：从持久化的 {"events": [...]} 重建 Raw Memory
            learning_memory=LearningMemory(events=data.get("learning_memory", {}).get("events", [])),
            created_at=data.get('created_at', ''),
            updated_at=data.get('updated_at', ''),
        )
