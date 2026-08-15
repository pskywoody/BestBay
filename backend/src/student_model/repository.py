import json
import os
from typing import Dict, Optional

from .models import StudentModel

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
        # MIG-02: canonical StudentModel is no longer a @dataclass, so serialize via
        # its own to_dict() (covers A-world knowledge_state + memory layers AND
        # B-world knowledge_mastery/error_history/forgetting_curve/confidence/recent_performance).
        with open(self._path(model.user_id), 'w', encoding='utf-8') as f:
            json.dump(model.to_dict(), f, ensure_ascii=False, indent=2)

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
        # MIG-02: canonical StudentModel owns its (de)serialization via from_dict/to_dict,
        # covering both A-world (knowledge_state + memory layers) and B-world fields.
        return StudentModel.from_dict(data)
