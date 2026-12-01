"""工作台服务：任务 / 日程 / 目标 / 备忘 / 项目 / 笔记 / 留言 / 设置的业务编排。"""

from __future__ import annotations
from typing import Optional

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Goal, Memo, Message, Note, Project, Schedule, Setting, Task, TimeLog
from app.repositories.items import (
    GoalRepository,
    KVRepository,
    MemoRepository,
    ProjectRepository,
    ScheduleRepository,
    TaskRepository,
    TimeLogRepository,
)
from app.schemas import (
    GoalCreate,
    GoalOut,
    GoalUpdate,
    MemoCreate,
    MemoUpdate,
    MessageUpdate,
    NoteUpdate,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    ScheduleCreate,
    ScheduleOut,
    ScheduleUpdate,
    SettingUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    TimeLogCreate,
    TimeLogOut,
    TimeLogUpdate,
)

# 时间分配图的固定类别与配色，前后端保持一致
TIME_CATEGORIES = [
    ("项目工作", "#3b82f6"),
    ("资料整理", "#22c55e"),
    ("协作沟通", "#f59e0b"),
    ("学习提升", "#ef4444"),
    ("日常事务", "#a855f7"),
]


def _apply(obj, data) -> None:
    """把 DTO 中显式提供的字段写入实体（排除未设置字段）。"""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)


# ---------- 任务 ----------
def list_tasks(db: Session) -> list[Task]:
    return TaskRepository(db).list_recent()


def create_task(db: Session, data: TaskCreate) -> Task:
    repo = TaskRepository(db)
    task = repo.add(Task(name=data.name, tag=data.tag, status=data.status))
    repo.save()
    return task


def update_task(db: Session, task_id: int, data: TaskUpdate) -> Task:
    repo = TaskRepository(db)
    task = repo.get(task_id)
    if not task:
        raise NotFoundError(f"任务 {task_id} 不存在")
    _apply(task, data)
    repo.save()
    return task


def delete_task(db: Session, task_id: int) -> None:
    repo = TaskRepository(db)
    task = repo.get(task_id)
    if not task:
        raise NotFoundError(f"任务 {task_id} 不存在")
    repo.delete(task)
    repo.save()


# ---------- 日程 ----------
def list_schedules(db: Session) -> list[Schedule]:
    return ScheduleRepository(db).list_recent()


def create_schedule(db: Session, data: ScheduleCreate) -> Schedule:
    repo = ScheduleRepository(db)
    sched = repo.add(Schedule(**data.model_dump()))
    repo.save()
    return sched


def update_schedule(db: Session, sched_id: int, data: ScheduleUpdate) -> Schedule:
    repo = ScheduleRepository(db)
    sched = repo.get(sched_id)
    if not sched:
        raise NotFoundError(f"日程 {sched_id} 不存在")
    _apply(sched, data)
    repo.save()
    return sched


def delete_schedule(db: Session, sched_id: int) -> None:
    repo = ScheduleRepository(db)
    sched = repo.get(sched_id)
    if not sched:
        raise NotFoundError(f"日程 {sched_id} 不存在")
    repo.delete(sched)
    repo.save()


# ---------- 目标 ----------
def list_goals(db: Session) -> list[Goal]:
    return GoalRepository(db).list_recent()


def create_goal(db: Session, data: GoalCreate) -> Goal:
    repo = GoalRepository(db)
    goal = repo.add(Goal(name=data.name, pct=data.pct))
    repo.save()
    return goal


def update_goal(db: Session, goal_id: int, data: GoalUpdate) -> Goal:
    repo = GoalRepository(db)
    goal = repo.get(goal_id)
    if not goal:
        raise NotFoundError(f"目标 {goal_id} 不存在")
    _apply(goal, data)
    repo.save()
    return goal


def delete_goal(db: Session, goal_id: int) -> None:
    repo = GoalRepository(db)
    goal = repo.get(goal_id)
    if not goal:
        raise NotFoundError(f"目标 {goal_id} 不存在")
    repo.delete(goal)
    repo.save()


# ---------- 备忘 ----------
def list_memos(db: Session) -> list[Memo]:
    return MemoRepository(db).list_recent()


def create_memo(db: Session, data: MemoCreate) -> Memo:
    repo = MemoRepository(db)
    memo = repo.add(Memo(name=data.name, done=int(data.done)))
    repo.save()
    return memo


def update_memo(db: Session, memo_id: int, data: MemoUpdate) -> Memo:
    repo = MemoRepository(db)
    memo = repo.get(memo_id)
    if not memo:
        raise NotFoundError(f"备忘 {memo_id} 不存在")
    payload = data.model_dump(exclude_unset=True)
    if "done" in payload:
        payload["done"] = int(payload["done"])
    for field, value in payload.items():
        setattr(memo, field, value)
    repo.save()
    return memo


def delete_memo(db: Session, memo_id: int) -> None:
    repo = MemoRepository(db)
    memo = repo.get(memo_id)
    if not memo:
        raise NotFoundError(f"备忘 {memo_id} 不存在")
    repo.delete(memo)
    repo.save()


