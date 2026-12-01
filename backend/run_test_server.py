"""测试环境一键启动入口（默认 8001 + 独立 SQLite 测试库）。

在 PyCharm 中右键本文件 -> Run 'run_test_server' 即可。
与正式服务（8000 + MySQL）完全隔离：

  - 强制读取 backend/.env.test，绝不读取正式 .env
  - 强制校验数据库必须是测试库（SQLite 或库名含 test）
  - ALLOW_RESET=true，只清测试库，不影响正式数据

清测试数据请用：python clear_test_data.py --yes
"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
TEST_ENV_FILE = BACKEND_DIR / ".env.test"

# PyCharm 可能以 workbench 为工作目录运行，先切到 backend
os.chdir(BACKEND_DIR)
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 必须在导入任何 app 模块之前设置，否则配置会读成正式 .env
os.environ["WORKBENCH_ENV_FILE"] = str(TEST_ENV_FILE)

import uvicorn

from app.core.config import get_settings
from app.core.database import Base, engine


def main() -> None:
    settings = get_settings()

    # 双保险：就算 .env.test 被误改，也绝不允许连正式库
    if not settings.is_test_database:
        raise RuntimeError(
            "测试入口拒绝连接非测试数据库。请检查 backend/.env.test 的 DATABASE_URL，"
            "必须是 sqlite:// 或库名包含 test。"
        )
    if not settings.allow_reset:
        raise RuntimeError(
            "测试入口要求 .env.test 中 ALLOW_RESET=true，否则无法清理测试数据。"
        )

    Base.metadata.create_all(bind=engine)

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8001"))

    print("=" * 64)
    print(f"  {settings.app_name}  [测试环境]  启动中...")
    print(f"  配置文件: {TEST_ENV_FILE}")
    print(f"  数据库  : {settings.database_url.split('://')[0]}://（独立测试库）")
    print("  可清数据: 是（ALLOW_RESET=true，仅测试库生效）")
    print(f"  测试页面: http://{host}:{port}")
    print(f"  API 文档: http://{host}:{port}/docs")
    print("=" * 64)

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
