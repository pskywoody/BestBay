from student_model.repository import StudentRepository
from student_model.models import StudentModel


class Session:
    """一次学习会话：加载 / 保存该学生的 StudentModel。"""

    def __init__(self, user_id: str, repository: StudentRepository = None):
        self.user_id = user_id
        self.repository = repository or StudentRepository()
        self.model: StudentModel = self.repository.load(user_id) or self.repository.touch(user_id)

    def save(self) -> None:
        self.repository.save(self.model)
