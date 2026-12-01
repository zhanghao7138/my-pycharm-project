# 在 PyCharm 上运行（本地开发环境）

本文档指导你把「个人日常工作台」导入 PyCharm 并运行成功。开箱即用，**无需安装 MySQL/PostgreSQL**（本地默认用 SQLite），浏览器打开即可使用。

---

## 0. 准备工作

- 安装 **PyCharm**（Community 社区版即可，免费）
- 安装 **Python 3.10+**（本机已验证 3.13）
- 工程目录：`workbench/`，结构如下：

```
workbench/
├── frontend/          # 前端页面
│   └── index.html
└── backend/           # 后端项目（PyCharm 要打开的就是这个目录）
    ├── .env           # 本地配置（已生成，开箱即用）
    ├── run_server.py  # ★ 一键启动入口
    ├── requirements.txt
    ├── app/           # 后端源码
    ├── alembic/       # 数据库迁移
    └── ...
```

---

## 1. 用 PyCharm 打开项目

1. 打开 PyCharm → `File` → `Open...`
2. 选择 **`workbench/backend`** 目录（注意：是 backend，不是 workbench 根目录）
3. 点击 `Open`，如果提示"信任项目"，选择信任

> 为什么打开 backend？因为 Python 代码、依赖、配置都在这里，PyCharm 需要把它作为项目根才能正确识别模块导入。

---

## 2. 配置 Python 解释器（虚拟环境）

工程里已经创建好了虚拟环境 `.venv`（Python 3.13）。

1. `File` → `Settings` → `Project: backend` → `Python Interpreter`
2. 点击右上角齿轮 → `Add Interpreter` → `Add Local Interpreter`
3. 选择 `Existing`，解释器路径选择：
   ```
   workbench/backend/.venv/Scripts/python.exe
   ```
4. 点击 `OK` 保存

> 如果 `.venv` 丢失或想重建，打开 PyCharm 底部 `Terminal`，执行：
> ```bash
> python -m venv .venv
> .venv\Scripts\python.exe -m pip install -r requirements.txt
> ```

---

## 3. 确认依赖已安装

PyCharm 会自动识别 `.venv` 里已安装的包。如需手动确认，在 PyCharm `Terminal` 执行：

```bash
.venv\Scripts\python.exe -m pip list
```

应能看到 `fastapi`、`uvicorn`、`sqlalchemy`、`pydantic`、`alembic` 等。

> ⚠️ **如果你的 pip 默认源是清华镜像（`pypi.tuna.tsinghua.edu.cn`），执行 `pip install -r requirements.txt` 可能报错**：
> ```
> ERROR: Could not find a version that satisfies the requirement fastapi<1.0,>=0.115.0 (from versions: none)
> ```
> 这是因为清华镜像当前索引里缺少这些包，**不是代码问题**。两种解决办法：
>
> **① 首选：直接用已装好的环境（推荐，无需任何安装）**
> 工程自带的 `.venv` 已经装好了全部依赖，只要在第 2 步把 PyCharm 解释器选成 `.venv\Scripts\python.exe`，就直接右键 `run_server.py` 运行，**完全不用执行 pip install**。
>
> **② 若确实要重装：改用官方 PyPI 源**
> ```bash
> .venv\Scripts\python.exe -m pip install -i https://pypi.org/simple -r requirements.txt
> ```
> 一劳永逸换源（写入用户级 pip 配置，之后所有安装都走官方源）：
> ```bash
> pip config set global.index-url https://pypi.org/simple
> ```
> `run.bat` 和 `run.sh` 已内置官方源，双击运行不受影响。

---

## 4. 确认本地配置 `.env`

`backend/.env` 已生成，关键内容：

```ini
DATABASE_URL=sqlite:///./workbench.db   # 开箱即用的 SQLite
RETENTION_DAYS=15                        # 数据保留 15 天
API_KEY=                                 # 本地不启用鉴权
DEBUG=true                               # 改代码自动重载
```

> 本地开发用 SQLite 最省事。如果你想在本地也连 MySQL/PostgreSQL，把 `DATABASE_URL` 改成对应连接串即可（见第 8 节）。

---

## 5. 初始化数据库表结构

在 PyCharm `Terminal`（backend 目录下）执行：

```bash
.venv\Scripts\python.exe -m alembic upgrade head
```

看到生成 `workbench.db` 文件即成功。（`run_server.py` 首次启动也会自动建表，所以即使跳过这步也能跑。）

---

## 6. 运行服务（两种方式任选）

### 方式 A：右键运行（推荐）

1. 在左侧项目树找到 **`run_server.py`**
2. 右键 → `Run 'run_server'`
3. 底部 `Run` 窗口出现如下信息即成功：

