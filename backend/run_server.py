"""PyCharm 一键启动入口。

用法：
  1. 在 PyCharm 中打开 backend 目录作为项目根目录
  2. 右键本文件 -> Run 'run_server'
  3. 浏览器访问 http://127.0.0.1:8000

本脚本会：
  - 读取 .env 配置
  - 自动建表（首次运行）
  - 启动 uvicorn 服务（开发模式，代码改动自动重载）
"""

import os
import sys
from pathlib import Path

# PyCharm 可能以工程根目录（workbench）为工作目录运行本脚本。
# 强制切到 backend，保证 .env 与 app 包在任何工作目录下都能找到。
BACKEND_DIR = Path(__file__).resolve().parent
os.chdir(BACKEND_DIR)
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import uvicorn

from app.core.config import get_settings
from app.core.database import Base, engine


def main() -> None:
    settings = get_settings()
    # 首次运行自动建表，保证打开即用
    Base.metadata.create_all(bind=engine)

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    print("=" * 60)
    print(f"  {settings.app_name} 启动中...")
    print(f"  数据库: {settings.database_url.split('://')[0]}://...")
    print(f"  数据保留: {settings.retention_days} 天")
    print(f"  前端访问: http://{host}:{port}")
    print(f"  API 文档: http://{host}:{port}/docs")
    print("=" * 60)

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=settings.debug,       # DEBUG=true 时改代码自动重启
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