# ---------- 项目 ----------
def list_projects(db: Session) -> list[Project]:
    return ProjectRepository(db).list_recent()


def create_project(db: Session, data: ProjectCreate) -> Project:
    repo = ProjectRepository(db)
    project = repo.add(Project(**data.model_dump()))
    repo.save()
    return project


def update_project(db: Session, project_id: int, data: ProjectUpdate) -> Project:
    repo = ProjectRepository(db)
    project = repo.get(project_id)
    if not project:
        raise NotFoundError(f"项目 {project_id} 不存在")
    _apply(project, data)
    repo.save()
    return project


def delete_project(db: Session, project_id: int) -> None:
    repo = ProjectRepository(db)
    project = repo.get(project_id)
    if not project:
        raise NotFoundError(f"项目 {project_id} 不存在")
    repo.delete(project)
    repo.save()


# ---------- 工时记录（时间分配图真实数据源）----------
def list_time_logs(db: Session) -> list[TimeLog]:
    return TimeLogRepository(db).list_recent()


def create_time_log(db: Session, data: TimeLogCreate) -> TimeLog:
    repo = TimeLogRepository(db)
    row = repo.add(TimeLog(**data.model_dump()))
    repo.save()
    return row


def update_time_log(db: Session, log_id: int, data: TimeLogUpdate) -> TimeLog:
    repo = TimeLogRepository(db)
    row = repo.get(log_id)
    if not row:
        raise NotFoundError(f"工时记录 {log_id} 不存在")
    _apply(row, data)
    repo.save()
    return row


def delete_time_log(db: Session, log_id: int) -> None:
    repo = TimeLogRepository(db)
    row = repo.get(log_id)
    if not row:
        raise NotFoundError(f"工时记录 {log_id} 不存在")
    repo.delete(row)
    repo.save()


# ---------- 统计：全部来自数据库真实记录，无任何写死数值 ----------
_WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _local_date(value: datetime) -> date:
    """库里存的是 naive UTC，转成服务器本地日历日后再分桶。"""
    return value.replace(tzinfo=timezone.utc).astimezone().date()


