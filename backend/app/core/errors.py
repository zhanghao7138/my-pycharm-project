"""类型化错误体系：客户端只看到规范化结构，不暴露堆栈与内部细节。"""

from __future__ import annotations

from typing import Any, Optional


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"
    message = "服务器内部错误"

    def __init__(self, message: Optional[str] = None, detail: Any = None) -> None:
        self.message = message or self.message
        self.detail = detail
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    message = "资源不存在"


class ValidationError(AppError):
    status_code = 400
    code = "VALIDATION_ERROR"
    message = "请求参数校验失败"


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"
    message = "鉴权失败"
