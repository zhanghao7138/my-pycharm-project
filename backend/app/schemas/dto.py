"""DTO 定义。所有输入在边界处校验；响应模型统一带 id 与时间戳。"""

from __future__ import annotations
from typing import Optional

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_TAGS = {"工作", "沟通", "计划", "会议", "资料", "项目", "复盘"}
ALLOWED_STATUS = {"todo", "doing", "done"}
ALLOWED_TIME_CATEGORIES = {"项目工作", "资料整理", "协作沟通", "学习提升", "日常事务"}
COLORS = {"#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#06b6d4"}


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- 任务 ----------
class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tag: str = "工作"
    status: str = "todo"

    @field_validator("tag")
    @classmethod
    def _tag(cls, v: str) -> str:
        if v not in ALLOWED_TAGS:
            raise ValueError(f"tag 必须是 {sorted(ALLOWED_TAGS)} 之一")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        if v not in ALLOWED_STATUS:
            raise ValueError(f"status 必须是 {sorted(ALLOWED_STATUS)} 之一")
        return v


class TaskUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    tag: Optional[str] = None
    status: Optional[str] = None

    @field_validator("tag")
    @classmethod
    def _tag(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_TAGS:
            raise ValueError("非法 tag")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_STATUS:
            raise ValueError("非法 status")
        return v


class TaskOut(_Out):
    id: int
    name: str
    tag: str
    status: str
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- 日程 ----------
class ScheduleCreate(BaseModel):
    date: dt.date
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    title: str = Field(min_length=1, max_length=200)
    color: str = "#3b82f6"

    @field_validator("color")
    @classmethod
    def _color(cls, v: str) -> str:
        if v not in COLORS:
            raise ValueError("非法 color")
        return v


class ScheduleUpdate(BaseModel):
    date: Optional[dt.date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    color: Optional[str] = None


class ScheduleOut(_Out):
    id: int
    date: dt.date
    start_time: str
    end_time: str
    title: str
    color: str
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- 目标 ----------
class GoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pct: int = Field(default=0, ge=0, le=100)


class GoalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    pct: Optional[int] = Field(default=None, ge=0, le=100)


class GoalOut(_Out):
    id: int
    name: str
    pct: int
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- 备忘 ----------
class MemoCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    done: bool = False


class MemoUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    done: Optional[bool] = None


class MemoOut(_Out):
    id: int
    name: str
    done: bool

    @field_validator("done", mode="before")
    @classmethod
    def _bool(cls, v):
        return bool(v)


# ---------- 项目 ----------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pct: int = Field(default=0, ge=0, le=100)
    owner: str = Field(default="我", max_length=50)
    deadline: Optional[dt.date] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    pct: Optional[int] = Field(default=None, ge=0, le=100)
    owner: Optional[str] = Field(default=None, max_length=50)
    deadline: Optional[dt.date] = None


class ProjectOut(_Out):
    id: int
    name: str
    pct: int
    owner: str
    deadline: Optional[dt.date]
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- 工时记录（时间分配图真实数据源）----------
class TimeLogCreate(BaseModel):
    log_date: dt.date
    category: str
    hours: float = Field(gt=0, le=24)
    note: str = Field(default="", max_length=200)

    @field_validator("category")
    @classmethod
    def _category(cls, v: str) -> str:
        if v not in ALLOWED_TIME_CATEGORIES:
            raise ValueError(f"category 必须是 {sorted(ALLOWED_TIME_CATEGORIES)} 之一")
        return v


class TimeLogUpdate(BaseModel):
    log_date: Optional[dt.date] = None
    category: Optional[str] = None
    hours: Optional[float] = Field(default=None, gt=0, le=24)
    note: Optional[str] = Field(default=None, max_length=200)

    @field_validator("category")
    @classmethod
    def _category(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_TIME_CATEGORIES:
            raise ValueError("非法 category")
        return v


class TimeLogOut(_Out):
    id: int
    log_date: dt.date
    category: str
    hours: float
    note: str
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------- 笔记 / 留言 / 设置（按 key upsert 的单值资源）----------
class NoteUpdate(BaseModel):
    content: str = Field(default="", max_length=20000)


class NoteOut(_Out):
    key: str
    content: str
    updated_at: dt.datetime


class MessageUpdate(BaseModel):
    content: str = Field(default="", max_length=20000)


class MessageOut(_Out):
    key: str
    content: str
    updated_at: dt.datetime


class SettingUpdate(BaseModel):
    # 头像以 data URL(base64) 存储，压缩后约几十 KB，放宽上限以容纳
    value: str = Field(default="", max_length=500000)


class SettingOut(_Out):
    key: str
    value: str
    updated_at: dt.datetime
