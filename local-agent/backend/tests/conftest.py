"""
pytest conftest.py - 后端测试全局配置
- 确保 backend 包可导入
- 清除灵犀 PYTHONHOME/PYTHONPATH 污染
- 提供 asyncio event_loop fixture
"""
import os
import sys

# 确保能导入 backend 包
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# 清除灵犀 PYTHONHOME 污染（必须在任何 import 之前）
os.environ.pop("PYTHONHOME", None)
os.environ.pop("PYTHONPATH", None)

import pytest
import asyncio


@pytest.fixture
def event_loop():
    """为 async 测试提供 event loop"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# Force asyncio_mode for all tests
pytest.register_assert_rewrite('services.pip_service')