```
============================================================
  个人日常工作台 启动中...
  数据库: sqlite://...
  数据保留: 15 天
  前端访问: http://127.0.0.1:8000
  API 文档: http://127.0.0.1:8000/docs
============================================================
```

> 也可以用 PyCharm 右上角的运行配置下拉框，选择 **`启动服务 (uvicorn)`** 再点绿色三角（已预置在 `.idea/runConfigurations/`）。

### 方式 B：终端运行

```bash
.venv\Scripts\python.exe run_server.py
```

> 或者直接双击 `backend/run.bat`（Windows）自动创建环境并启动。

---

## 7. 验证访问

浏览器打开：

| 地址 | 说明 |
|------|------|
| **http://127.0.0.1:8000** | 前端页面（任务/日程等在这里操作） |
| http://127.0.0.1:8000/docs | 自动生成的 API 交互文档 |
| http://127.0.0.1:8000/health | 健康检查，应返回 `{"status":"ok"}` |

**快速验证数据持久化：**
1. 在页面「任务管理」里添加一个任务，比如"测试任务"
2. 刷新浏览器，任务仍在 → 说明数据已写入数据库（不再是 localStorage）
3. 在 PyCharm Terminal 执行 `.venv\Scripts\python.exe smoke_test.py http://127.0.0.1:8000`，全部 PASS 即完全正常

---

## 8. 本地改用 MySQL / PostgreSQL（可选）

默认 SQLite 已能满足本地开发。若要连真实数据库：

1. 先创建数据库（SQL 见根目录 `README.md` 第一节）
2. 修改 `backend/.env` 的 `DATABASE_URL`：

```ini
# PostgreSQL
DATABASE_URL=postgresql+psycopg://workbench:workbench@localhost:5432/workbench
# 或 MySQL
DATABASE_URL=mysql+pymysql://workbench:workbench@localhost:3306/workbench?charset=utf8mb4
```

3. 迁移建表：`.venv\Scripts\python.exe -m alembic upgrade head`
4. 重新启动 `run_server.py`

---

## 9. 常见问题排查

| 现象 | 原因 / 解决 |
|------|-------------|
| `ModuleNotFoundError: No module named 'fastapi'` / `'pydantic'` | **解释器选错了**。PyCharm 可能自动在 `workbench/` 根目录建了空 `.venv` 并选中它。必须确保用的是 **`workbench/backend/.venv/Scripts/python.exe`**（装好依赖的那个）。两个 `.venv` 不是同一个环境，认准路径里的 `backend`。若已在错误环境，可在 PyCharm Terminal 里执行 `.venv\Scripts\python.exe -m pip install -i https://pypi.org/simple -r backend\requirements.txt` 把依赖装进去（官方源，清华源缺 fastapi） |
| pip 报 `Could not find a version ... (from versions: none)` | 清华镜像缺包。用 `.venv\Scripts\python.exe -m pip install -i https://pypi.org/simple -r requirements.txt`，或直接用已装好的 `.venv` 免安装 |
| 端口 8000 被占用 | 修改 `.env` 增加 `PORT=8001`，重启；访问 `http://127.0.0.1:8001` |
| 页面打开但数据为空 | 正常，首次启动无数据；添加任务后刷新验证 |
| 前端显示"无法连接服务器" | 后端没启动或端口不对；确认 Run 窗口服务在运行 |
| 改了代码没生效 | `DEBUG=true` 时自动重载；否则手动重启服务 |
| alembic 报 `psycopg.ConnectionTimeout ... localhost:5432` | **数据库类型没切换**：`.env` 里启用的还是 PostgreSQL 连接串。用 MySQL 时要把 `DATABASE_URL` 那行取消注释、把 PostgreSQL 那行注释掉（见第 8 节），确认 URL 以 `mysql+pymysql://` 开头 |
| MySQL 里 `show tables` 是 `Empty set` | 库建了但表没建。先按上一条确认 `.env` 指向 MySQL，再执行 `.venv\Scripts\python.exe -m alembic upgrade head`，成功后应出现 `wb_tasks` 等 9 张表 |
| alembic 迁移报 SQLite 相关错 | 若 `.env` 用的是 SQLite，删除 `workbench.db` 后重新 `alembic upgrade head` |
| 中文乱码 | `.env` 用 UTF-8 编码保存；run.bat 已设置 `chcp 65001` |

---

## 10. 下一步：部署到云服务器

本地跑通后，参考 **`云服务器部署方案.md`**，里面提供了两套完整方案：
- **方案 A（推荐）**：云服务器 + Gunicorn + Nginx + systemd + MySQL/PostgreSQL
- **方案 B**：Docker Compose 一键容器化部署

包含从购买服务器、数据库配置、代码上传、域名解析、HTTPS 证书到运维监控的完整命令和步骤。
