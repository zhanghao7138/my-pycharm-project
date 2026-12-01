"""各业务实体仓储：仅负责数据访问，不含业务规则。"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Goal, Memo, Project, Schedule, Task, TimeLog
from app.repositories.base import BaseRepository


class TaskRepository(BaseRepository[Task]):
    model = Task

    def list_recent(self, order_by: Optional[Any] = None, limit: Optional[int] = None) -> list[Task]:
        return super().list_recent(order_by=order_by or Task.updated_at.desc(), limit=limit)


class ScheduleRepository(BaseRepository[Schedule]):
    model = Schedule

    def list_recent(
        self, order_by: Optional[Any] = None, limit: Optional[int] = None
    ) -> list[Schedule]:
        return super().list_recent(
            order_by=order_by or (Schedule.date, Schedule.start_time), limit=limit
        )


class GoalRepository(BaseRepository[Goal]):
    model = Goal

    def list_recent(self, order_by: Optional[Any] = None, limit: Optional[int] = None) -> list[Goal]:
        return super().list_recent(order_by=order_by or Goal.id.asc(), limit=limit)


class MemoRepository(BaseRepository[Memo]):
    model = Memo

    def list_recent(self, order_by: Optional[Any] = None, limit: Optional[int] = None) -> list[Memo]:
        return super().list_recent(order_by=order_by or Memo.id.asc(), limit=limit)


class ProjectRepository(BaseRepository[Project]):
    model = Project

    def list_recent(self, order_by: Optional[Any] = None, limit: Optional[int] = None) -> list[Project]:
        return super().list_recent(order_by=order_by or Project.id.asc(), limit=limit)


class TimeLogRepository(BaseRepository[TimeLog]):
    model = TimeLog

    def list_recent(
        self, order_by: Optional[Any] = None, limit: Optional[int] = None
    ) -> list[TimeLog]:
        return super().list_recent(
            order_by=order_by or (TimeLog.log_date.desc(), TimeLog.id.desc()), limit=limit
        )


class KVRepository:
    """按 key 存取的单值资源（笔记 / 留言 / 设置）。

    单值资源不随时间删除，但每次更新会刷新 updated_at，
    保证「用户近期使用过」的内容始终可见。
    """

    def __init__(self, db: Session, model: type[Any]) -> None:
        self.db = db
        # Note / Message / Setting 三者都带 key 字段，但字段类型各异，统一按 Any 处理
        self.model: type[Any] = model

    def get(self, key: str) -> Any:
        stmt = select(self.model).where(self.model.key == key)
        return self.db.scalars(stmt).first()

    def get_content(self, key: str) -> str:
        row = self.get(key)
        return row.content if row else ""

    def upsert(self, key: str, field: str, value: str) -> Any:
        row = self.get(key)
        if row is None:
            row = self.model(key=key)
            setattr(row, field, value)
            self.db.add(row)
        else:
            setattr(row, field, value)
        self.db.flush()
        return row
