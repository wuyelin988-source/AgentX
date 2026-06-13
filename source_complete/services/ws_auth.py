"""
Agent X - WebSocket 认证模块

为 WebSocket 端点提供可选的 token 认证。
"""

from __future__ import annotations

import hashlib
import os
import secrets
import time
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect, status
from logger import logger


class WSAuthManager:
    """管理 WebSocket 连接的 token 认证。"""

    def __init__(self, enabled: bool = False, token_ttl: int = 3600):
        self._enabled = enabled
        self._token_ttl = token_ttl
        self._tokens: dict[str, float] = {}  # token -> expiry timestamp
        self._static_token: str | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def enable(self, static_token: str | None = None) -> None:
        """启用认证。如果提供 static_token 则使用固定 token，否则自动生成。"""
        self._enabled = True
        if static_token:
            self._static_token = static_token
            logger.info("[WSAuth] Enabled with static token")

    def disable(self) -> None:
        """禁用认证。"""
        self._enabled = False
        logger.info("[WSAuth] Disabled")

    def generate_token(self) -> str:
        """生成一次性 token（连接时使用）。"""
        token = secrets.token_urlsafe(32)
        self._tokens[token] = time.time() + self._token_ttl
        return token

    def validate_token(self, token: str) -> bool:
        """验证 token 有效性。"""
        if not self._enabled:
            return True

        # 静态 token 模式
        if self._static_token:
            # 支持 HMAC 比较防时序攻击
            return secrets.compare_digest(token, self._static_token)

        # 动态 token 模式
        expiry = self._tokens.get(token)
        if expiry is None:
            return False
        if time.time() > expiry:
            self._tokens.pop(token, None)
            return False
        self._tokens.pop(token, None)  # 一次性使用
        return True

    def cleanup(self) -> None:
        """清理过期 token。"""
        now = time.time()
        expired = [t for t, exp in self._tokens.items() if exp < now]
        for t in expired:
            self._tokens.pop(t, None)

    async def authenticate(self, websocket: WebSocket) -> bool:
        """在 WebSocket 连接时进行认证。

        Protocol:
        1. Client sends first message as JSON: {"type": "auth", "token": "..."}
        2. Server validates and responds: {"type": "auth_ok"} or closes connection
        """
        if not self._enabled:
            await websocket.accept()
            return True

        try:
            # 先 accept 以便接收消息
            await websocket.accept()
            # 等待认证消息（超时5秒）
            raw = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
            import json
            msg = json.loads(raw)
            token = msg.get("token", "")
            if self.validate_token(token):
                await websocket.send_json({"type": "auth_ok"})
                logger.info("[WSAuth] Authentication successful")
                return True
            else:
                await websocket.send_json({"type": "auth_fail", "error": "Invalid or expired token"})
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                logger.warning("[WSAuth] Authentication failed")
                return False
        except Exception as e:
            logger.warning("[WSAuth] Auth handshake error: %s", e)
            try:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            except Exception:
                pass
            return False

    def get_auth_info(self) -> dict[str, Any]:
        """返回认证状态信息（用于 diagnostics）。"""
        return {
            "enabled": self._enabled,
            "mode": "static" if self._static_token else "dynamic",
            "active_tokens": len(self._tokens),
        }


# 需要在函数外导入 asyncio
import asyncio

# 全局实例
ws_auth = WSAuthManager()
