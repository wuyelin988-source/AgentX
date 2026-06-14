"""
node_service.py 单元测试
覆盖: bare except 修复 / subprocess env 过滤 / 安全预检
"""
import os
import sys
import pytest
import asyncio

# conftest.py 已处理路径和环境变量
from services.node_service import (
    _find_node,
    node_version,
)

# 检查 Node.js 是否可用
NODE_AVAILABLE = _find_node() is not None

requires_node = pytest.mark.skipif(
    not NODE_AVAILABLE,
    reason="Node.js not available in test environment"
)


class TestNodeService:
    """node_service 安全与功能测试"""

    def test_find_node_returns_string_or_none(self):
        """_find_node 应返回字符串路径或 None"""
        result = _find_node()
        assert result is None or isinstance(result, str)

    def test_node_version_structure(self):
        """node_version 应返回包含 installed 字段的 dict"""
        result = node_version()
        assert isinstance(result, dict)
        assert "installed" in result
        if result["installed"]:
            assert "version" in result

    @requires_node
    async def test_execute_node_blocks_child_process(self):
        """应拦截 child_process 调用"""
        from services.node_service import execute_node
        result = await execute_node('const { exec } = require("child_process"); exec("id")')
        assert result.get("status") == "error"
        assert "child_process" in result.get("error", "")

    @requires_node
    async def test_execute_node_blocks_unlink(self):
        """应拦截 fs.unlinkSync"""
        from services.node_service import execute_node
        result = await execute_node('const fs = require("fs"); fs.unlinkSync("/tmp/x")')
        assert result.get("status") == "error"
        assert "fs.unlinkSync" in result.get("error", "")

    @requires_node
    async def test_execute_node_blocks_process_exit(self):
        """应拦截 process.exit"""
        from services.node_service import execute_node
        result = await execute_node('process.exit(0)')
        assert result.get("status") == "error"

    @requires_node
    async def test_execute_node_safe_code(self):
        """正常代码应正常执行"""
        from services.node_service import execute_node
        result = await execute_node('console.log("hello from node")')
        assert result.get("status") == "completed"
        assert "hello from node" in result.get("stdout", "")

    @requires_node
    async def test_execute_node_timeout(self):
        """长时间运行的代码应超时"""
        from services.node_service import execute_node
        result = await execute_node('while(true){}', timeout=1)
        assert result.get("status") == "timeout"
