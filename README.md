# 个人日常工作台 —— 前后端分离

在保留原 HTML 页面**全部布局与样式**的前提下，将原来完全依赖浏览器 `localStorage` 的数据层，改造为 **Python 后端 + 关系数据库**的前后端分离架构。任务、日程、目标、备忘、项目、笔记、留言、昵称全部入库，**数据默认保留 15 天**，过期自动清理。

```
workbench/
├── docs/
│   ├── PyCharm部署指南.md    # ★ 本地 PyCharm 运行（从这里开始）
│   ├── 云服务器部署方案.md   # ★ 云服务器上线完整手册
│   └── 安全清理测试数据.md   # ★ 清测试数据绝不碰正式库
├── deploy/                   # 云服务器部署配置模板
│   ├── product.env.example   # 生产环境配置模板
│   ├── gunicorn_conf.py      # Gunicorn 配置（可选）
│   ├── docker-compose.yml    # Docker 一键部署
│   ├── nginx/                # Nginx 反代配置（普通 / Docker 两份）
│   └── systemd/              # systemd 服务模板
├── frontend/
│   └── index.html            # 前端页面（原布局不变，数据层改为 REST API）
└── backend/
    ├── .env                  # 正式环境配置（当前 MySQL，ALLOW_RESET=false）
    ├── .env.test             # 测试环境配置（独立 SQLite，ALLOW_RESET=true）
    ├── run_server.py         # ★ 正式服务启动入口（8000）
    ├── run_test_server.py    # ★ 测试服务启动入口（8001，绝不连正式库）
    ├── clear_test_data.py    # ★ 安全清测试数据（先校验 /health 再清）
    ├── run.bat / run.sh      # 命令行一键启动脚本
    ├── app/                  # FastAPI 后端（三层架构）
    ├── alembic/              # 数据库迁移（已生成初始版本）
    ├── .venv/                # Python 虚拟环境（已装好依赖）
    ├── Dockerfile            # 后端容器镜像
    ├── .env.example          # 配置模板
    ├── requirements.txt      # Python 依赖
    └── README.md             # 后端详细文档
```

## 快速导航

- **本地用 PyCharm 跑起来** → 看 `docs/PyCharm部署指南.md`（已实测跑通）
- **部署到云服务器上线** → 看 `docs/云服务器部署方案.md`（含两套完整方案）
- **清测试数据又不碰正式库** → 看 `docs/安全清理测试数据.md`（8000 正式 / 8001 测试，双重校验）

## 一、准备数据库

### 方案 A：PostgreSQL（推荐）
```bash
# 用管理员账号进入 psql 后执行：
CREATE USER workbench WITH PASSWORD 'workbench';
CREATE DATABASE workbench OWNER workbench;
```

### 方案 B：MySQL
```sql
CREATE DATABASE workbench DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'workbench'@'localhost' IDENTIFIED BY 'workbench';
GRANT ALL PRIVILEGES ON workbench.* TO 'workbench'@'localhost';
FLUSH PRIVILEGES;
```

### 方案 C：SQLite（仅本地快速体验，无需数据库服务）
无需建库，连接串填 `sqlite:///./workbench.db` 即可，应用启动会自动建表。

## 二、配置后端

```bash
cd backend
python -m pip install -r requirements.txt
cp .env.example .env          # Windows 用 copy .env.example .env
```

编辑 `.env`，把 `DATABASE_URL` 改成你选的数据库：
```ini
# PostgreSQL
DATABASE_URL=postgresql+psycopg://workbench:workbench@localhost:5432/workbench
# MySQL
# DATABASE_URL=mysql+pymysql://workbench:workbench@localhost:3306/workbench?charset=utf8mb4
# SQLite
# DATABASE_URL=sqlite:///./workbench.db
```

> 可调项：`RETENTION_DAYS=15` 控制保留天数，`CLEANUP_INTERVAL_HOURS=6` 控制清理频率。
> 生产环境请填写 `API_KEY` 开启鉴权，并把 `CORS_ORIGINS` 改为前端实际域名。

## 三、初始化表结构

```bash
python -m alembic upgrade head
```
> 应用启动时也会自动 `create_all`，两种方式等价；生产推荐用 alembic。

## 四、启动

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

浏览器打开：**http://localhost:8000** —— 后端已直接托管前端页面，打开即用。

