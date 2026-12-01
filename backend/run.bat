@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [提示] 未发现虚拟环境，正在创建...
    python -m venv .venv
)

if not exist ".venv\Scripts\uvicorn.exe" (
    echo [提示] 正在安装依赖，使用官方 PyPI 源（清华镜像可能缺包）...
    .venv\Scripts\python.exe -m pip install -i https://pypi.org/simple -r requirements.txt
)

echo [启动] 个人日常工作台 - http://127.0.0.1:8000
.venv\Scripts\python.exe run_server.py
pause