def get_trend(
    db: Session,
    days: int = 7,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    """按日期区间统计任务趋势。

    added：按 created_at 统计当天新增任务；
    done ：按 updated_at 统计当天完成的任务（状态切到 done 时会刷新该时间）；
    rate ：当天完成数 / 当天新增数，当天无新增则记为 0。

    不传 start_date/end_date 时保持旧的「近 N 天」行为；
    传了显式区间则以区间为准（用于首页日期筛选按钮）。
    """
    today = date.today()
    if start_date and end_date:
        start, end = start_date, end_date
    elif start_date:
        start, end = start_date, today
    elif end_date:
        end, start = end_date, end_date - timedelta(days=days - 1)
    else:
        end = today
        start = end - timedelta(days=days - 1)
    if end < start:
        start, end = end, start
    span = (end - start).days + 1
    if span > 120:  # 防止异常参数生成过多分桶
        start = end - timedelta(days=119)
        span = 120

    tasks = list_tasks(db)
    buckets = {start + timedelta(days=i): {"added": 0, "done": 0} for i in range(span)}

    for task in tasks:
        created = _local_date(task.created_at)
        if created in buckets:
            buckets[created]["added"] += 1
        if task.status == "done":
            done_day = _local_date(task.updated_at)
            if done_day in buckets:
                buckets[done_day]["done"] += 1

    data = []
    for day in sorted(buckets):
        added = buckets[day]["added"]
        done = buckets[day]["done"]
        data.append({
            "date": day.isoformat(),
            "label": f"{day.month:02d}/{day.day:02d}",
            "weekday": _WEEKDAYS[day.weekday()],
            "added": added,
            "done": done,
            "rate": round(done / added * 100) if added else 0,
        })

    return {
        "days": span,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "data": data,
        "total_added": sum(d["added"] for d in data),
        "total_done": sum(d["done"] for d in data),
    }


def get_time_allocation(db: Session, period: str = "week") -> dict:
    """按用户真实录入的工时统计本周/本月时间分配。"""
    today = date.today()
    if period == "month":
        start = today.replace(day=1)
    else:
        period = "week"
        start = today - timedelta(days=today.weekday())

    logs = [row for row in list_time_logs(db) if start <= row.log_date <= today]
    hours = {category: 0.0 for category, _ in TIME_CATEGORIES}
    for row in logs:
        if row.category in hours:
            hours[row.category] += float(row.hours)

    total = round(sum(hours.values()), 2)
    items = [
        {
            "category": category,
            "color": color,
            "hours": round(hours[category], 2),
            "percent": round(hours[category] / total * 100, 1) if total else 0.0,
        }
        for category, color in TIME_CATEGORIES
    ]
    return {
        "period": period,
        "start_date": start.isoformat(),
        "end_date": today.isoformat(),
        "total_hours": total,
        "record_count": len(logs),
        "has_data": total > 0,
        "items": items,
    }


# ---------- 单值资源 ----------
def get_note(db: Session, key: str = "main") -> str:
    return KVRepository(db, Note).get_content(key)


def save_note(db: Session, data: NoteUpdate, key: str = "main") -> str:
    repo = KVRepository(db, Note)
    repo.upsert(key, "content", data.content)
    db.commit()
    return data.content


def get_message(db: Session, key: str = "main") -> str:
    return KVRepository(db, Message).get_content(key)


def save_message(db: Session, data: MessageUpdate, key: str = "main") -> str:
    repo = KVRepository(db, Message)
    repo.upsert(key, "content", data.content)
    db.commit()
    return data.content


def get_setting(db: Session, key: str) -> str:
    row = KVRepository(db, Setting).get(key)
    return row.value if row else ""


def save_setting(db: Session, key: str, data: SettingUpdate) -> str:
    repo = KVRepository(db, Setting)
    repo.upsert(key, "value", data.value)
    db.commit()
    return data.value


def build_notifications(tasks, schedules, goals, projects) -> list[dict]:
    """基于当前真实业务数据生成通知；已完成项目不再提醒截止/逾期。"""
    today = date.today()
    notifications: list[dict] = []

    todo_count = sum(1 for t in tasks if t.status == "todo")
    if todo_count:
        notifications.append({
            "id": "todo", "level": "info", "view": "tasks",
            "title": f"你有 {todo_count} 个待办任务",
            "desc": "点击前往任务管理处理",
        })

    today_schedules = [s for s in schedules if s.date == today]
    if today_schedules:
        first = today_schedules[0]
        notifications.append({
            "id": "schedule", "level": "info", "view": "schedule",
            "title": f"今天有 {len(today_schedules)} 个日程安排",
            "desc": f"最近：{first.start_time} {first.title}",
        })

    for p in projects:
        # 进度 100% 的项目已经完成，不再提醒截止或逾期
        if p.pct >= 100 or not p.deadline:
            continue
        if p.deadline < today:
            days = (today - p.deadline).days
            notifications.append({
                "id": f"project_overdue_{p.id}", "level": "error", "view": "projects",
                "title": f"项目「{p.name}」已逾期 {days} 天",
                "desc": f"截止日期 {p.deadline.isoformat()}，点击更新进度",
            })
        elif p.deadline == today:
            notifications.append({
                "id": f"project_due_{p.id}", "level": "warn", "view": "projects",
                "title": f"项目「{p.name}」今天截止",
                "desc": "点击前往更新进度",
            })

    low_goals = [g for g in goals if g.pct < 50]
    if low_goals:
        notifications.append({
            "id": "goal", "level": "warn", "view": "plan",
            "title": f"有 {len(low_goals)} 个目标进度低于 50%",
            "desc": "点击前往工作计划查看",
        })

    return notifications


def get_notifications(db: Session) -> list[dict]:
    """供前端局部刷新通知使用，与 bootstrap 里的通知完全同源。"""
    return build_notifications(
        list_tasks(db), list_schedules(db), list_goals(db), list_projects(db)
    )


# ---------- 聚合：一次性拉取工作台全部数据 ----------
def bootstrap(db: Session) -> dict:
    """首页初始化：一次请求返回所有模块数据 + 统计，减少往返。"""
    tasks = list_tasks(db)
    schedules = list_schedules(db)
    goals = list_goals(db)
    memos = list_memos(db)
    projects = list_projects(db)

    counts = {"todo": 0, "doing": 0, "done": 0}
    for t in tasks:
        if t.status in counts:
            counts[t.status] += 1

    avg = round(sum(g.pct for g in goals) / len(goals)) if goals else 0

    notifications = build_notifications(tasks, schedules, goals, projects)

    return {
        "tasks": [TaskOut.model_validate(t).model_dump(mode="json") for t in tasks],
        "schedules": [ScheduleOut.model_validate(s).model_dump(mode="json") for s in schedules],
        "goals": [GoalOut.model_validate(g).model_dump(mode="json") for g in goals],
        "memos": [
            {"id": m.id, "name": m.name, "done": bool(m.done)} for m in memos
        ],
        "projects": [ProjectOut.model_validate(p).model_dump(mode="json") for p in projects],
        "time_logs": [TimeLogOut.model_validate(t).model_dump(mode="json") for t in list_time_logs(db)],
        "note": get_note(db),
        "message": get_message(db),
        "username": get_setting(db, "username") or "小元",
        "avatar": get_setting(db, "avatar") or "",
        "notifications": notifications,
        "stats": {
            "todo": counts["todo"],
            "doing": counts["doing"],
            "done": counts["done"],
            "schedules": len(schedules),
            "goals": len(goals),
            "goal_rate": avg,
        },
    }


def reset_all(db: Session) -> None:
    """清空全部业务数据（运维/前端"清空全部数据"按钮），保留表结构。"""
    for model in (Task, Schedule, Goal, Memo, Project, TimeLog, Note, Message, Setting):
        db.execute(delete(model))
    db.commit()
