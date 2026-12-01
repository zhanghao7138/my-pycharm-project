"""端到端冒烟测试：覆盖各模块 CRUD、bootstrap、15 天保留过滤、健康检查。

安全约束：只允许连接测试环境；本地 ORM 也强制读 .env.test，绝不碰正式库。

推荐用法：
    python run_test_server.py             # 8001 + 独立 SQLite 测试库
    python smoke_test.py http://127.0.0.1:8001
"""

import os
import sys
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
# SQLite 相对路径基于当前工作目录，必须切到 backend 才能和测试服务指向同一个库
os.chdir(BACKEND_DIR)
# 必须在导入任何 app.* 之前设置，确保本地 SessionLocal 也连测试库
os.environ.setdefault("WORKBENCH_ENV_FILE", str(BACKEND_DIR / ".env.test"))

import httpx

from app.core.config import get_settings

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"
c = httpx.Client(base_url=BASE, timeout=10)

# 目标服务必须是测试环境且允许 reset，否则直接拒绝，连 POST 都不发
_health = c.get("/health").json()
if _health.get("environment") != "test" or not _health.get("reset_enabled"):
    raise SystemExit(
        f"拒绝执行冒烟测试：目标 {BASE} 不是可清空的测试环境（health={_health}）。"
    )

# 本地 ORM 连接也必须是测试库，避免后面直接改库/清理的步骤误伤正式数据
if not get_settings().is_test_database:
    raise SystemExit("拒绝执行冒烟测试：本地数据库不是测试库。")


def check(label, cond, extra=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {label}" + (f"  {extra}" if extra else ""))
    if not cond:
        raise AssertionError(label)


# 1. 健康 / 就绪
check("health", c.get("/health").json().get("status") == "ok")
check("ready", c.get("/ready").json().get("status") == "ready")

# 2. 清空初始数据
r = c.post("/api/reset")
check("reset", r.status_code == 204)

# 3. 任务 CRUD
r = c.post("/api/tasks", json={"name": "测试任务A", "tag": "工作", "status": "todo"})
check("task create", r.status_code == 201, r.text[:120])
tid = r.json()["id"]
r = c.patch(f"/api/tasks/{tid}", json={"status": "done"})
check("task patch status", r.json()["status"] == "done")
check("task list", len(c.get("/api/tasks").json()) == 1)
check("param validation rejects bad tag", c.post("/api/tasks", json={"name": "x", "tag": "非法"}).status_code == 400)

# 4. 日程 CRUD
r = c.post("/api/schedules", json={"date": "2026-11-23", "start_time": "09:00", "end_time": "10:00", "title": "晨会", "color": "#3b82f6"})
check("schedule create", r.status_code == 201, r.text[:120])
sid = r.json()["id"]
check("schedule list", len(c.get("/api/schedules").json()) == 1)
check("schedule bad time rejected", c.post("/api/schedules", json={"date": "2026-11-23", "start_time": "99:99", "end_time": "10:00", "title": "x"}).status_code == 400)

# 5. 目标 / 备忘 / 项目
gid = c.post("/api/goals", json={"name": "目标A", "pct": 30}).json()["id"]
check("goal patch", c.patch(f"/api/goals/{gid}", json={"pct": 80}).json()["pct"] == 80)
mid = c.post("/api/memos", json={"name": "备忘A", "done": False}).json()["id"]
check("memo patch", c.patch(f"/api/memos/{mid}", json={"done": True}).json()["done"] is True)
pid = c.post("/api/projects", json={"name": "项目A", "pct": 10, "owner": "我", "deadline": "2026-12-01"}).json()["id"]
check("project patch", c.patch(f"/api/projects/{pid}", json={"pct": 55}).json()["pct"] == 55)

# 6. 单值资源
check("note put/get", c.put("/api/note", json={"content": "今日笔记内容"}).status_code == 200 and c.get("/api/note").json()["content"] == "今日笔记内容")
check("message put/get", c.put("/api/message", json={"content": "留言内容"}).json()["content"] == "留言内容")
check("setting put", c.put("/api/setting/username", json={"value": "测试用户"}).status_code == 200)

# 6.5 工时记录与两张真实统计图表
r = c.post("/api/time-logs", json={"log_date": date.today().isoformat(), "category": "项目工作", "hours": 2.5, "note": "smoke"})
check("time log create", r.status_code == 201, r.text[:120])
tlid = r.json()["id"]
alloc = c.get("/api/stats/time-allocation?period=week").json()
check("time allocation from real logs", alloc["has_data"] and alloc["total_hours"] >= 2.5, str(alloc))
trend = c.get("/api/stats/trend?days=7").json()
check("trend from real tasks", trend["total_added"] >= 1 and len(trend["data"]) == 7, str(trend))
today_key = date.today().isoformat()
trend_today = c.get("/api/stats/trend", params={"start_date": today_key, "end_date": today_key}).json()
check(
    "trend explicit date range",
    trend_today["days"] == 1 and trend_today["start_date"] == today_key
    and trend_today["end_date"] == today_key and trend_today["total_added"] >= 1,
    str(trend_today),
)
check("time log bad category rejected", c.post("/api/time-logs", json={"log_date": date.today().isoformat(), "category": "瞎写", "hours": 1}).status_code == 400)

# 7. bootstrap 聚合
boot = c.get("/api/bootstrap").json()
check("bootstrap tasks", len(boot["tasks"]) == 1)
check("bootstrap stats", boot["stats"]["done"] == 1 and boot["stats"]["todo"] == 0)
check("bootstrap username", boot["username"] == "测试用户")
check("bootstrap note", boot["note"] == "今日笔记内容")

# 8. 15 天保留过滤：把某条记录的 updated_at 改成 16 天前，应从列表消失
from datetime import timedelta

from app.core.database import SessionLocal
from app.models import Task as TaskModel
from app.models.entities import utcnow

with SessionLocal() as db:
    task = db.get(TaskModel, tid)
    task.updated_at = utcnow() - timedelta(days=16)
    db.commit()
check("15-day filter hides stale task", len(c.get("/api/tasks").json()) == 0)

# 9. 清理任务：直接调用 purge_expired，确认物理删除
from app.cleanup import purge_expired

with SessionLocal() as db:
    deleted = purge_expired(db)
check("cleanup physically deletes stale", deleted.get("wb_tasks", 0) >= 1, str(deleted))

# 10. 删除剩余数据
check("delete remaining", all([
    c.delete(f"/api/schedules/{sid}").status_code == 204,
    c.delete(f"/api/goals/{gid}").status_code == 204,
    c.delete(f"/api/memos/{mid}").status_code == 204,
    c.delete(f"/api/projects/{pid}").status_code == 204,
    c.delete(f"/api/time-logs/{tlid}").status_code == 204,
]))
check("404 on missing", c.delete(f"/api/tasks/{tid}").status_code == 404)

print("\nALL SMOKE TESTS PASSED ✅")
