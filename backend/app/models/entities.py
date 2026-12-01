"""业务实体定义。所有实体统一携带 created_at / updated_at，
用于「最近 15 天」的查询过滤与过期数据清理。"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Date, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    """返回 naive UTC 时间，兼容 MySQL / PostgreSQL / SQLite 三种驱动。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class _Base(Base):
    """抽象基类：主键 + 审计时间戳。"""

    __abstract__ = True

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=utcnow, onupdate=utcnow
    )


class Task(_Base):
    __tablename__ = "wb_tasks"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    tag: Mapped[str] = mapped_column(String(20), nullable=False, default="工作")
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="todo")


class Schedule(_Base):
    __tablename__ = "wb_schedules"

    date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#3b82f6")


class Goal(_Base):
    __tablename__ = "wb_goals"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Memo(_Base):
    __tablename__ = "wb_memos"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Project(_Base):
    __tablename__ = "wb_projects"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    owner: Mapped[str] = mapped_column(String(50), nullable=False, default="我")
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class Note(_Base):
    __tablename__ = "wb_notes"

    key: Mapped[str] = mapped_column(String(50), nullable=False, default="main", unique=True)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Message(_Base):
    __tablename__ = "wb_messages"

    key: Mapped[str] = mapped_column(String(50), nullable=False, default="main", unique=True)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Setting(_Base):
    __tablename__ = "wb_settings"

    key: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")


class TimeLog(_Base):
    """真实工时记录：时间分配图的唯一数据来源，不再使用写死的百分比。"""

    __tablename__ = "wb_time_logs"

    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    hours: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
