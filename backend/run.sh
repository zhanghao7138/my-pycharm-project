#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -f ".venv/bin/python" ]; then
  echo "[提示] 未发现虚拟环境，正在创建..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import uvicorn" 2>/dev/null; then
  echo "[提示] 正在安装依赖，使用官方 PyPI 源（清华镜像可能缺包）..."
  .venv/bin/python -m pip install -i https://pypi.org/simple -r requirements.txt
fi

echo "[启动] 个人日常工作台 - http://127.0.0.1:8000"
.venv/bin/python run_server.py
