from typing import List

from .models import StudentModel
from .repository import StudentRepository


class ColdStartInitializer:
    """冷启动定级：用 8 题快速定位学生所在 Layer，初始化 StudentModel。

    Phase 1.1 提供协议骨架；Phase 1.2 补全：题组设计、自适应选题、
    初始 KnowledgeState / CognitiveProfile / ErrorProfile 赋值。
    """

    COLD_START_QUESTION_COUNT = 8

    def __init__(self, repository: StudentRepository):
        self.repository = repository

    def select_questions(self) -> List[str]:
        """返回冷启动题组（按 Layer 0→6 分层抽样，共 8 题）。

        TODO Phase 1.2: 依据 knowledge_graph 的层结构生成自适应题组。
        """
        raise NotImplementedError("ColdStartInitializer.select_questions 将在 Phase 1.2 实现")

    def init_student(self, user_id: str) -> StudentModel:
        """创建/加载学生画像（冷启动前先用空白画像占位）。"""
        return self.repository.touch(user_id)
