"""REST 控制器：解析请求 → 调用服务 → 序列化响应，不含业务逻辑。"""

from __future__ import annotations
from typing import Optional

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db_dep, protected
from app.schemas import (
    GoalCreate,
    GoalOut,
    GoalUpdate,
    MemoCreate,
    MemoOut,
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
from app.services import workbench_service as svc

router = APIRouter(prefix="/api", dependencies=protected)


# ---------- 初始化聚合 ----------
@router.get("/bootstrap", tags=["工作台"])
def bootstrap(db: Session = Depends(get_db_dep)):
    return svc.bootstrap(db)


@router.get("/notifications", tags=["工作台"])
def notifications(db: Session = Depends(get_db_dep)):
    """局部刷新通知：与 bootstrap 同源，避免前端改完数据后徽标还停留在旧值。"""
    return {"notifications": svc.get_notifications(db)}


@router.post("/reset", status_code=204, tags=["工作台"])
def reset_all(db: Session = Depends(get_db_dep)):
    """清空全部业务数据（危险操作）。

    双重防护：① ALLOW_RESET=true 才启用；② 连接串必须是测试库
    （SQLite 或名称含 test），正式库即使开了开关也会拒绝。
    """
    from fastapi import HTTPException

    from app.core.config import get_settings

    settings = get_settings()
    if not settings.allow_reset:
        raise HTTPException(
            status_code=403,
            detail="/api/reset 已禁用。如需启用，请设置环境变量 ALLOW_RESET=true 后重启服务。",
        )
    if not settings.is_test_database:
        raise HTTPException(
            status_code=403,
            detail="拒绝清空：当前连接的不是测试数据库，正式库永不执行 /api/reset。",
        )
    svc.reset_all(db)
    return Response(status_code=204)


# ---------- 任务 ----------
@router.get("/tasks", response_model=list[TaskOut], tags=["任务"])
def list_tasks(db: Session = Depends(get_db_dep)):
    return svc.list_tasks(db)


@router.post("/tasks", response_model=TaskOut, status_code=201, tags=["任务"])
def create_task(payload: TaskCreate, db: Session = Depends(get_db_dep)):
    return svc.create_task(db, payload)


@router.patch("/tasks/{task_id}", response_model=TaskOut, tags=["任务"])
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_task(db, task_id, payload)


@router.delete("/tasks/{task_id}", status_code=204, tags=["任务"])
def delete_task(task_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_task(db, task_id)
    return Response(status_code=204)


# ---------- 日程 ----------
@router.get("/schedules", response_model=list[ScheduleOut], tags=["日程"])
def list_schedules(db: Session = Depends(get_db_dep)):
    return svc.list_schedules(db)


@router.post("/schedules", response_model=ScheduleOut, status_code=201, tags=["日程"])
def create_schedule(payload: ScheduleCreate, db: Session = Depends(get_db_dep)):
    return svc.create_schedule(db, payload)


@router.patch("/schedules/{sched_id}", response_model=ScheduleOut, tags=["日程"])
def update_schedule(sched_id: int, payload: ScheduleUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_schedule(db, sched_id, payload)


@router.delete("/schedules/{sched_id}", status_code=204, tags=["日程"])
def delete_schedule(sched_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_schedule(db, sched_id)
    return Response(status_code=204)


# ---------- 目标 ----------
@router.get("/goals", response_model=list[GoalOut], tags=["目标"])
def list_goals(db: Session = Depends(get_db_dep)):
    return svc.list_goals(db)


@router.post("/goals", response_model=GoalOut, status_code=201, tags=["目标"])
def create_goal(payload: GoalCreate, db: Session = Depends(get_db_dep)):
    return svc.create_goal(db, payload)


@router.patch("/goals/{goal_id}", response_model=GoalOut, tags=["目标"])
def update_goal(goal_id: int, payload: GoalUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_goal(db, goal_id, payload)


@router.delete("/goals/{goal_id}", status_code=204, tags=["目标"])
def delete_goal(goal_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_goal(db, goal_id)
    return Response(status_code=204)


# ---------- 备忘 ----------
@router.get("/memos", response_model=list[MemoOut], tags=["备忘"])
def list_memos(db: Session = Depends(get_db_dep)):
    return svc.list_memos(db)


@router.post("/memos", response_model=MemoOut, status_code=201, tags=["备忘"])
def create_memo(payload: MemoCreate, db: Session = Depends(get_db_dep)):
    return svc.create_memo(db, payload)


@router.patch("/memos/{memo_id}", response_model=MemoOut, tags=["备忘"])
def update_memo(memo_id: int, payload: MemoUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_memo(db, memo_id, payload)


@router.delete("/memos/{memo_id}", status_code=204, tags=["备忘"])
def delete_memo(memo_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_memo(db, memo_id)
    return Response(status_code=204)


# ---------- 项目 ----------
@router.get("/projects", response_model=list[ProjectOut], tags=["项目"])
def list_projects(db: Session = Depends(get_db_dep)):
    return svc.list_projects(db)


@router.post("/projects", response_model=ProjectOut, status_code=201, tags=["项目"])
def create_project(payload: ProjectCreate, db: Session = Depends(get_db_dep)):
    return svc.create_project(db, payload)


@router.patch("/projects/{project_id}", response_model=ProjectOut, tags=["项目"])
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_project(db, project_id, payload)


@router.delete("/projects/{project_id}", status_code=204, tags=["项目"])
def delete_project(project_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_project(db, project_id)
    return Response(status_code=204)


# ---------- 工时记录 ----------
@router.get("/time-logs", response_model=list[TimeLogOut], tags=["工时"])
def list_time_logs(db: Session = Depends(get_db_dep)):
    return svc.list_time_logs(db)


@router.post("/time-logs", response_model=TimeLogOut, status_code=201, tags=["工时"])
def create_time_log(payload: TimeLogCreate, db: Session = Depends(get_db_dep)):
    return svc.create_time_log(db, payload)


@router.patch("/time-logs/{log_id}", response_model=TimeLogOut, tags=["工时"])
def update_time_log(log_id: int, payload: TimeLogUpdate, db: Session = Depends(get_db_dep)):
    return svc.update_time_log(db, log_id, payload)


@router.delete("/time-logs/{log_id}", status_code=204, tags=["工时"])
def delete_time_log(log_id: int, db: Session = Depends(get_db_dep)):
    svc.delete_time_log(db, log_id)
    return Response(status_code=204)


# ---------- 统计（真实数据） ----------
@router.get("/stats/trend", tags=["统计"])
def trend(
    days: int = Query(default=7, ge=1, le=30),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db_dep),
):
    """任务趋势：支持近 N 天或显式 start_date/end_date，全部来自任务表真实时间。"""
    return svc.get_trend(db, days, start_date, end_date)


@router.get("/stats/time-allocation", tags=["统计"])
def time_allocation(
    period: str = Query(default="week", pattern="^(week|month)$"),
    db: Session = Depends(get_db_dep),
):
    """时间分配：来自用户真实录入的工时记录，无写死百分比。"""
    return svc.get_time_allocation(db, period)


# ---------- 笔记 / 留言 / 设置 ----------
@router.get("/note", tags=["笔记"])
def get_note(key: str = Query(default="main"), db: Session = Depends(get_db_dep)):
    return {"key": key, "content": svc.get_note(db, key)}


@router.put("/note", tags=["笔记"])
def save_note(payload: NoteUpdate, key: str = Query(default="main"), db: Session = Depends(get_db_dep)):
    return {"key": key, "content": svc.save_note(db, payload, key)}


@router.get("/message", tags=["留言"])
def get_message(key: str = Query(default="main"), db: Session = Depends(get_db_dep)):
    return {"key": key, "content": svc.get_message(db, key)}


@router.put("/message", tags=["留言"])
def save_message(payload: MessageUpdate, key: str = Query(default="main"), db: Session = Depends(get_db_dep)):
    return {"key": key, "content": svc.save_message(db, payload, key)}


@router.put("/setting/{key}", tags=["设置"])
def save_setting(key: str, payload: SettingUpdate, db: Session = Depends(get_db_dep)):
    """保存设置项，如用户名。前端从 /bootstrap 读取当前值。"""
    return {"key": key, "value": svc.save_setting(db, key, payload)}