API 文档：**http://localhost:8000/docs**

## 五、验证

```bash
python smoke_test.py http://127.0.0.1:8001
```
覆盖：健康检查、各模块 CRUD、参数校验、bootstrap 聚合、15 天过滤、过期清理、404 处理。

> 冒烟测试已加固：目标服务必须是测试环境，本地 ORM 也只读 `.env.test`，不会误伤正式 8000 的数据。详见 `docs/安全清理测试数据.md`。

### 静态检查与 IDE 告警

服务能启动只说明语法没问题；PyCharm 里的红色/黄色波浪线来自静态分析，两者不冲突。项目根目录的 `pyproject.toml` 已统一 ruff / mypy 规则：

```bash
cd workbench
backend/.venv/Scripts/ruff.exe check backend          # 未使用导入、导入排序、写法告警
backend/.venv/Scripts/mypy.exe backend/app            # 类型检查（SQLAlchemy 泛型推断）
backend/.venv/Scripts/python.exe -m compileall -q backend/app backend/alembic
```

三条命令当前均通过。若 PyCharm 仍提示 `Unresolved reference 'app'`：项目根是 `workbench/`，但 Python 包在 `backend/app`，需要把 `backend` 标记为 Sources Root（右键 `backend` → Mark Directory as → Sources Root）；`.idea/workbench.iml` 已配好，重新打开项目或 Reload 项目即可。FastAPI 的 `Depends()/Query()` 放在默认参数里是框架约定，已在 ruff 配置中排除相应误报。

## 六、数据与保留策略说明

| 模块 | 存储方式 | 15 天保留 |
|------|----------|-----------|
| 任务 / 日程 / 目标 / 备忘 / 项目 | 各自独立表，带 `created_at`/`updated_at` | ✅ 查询过滤 + 定时物理删除 |
| 工时记录 | `wb_time_logs`，时间分配图唯一数据源 | ✅ 查询过滤 + 定时物理删除 |
| 笔记 / 留言 / 昵称 | 按 key 存单值 | 每次编辑刷新 `updated_at`，主动使用不过期 |

- 列表查询强制带 `updated_at >= now() - 15天` 过滤（`repositories/base.py`）。
- 后台任务启动即清理一次，之后每 `CLEANUP_INTERVAL_HOURS` 小时清理一次（`cleanup.py`），幂等可重试。

## 七、目录与分层

```
api/routes.py       控制器：解析请求、调服务、定响应码（无业务逻辑）
services/           服务层：业务规则编排，不依赖 HTTP 类型
repositories/       仓储层：SQL 查询 + 15 天过滤
models/             ORM 实体（9 张表）
schemas/            Pydantic 边界校验
core/               配置校验 / 连接池 / 类型化错误 / 结构化日志
```

## 遗留说明

- **文档资料、效率工具**两个模块在原页面就是静态展示内容，本次保持原样未接数据库（它们没有"添加数据"的交互）。
- **工作任务趋势图**：新增数取任务 `created_at`，完成数取任务状态变为 `done` 时的 `updated_at`，完成率 = 当日完成 ÷ 当日新增；全部来自数据库真实记录，无写死数值。
- **时间分配环形图**：由「＋ 记录」录入的工时（`wb_time_logs`）按当前日期区间汇总，百分比按真实小时数计算；没有记录时显示 0h 和空态提示，不再显示虚构的 40.5h。
- **顶部日期区间按钮**（今天 / 近7天 / 近30天 / 本月 / 点日期自定义）会统一刷新顶部统计卡、仪表盘列表、任务趋势图和工时统计；全部基于同一批真实数据按日期过滤，不会生成虚构数值。
- **五张统计卡均可点击**查看明细：待办/进行中/已完成跳到任务管理并自动按状态和当前区间筛选，安排跳到日程安排，目标跳到工作计划；对应页面有「当前区间 / 全部时间」切换chip，可随时看全量。
- 认证默认关闭（个人本机使用），生产环境请配置 `API_KEY`。
- `backend/smoke.db`、`frontend/node_modules` 等为开发验证产物，可安全删除，不影响运行。
<img width="2872" height="1466" alt="image" src="https://github.com/user-attachments/assets/5f66bdea-6404-444a-97ee-b8c715f1cc70" />
