"""通用仓储基类：封装会话与 15 天保留时间窗。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Generic, TypeVar, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import _Base, utcnow

# T 必须绑定带 updated_at 的审计基类，否则类型检查器无法识别 model.updated_at
T = TypeVar("T", bound=_Base)


def retention_cutoff() -> datetime:
    """返回保留窗口起点：当前时间往前 RETENTION_DAYS 天。"""
    return utcnow() - timedelta(days=get_settings().retention_days)


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_recent(self, order_by: Optional[Any] = None, limit: Optional[int] = None) -> list[T]:
        """查询保留窗口内的记录。"""
        stmt = select(self.model).where(self.model.updated_at >= retention_cutoff())
        if order_by is not None:
            cols = order_by if isinstance(order_by, (tuple, list)) else (order_by,)
            stmt = stmt.order_by(*cols)
        if limit:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def get(self, item_id: int) -> Optional[T]:
        return self.db.get(self.model, item_id)

    def add(self, entity: T) -> T:
        self.db.add(entity)
        self.db.flush()
        return entity

    def delete(self, entity: T) -> None:
        self.db.delete(entity)
        self.db.flush()

    def save(self) -> None:
        self.db.commit()
