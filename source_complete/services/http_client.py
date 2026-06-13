"""
HTTP Client Pool Manager — centralized connection pooling for all outbound requests.

Features:
- Shared httpx.AsyncClient with connection pooling
- Automatic retry with exponential backoff
- Timeout configuration
- Request/response logging
- Clean shutdown on app lifespan
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)

_client: Optional["_PooledClient"] = None


class _PooledClient:
    """Centralized HTTP client with connection pooling."""

    def __init__(
        self,
        max_connections: int = 100,
        max_keepalive: int = 20,
        timeout: float = 30.0,
        retries: int = 3,
        backoff_factor: float = 0.5,
    ):
        self._timeout = timeout
        self._retries = retries
        self._backoff = backoff_factor
        self._client = None
        self._max_conn = max_connections
        self._max_keepalive = max_keepalive

    async def init(self):
        """Initialize the async client (call during app lifespan startup)."""
        if self._client is None or self._client.is_closed:
            import httpx
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._timeout),
                limits=httpx.Limits(
                    max_connections=self._max_conn,
                    max_keepalive_connections=self._max_keepalive,
                ),
                follow_redirects=True,
            )
            logger.info(
                "HTTP client pool initialized (max=%d, keepalive=%d, timeout=%.1fs)",
                self._max_conn, self._max_keepalive, self._timeout,
            )

    async def close(self):
        """Close the client (call during app lifespan shutdown)."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            logger.info("HTTP client pool closed")

    async def get(self, url: str, **kwargs) -> Any:
        return await self._request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs) -> Any:
        return await self._request("POST", url, **kwargs)

    async def _request(self, method: str, url: str, **kwargs) -> Any:
        """Execute request with retry and exponential backoff."""
        await self.init()  # Auto-init if needed

        last_exc = None
        for attempt in range(self._retries):
            try:
                resp = await self._client.request(method, url, **kwargs)
                resp.raise_for_status()
                return resp
            except Exception as e:
                last_exc = e
                if attempt < self._retries - 1:
                    wait = self._backoff * (2 ** attempt)
                    logger.warning(
                        "HTTP %s %s failed (attempt %d/%d): %s, retry in %.1fs",
                        method, url, attempt + 1, self._retries, e, wait,
                    )
                    await asyncio.sleep(wait)
                else:
                    logger.error(
                        "HTTP %s %s failed after %d attempts: %s",
                        method, url, self._retries, e,
                    )
        raise last_exc

    @property
    def client(self):
        return self._client


def get_http_client() -> _PooledClient:
    """Get or create the global HTTP client pool."""
    global _client
    if _client is None:
        _client = _PooledClient()
    return _client


async def init_http_client():
    """Initialize HTTP client pool (call at app startup)."""
    await get_http_client().init()


async def close_http_client():
    """Close HTTP client pool (call at app shutdown)."""
    await get_http_client().close()
