"""persistence.py — M4 持久化适配（Wave 1，Vocab MVP）。

职责：把**既有** StudentModel 通过现有 StudentRepository 接入 live loop，
替换 ProductLoop 中 `_Session.save()` 的 no-op。隔离测试产物，避免污染 data/users/。

设计约束（PO LOCKED）：
  * 仅复用 `student_model.repository.StudentRepository`（load/save），不新建第二模型、不新增字段。
  * 真实用户目录默认仍为 data/users/；演示/证据产物可指向隔离目录，避免污染。
"""
from __future__ import annotations

from typing import Optional

from student_model.models import StudentModel
from student_model.repository import StudentRepository


def load_or_init(repo: StudentRepository, user_id: str) -> StudentModel:
    """加载已有画像，缺失则创建一个空白 StudentModel（经 repository 落盘）。"""
    existing = repo.load(user_id)
    if existing is not None:
        return existing
    model = StudentModel(user_id=user_id)
    repo.save(model)
    return model


def save_session(repo: StudentRepository, model: StudentModel) -> None:
    """将既有 StudentModel 的当前状态落盘（替换 no-op）。"""
    repo.save(model)
