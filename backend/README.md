# 个人日常工作台 · 后端服务

Python + FastAPI + SQLAlchemy 实现的前后端分离后端，为前端 `frontend/index.html` 提供 REST API。
所有业务数据落在数据库（PostgreSQL / MySQL / SQLite 可选），**默认保留 15 天**，过期数据由后台任务自动清理。

## 目录结构（三层架构）

```
backend/
├── app/
│   ├── main.py                 # 应用入口：中间件 / 异常处理 / 生命周期 / 静态托管
│   ├── cleanup.py              # 15 天过期数据清理后台任务
│   ├── core/                   # 基础设施：config / database / errors / logging
│   ├── models/                 # ORM 实体（8 类业务表）
│   ├── schemas/                # Pydantic 请求/响应校验
│   ├── repositories/           # 仓储层：数据访问 + 15 天过滤
│   ├── services/               # 服务层：业务逻辑编排
│   └── api/                    # 控制器：路由 / 鉴权 / 依赖
├── alembic/                    # 数据库迁移
├── .env.example                # 配置模板（复制为 .env）
└── requirements.txt
```

## 快速启动

### 1. 安装依赖
```bash
python -m pip install -r requirements.txt
```

### 2. 配置数据库
```bash
cp .env.example .env
# 编辑 .env，设置 DATABASE_URL
```

三种数据库连接串示例：
```ini
# PostgreSQL（推荐）
DATABASE_URL=postgresql+psycopg://workbench:workbench@localhost:5432/workbench
# MySQL
DATABASE_URL=mysql+pymysql://workbench:workbench@localhost:3306/workbench?charset=utf8mb4
# SQLite（本地快速验证，无需数据库服务）
DATABASE_URL=sqlite:///./workbench.db
```

> 生产环境请务必设置 `API_KEY` 开启鉴权，并把 `CORS_ORIGINS` 改为你的前端域名。

### 3. 初始化表结构
```bash
alembic revision --autogenerate -m "init"   # 首次生成迁移（仅一次）
alembic upgrade head
```
> 应用启动时也会自动 `create_all`，两种方式任选其一；生产推荐用 alembic 迁移。

### 4. 启动服务
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
浏览器打开 `http://localhost:8000` 即可看到前端页面（后端已托管）。

## API 一览

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/bootstrap` | 一次性拉取全部数据 + 统计 |
| GET | `/api/notifications` | 局部刷新通知（与 bootstrap 同源，已完成项目不再提醒截止/逾期） |
| POST | `/api/reset` | 清空全部数据（**仅测试库可用**：需 `ALLOW_RESET=true` 且连接串为 SQLite 或含 `test`） |
| GET/POST | `/api/tasks` | 任务列表 / 新建 |
| PATCH/DELETE | `/api/tasks/{id}` | 修改状态 / 删除 |
| GET/POST | `/api/schedules` | 日程列表 / 新建 |
| PATCH/DELETE | `/api/schedules/{id}` | 修改 / 删除 |
| GET/POST | `/api/goals` | 目标列表 / 新建 |
| PATCH/DELETE | `/api/goals/{id}` | 改进度 / 删除 |
| GET/POST | `/api/memos` | 备忘列表 / 新建 |
| PATCH/DELETE | `/api/memos/{id}` | 改状态 / 删除 |
| GET/POST | `/api/projects` | 项目列表 / 新建 |
| PATCH/DELETE | `/api/projects/{id}` | 改进度 / 删除 |
| GET/POST | `/api/time-logs` | 工时记录列表 / 新增（时间分配图真实数据源） |
| PATCH/DELETE | `/api/time-logs/{id}` | 修改 / 删除工时记录 |
| GET | `/api/stats/trend?days=7` | 近 N 天任务趋势（真实创建/完成时间） |
| GET | `/api/stats/trend?start_date=&end_date=` | 指定日期区间的真实任务趋势（首页日期按钮使用） |
| GET | `/api/stats/time-allocation?period=week` | 本周/本月真实工时分配 |
| GET/PUT | `/api/note?key=main` | 读取 / 保存笔记 |
| GET/PUT | `/api/message?key=main` | 读取 / 保存留言 |
| PUT | `/api/setting/{key}` | 保存设置项 |
| GET | `/health` / `/ready` | 健康检查 / 就绪检查（含数据库连通性） |

交互式 API 文档：启动后访问 `http://localhost:8000/docs`

## 15 天保留机制

1. **查询层**：所有流水型实体（任务/日程/目标/备忘/项目）的列表查询都强制带 `updated_at >= now - 15天` 过滤（`repositories/base.py`）。
2. **清理层**：后台任务启动时先清理一次，之后每 `CLEANUP_INTERVAL_HOURS` 小时物理删除过期记录（`cleanup.py`），幂等可重试。
3. 单值资源（笔记/留言/设置）不随时间删除，但每次编辑刷新 `updated_at`。

配置项 `RETENTION_DAYS` 可调整保留天数。

## 测试环境与清数据（重要）

正式 `.env` 保持 `ALLOW_RESET=false`。清测试数据请用独立入口，绝不在 8000 正式服务上清：

```bash
python run_test_server.py                    # 8001 + .env.test + 独立 SQLite 测试库
python clear_test_data.py --yes              # 先校验 /health 是 test 才清空
python smoke_test.py http://127.0.0.1:8001   # 冒烟测试也强制只允许测试环境
```

配置层已禁止在正式库上开启 `ALLOW_RESET`；`/api/reset` 运行时还会二次校验是否测试库。完整步骤与红线清单见 `docs/安全清理测试数据.md`。
