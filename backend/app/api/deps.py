"""路由层公共依赖：数据库会话与可选 API Key 鉴权。"""

from __future__ import annotations
from typing import Optional

from collections.abc import Generator

from fastapi import Depends, Header

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import UnauthorizedError

settings = get_settings()


def get_db_dep() -> Generator:
    yield from get_db()


def verify_api_key(authorization: Optional[str] = Header(default=None)) -> None:
    """当配置了 API_KEY 时启用；未配置则直接放行（个人本地使用）。"""
    if not settings.auth_enabled:
        return
    expected = f"Bearer {settings.api_key}"
    if authorization != expected:
        raise UnauthorizedError("API Key 无效或缺失")


# 所有业务路由统一挂这个依赖，鉴权开关一处生效
protected = [Depends(verify_api_key)]
