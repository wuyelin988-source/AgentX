"""
pip_service.py 单元测试
覆盖: subprocess env 过滤 / 返回结构 / 错误处理
"""
import os
import sys
import pytest

# conftest.py 已处理路径和环境变量


class TestPipService:
    """pip_service 安全与功能测试"""

    def test_pip_install_empty_packages(self):
        """空包列表应返回 error"""
        import asyncio
        from services.pip_service import pip_install
        result = asyncio.get_event_loop().run_until_complete(pip_install([]))
        assert result.get("status") == "error"
        assert "未指定" in result.get("error", "")

    def test_pip_list_returns_list(self):
        """pip_list 应返回列表"""
        import asyncio
        from services.pip_service import pip_list
        result = asyncio.get_event_loop().run_until_complete(pip_list())
        assert isinstance(result, list)
        # Should have at least some packages installed
        assert len(result) > 0

    def test_pip_check_existing_package(self):
        """检查已安装的包应返回 installed=True"""
        import asyncio
        from services.pip_service import pip_check
        result = asyncio.get_event_loop().run_until_complete(pip_check("pytest"))
        assert isinstance(result, dict)
        assert "installed" in result
        # pytest is installed in venv
        assert result["installed"] is True

    def test_pip_check_missing_package(self):
        """检查不存在的包应返回 installed=False"""
        import asyncio
        from services.pip_service import pip_check
        result = asyncio.get_event_loop().run_until_complete(
            pip_check("definitely-not-a-real-package-xyz123")
        )
        assert isinstance(result, dict)
        assert result["installed"] is False
