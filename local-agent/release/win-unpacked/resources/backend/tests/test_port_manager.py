"""
_kill_port_holder 单元测试
覆盖: port 范围校验 / shell=True 已移除 / 正常逻辑
"""

import os
import sys
import ast
import textwrap
import pytest

# conftest.py 已处理路径和环境变量


def _extract_function_body(source: str, func_name: str) -> str:
    """用 AST 提取函数的精确源码，不依赖文本搜索"""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            lines = source.splitlines()
            return "\n".join(lines[node.lineno - 1 : node.end_lineno])
    raise ValueError(f"Function {func_name} not found")


def _load_kill_port_holder():
    """从 main.py 中提取 _kill_port_holder 函数"""
    main_path = os.path.join(os.path.dirname(__file__), "..", "main.py")
    with open(main_path, "r", encoding="utf-8") as f:
        source = f.read()

    func_text = _extract_function_body(source, "_kill_port_holder")

    # 在隔离命名空间中执行（需要 os 模块）
    namespace = {"os": os, "__builtins__": __builtins__}
    exec(func_text, namespace)
    return namespace["_kill_port_holder"]


@pytest.fixture(scope="module")
def kill_port_holder():
    return _load_kill_port_holder()


class TestKillPortHolder:
    """_kill_port_holder 安全与功能测试"""

    def test_shell_true_removed(self):
        """subprocess.run 调用中不应使用 shell=True（注释中提到是允许的）"""
        main_path = os.path.join(os.path.dirname(__file__), "..", "main.py")
        with open(main_path, "r", encoding="utf-8") as f:
            source = f.read()
        func_body = _extract_function_body(source, "_kill_port_holder")
        # 排除注释行，只检查实际代码
        code_lines = [l for l in func_body.splitlines()
                      if l.strip() and not l.strip().startswith("#")]
        for line in code_lines:
            assert "shell=True" not in line, f"代码行仍有 shell=True: {line!r}"

    def test_port_range_validation(self, kill_port_holder):
        """端口超出范围应返回 False"""
        assert kill_port_holder(0) == False
        assert kill_port_holder(-1) == False
        assert kill_port_holder(99999) == False
        assert kill_port_holder(70000) == False

    def test_port_65535_edge(self, kill_port_holder):
        """边界值不应崩溃"""
        result = kill_port_holder(65535)
        assert isinstance(result, bool)

    def test_safe_port_no_crash(self, kill_port_holder):
        """合法端口不应抛异常"""
        for port in [80, 443, 18721, 5173, 3000, 8080, 65535]:
            result = kill_port_holder(port)
            assert isinstance(result, bool), f"port {port} 返回了非 bool: {type(result)}"

    def test_uses_list_args_not_fstring(self, kill_port_holder):
        """应该用列表参数而非 f-string 拼接到 shell 命令"""
        main_path = os.path.join(os.path.dirname(__file__), "..", "main.py")
        with open(main_path, "r", encoding="utf-8") as f:
            source = f.read()
        func_body = _extract_function_body(source, "_kill_port_holder")
        assert 'f"taskkill' not in func_body and "f'taskkill" not in func_body
        assert 'f"netstat' not in func_body and "f'netstat" not in func_body
        assert 'f"lsof' not in func_body and "f'lsof" not in func_body
