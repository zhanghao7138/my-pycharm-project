"""FastAPI 应用入口：中间件、异常处理、生命周期、路由注册。"""

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.cleanup import cleanup_loop
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.errors import AppError
from app.core.logging_conf import request_id_var, setup_logging

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 启动时建表（生产环境建议改用 alembic 迁移）
    Base.metadata.create_all(bind=engine)
    logger.info("应用启动", extra={"app": settings.app_name, "db": "connected"})
    task = asyncio.create_task(cleanup_loop())
    try:
        yield
    finally:
        # 取消后必须等待任务真正退出，否则会出现 "Task was destroyed but it is pending" 告警
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        logger.info("应用关闭：后台清理任务已停止")


app = FastAPI(
    title=settings.app_name,
    description="个人日常工作台 REST API —— 前后端分离后端服务",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    token = request_id_var.set(rid)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        request_id_var.reset(token)


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """业务异常：返回规范化错误结构，不暴露堆栈。"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message, "detail": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """参数校验异常：把错误位置与消息转成普通 JSON 结构。"""
    errors = [
        {"loc": list(e.get("loc", ())), "msg": str(e.get("msg", ""))}
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content={"code": "VALIDATION_ERROR", "message": "请求参数校验失败", "detail": errors},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """兜底异常：记录日志后返回固定结构，exc 仅用于日志上下文。"""
    logger.exception("未处理异常", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "message": "服务器内部错误", "detail": None},
    )


@app.get("/health", tags=["运维"])
def health() -> dict[str, Any]:
    """返回环境标识，供清库脚本在动作前确认自己连的是测试服务。"""
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "database": settings.database_url.split("://")[0],
        "reset_enabled": settings.allow_reset and settings.is_test_database,
    }


@app.get("/ready", tags=["运维"])
def ready() -> dict[str, Any]:
    """就绪检查：实际连一次数据库。"""
    from sqlalchemy import text

    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ready", "retention_days": settings.retention_days}


app.include_router(api_router)

# ---------- 托管前端静态页面（前后端分离部署时也可单独用 Nginx 托管）----------
# 通过环境变量 FRONTEND_DIR 指定前端目录；未配置时自动探测同级 ../frontend
_frontend_dir = os.getenv("FRONTEND_DIR")
if not _frontend_dir:
    _candidate = Path(__file__).resolve().parent.parent.parent / "frontend"
    if _candidate.is_dir():
        _frontend_dir = str(_candidate)

if _frontend_dir and Path(_frontend_dir).is_dir():
    app.mount("/assets", StaticFiles(directory=_frontend_dir), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(Path(str(_frontend_dir)) / "index.html")
