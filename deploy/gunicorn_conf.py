"""Gunicorn 生产配置（可选方案使用）。

注意：uvicorn >= 0.30 已移除 `uvicorn.workers.UvicornWorker`。
若要用 Gunicorn 托管 ASGI，需额外安装：
    pip install uvicorn-worker
然后把下面的 worker_class 改为 "uvicorn_worker.UvicornWorker"。

更简单的推荐方案：systemd 直接运行 `uvicorn --workers N`，无需 Gunicorn。
本文件保留给偏好 Gunicorn 的用户，默认按 uvicorn-worker 配置。

用法：
    gunicorn app.main:app -c /opt/workbench/deploy/gunicorn_conf.py
"""

import os

bind = "127.0.0.1:8000"          # 只监听本机，由 Nginx 反向代理

workers = int(os.getenv("GUNICORN_WORKERS", "3"))
worker_class = "uvicorn_worker.UvicornWorker"   # 需 pip install uvicorn-worker

timeout = 120
graceful_timeout = 30
keepalive = 5

accesslog = "/var/log/workbench/access.log"
errorlog = "/var/log/workbench/error.log"
loglevel = "info"

pidfile = "/run/workbench/gunicorn.pid"
