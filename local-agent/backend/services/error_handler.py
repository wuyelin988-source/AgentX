"""
Agent X - 标准 API 错误处理中间件
统一错误响应格式 + 日志记录
"""

from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import traceback
import json
import time
from logger import logger


class ErrorLoggingMiddleware(BaseHTTPMiddleware):
    """全局异常日志中间件 + 统一错误响应"""

    async def dispatch(self, request: Request, call_next):
        start = time.time()
        try:
            response = await call_next(request)
            elapsed = time.time() - start
            if elapsed > 2.0:
                logger.warning(
                    f"Slow request: {request.method} {request.url.path} "
                    f"took {elapsed:.2f}s"
                )
            return response
        except HTTPException as exc:
            elapsed = time.time() - start
            if exc.status_code >= 500:
                logger.error(
                    f"HTTP {exc.status_code} | {request.method} {request.url.path} | "
                    f"{exc.detail} | {elapsed:.2f}s"
                )
            else:
                logger.warning(
                    f"HTTP {exc.status_code} | {request.method} {request.url.path} | "
                    f"{exc.detail} | {elapsed:.2f}s"
                )
            return JSONResponse(
                status_code=exc.status_code,
                content={"ok": False, "error": exc.detail, "code": exc.status_code},
            )
        except Exception as exc:
            elapsed = time.time() - start
            logger.error(
                f"Unhandled exception | {request.method} {request.url.path} | "
                f"{type(exc).__name__}: {exc} | {elapsed:.2f}s"
            )
            logger.error(traceback.format_exc())
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "error": "Internal server error",
                    "code": 500,
                    "detail": str(exc) if logger.level("DEBUG") else None,
                },
            )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件 - 记录所有 API 请求"""

    async def dispatch(self, request: Request, call_next):
        logger.debug(f"→ {request.method} {request.url.path}")
        response = await call_next(request)
        logger.debug(f"← {request.method} {request.url.path} → {response.status_code}")
        return response
