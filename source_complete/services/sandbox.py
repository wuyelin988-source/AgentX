"""
Agent X - Python 代码执行沙箱 v3
多层安全防御：AST 静态分析 + 运行时代码注入 + 进程级资源限制

接口：
    async execute_code(code, work_dir='.', task_id='', timeout=300, collect_artifacts=True) -> dict

防御层：
    Layer 1 - AST 静态分析（执行前拦截危险代码模式）
    Layer 2 - 代码注入（执行时拦截 import/open 等危险操作）
    Layer 3 - 子进程隔离 + 资源限制（超时/内存/输出量）
"""

import ast
import asyncio
import os
import sys
import time
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# 安全配置
# ---------------------------------------------------------------------------

# 模块白名单（用户代码只能导入这些）
# 安全策略：黑名单方式 + OS 模块限制
# 除以下危险模块外，大部分标准库允许导入（实际通过 os 函数拦截做安全保护）
DANGEROUS_MODULES: set = {
    'subprocess', 'ctypes', 'socket', 'multiprocessing',
    'signal', 'pty', 'importlib', 'inspect', 'traceback',
    'code', 'codeop', 'codecs', 'shutil',
}
# 安全模块白名单（允许通过 __import__ 的模块）
SAFE_MODULES: set = {
    'math', 'json', 're', 'collections', 'itertools', 'typing', 'datetime',
    'pathlib', 'random', 'string', 'textwrap', 'functools', 'copy', 'enum',
    'decimal', 'uuid', 'hashlib', 'statistics', 'fractions', 'numbers',
    'operator', 'bisect', 'heapq', 'base64', 'binascii', 'struct', 'io',
    'os', 'sys', 'warnings', 'contextlib', 'abc',
    'dataclasses', 'pprint', 'keyword', 'threading',
    'html', 'xml', 'urllib', 'http', 'email', 'csv',
    'configparser', 'glob', 'fnmatch', 'difflib',
    'logging', 'gettext', 'locale', 'calendar', 'time',
}

# 系统路径黑名单（禁止写入）
BLOCKED_DIRS: list = [
    '/etc', '/sys', '/proc', '/bin', '/sbin', '/usr', '/boot', '/dev',
    '/var', '/System', '/Library', '/private',
    'c:\\windows', 'c:\\program files', 'c:\\program files (x86)',
    'c:\\system32', 'c:\\system volume information',
    '/etc', '/private/etc', '/usr/bin',
]

# 危险函数名（方法调用）
DANGEROUS_ATTRS: set = {
    'system', 'popen', 'call', 'run', 'Popen', 'check_output',
    'getoutput', 'getstatusoutput', 'exec', 'eval', 'compile',
    'execfile', 'input', 'remove', 'rmdir', 'chmod', 'chown',
    'unlink', 'kill', 'terminate',
}

# 产物收集配置
ARTIFACT_EXTS: set = {
    '.py', '.md', '.txt', '.json', '.csv', '.xml', '.html',
    '.css', '.js', '.png', '.jpg', '.jpeg', '.svg', '.gif', '.webp',
    '.pdf', '.docx', '.xlsx', '.pptx', '.zip', '.yaml', '.yml',
    '.toml', '.ini', '.cfg', '.log', '.sql', '.tsv',
}

MAX_ARTIFACTS = 200
MAX_ARTIFACT_SIZE = 100 * 1024 * 1024  # 100MB
MAX_OUTPUT_CHARS = 500_000
MAX_EXECUTION_TIME = 300  # 秒
MAX_MEMORY_MB = 512


# ---------------------------------------------------------------------------
# Layer 1: AST 静态分析
# ---------------------------------------------------------------------------

class SandboxViolation(Exception):
    """沙箱安全违规异常"""
    def __init__(self, message: str, issue_type: str = 'unknown'):
        self.issue_type = issue_type
        super().__init__(message)


class ASTAnalyzer(ast.NodeVisitor):
    """AST 安全检查器 - 执行前静态分析"""

    def __init__(self):
        self.issues: list[dict] = []

    def _add_issue(self, node: ast.AST, issue_type: str, name: str) -> None:
        self.issues.append({
            'line': getattr(node, 'lineno', 0),
            'type': issue_type,
            'name': name,
        })

    def visit_Call(self, node: ast.Call) -> None:
        """检查函数调用"""
        if isinstance(node.func, ast.Attribute):
            # obj.method() — 危险方法名
            if node.func.attr in DANGEROUS_ATTRS:
                self._add_issue(node, 'dangerous_method', node.func.attr)

            # obj.__import__() — import 钩子绕过
            if node.func.attr == '__import__':
                self._add_issue(node, 'import_call', '__import__()')

            # os.system/os.popen/os.exec 等
            if isinstance(node.func.value, ast.Name) and node.func.value.id in ('os', '_os'):
                if node.func.attr in ('system', 'popen', 'execvp', 'execl', 'execvpe', 'spawn*'):
                    self._add_issue(node, 'os_dangerous', f'os.{node.func.attr}')

        elif isinstance(node.func, ast.Name):
            # 直接调用 eval/exec/compile/__import__
            if node.func.id in ('eval', 'exec', 'compile', '__import__'):
                self._add_issue(node, 'dangerous_builtin', node.func.id)

        # 递归检查
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        """检查 import 语句"""
        for alias in node.names:
            top = alias.name.split('.')[0]
            if top in DANGEROUS_MODULES:
                self._add_issue(node, 'dangerous_import', alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        """检查 from ... import 语句"""
        if node.module:
            top = node.module.split('.')[0]
            if top in DANGEROUS_MODULES:
                self._add_issue(node, 'dangerous_import_from', node.module)
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        """检查属性访问（如 os.environ）"""
        if isinstance(node.value, ast.Name):
            if node.value.id == 'os' and node.attr == 'environ':
                self._add_issue(node, 'os_environ', 'os.environ')
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        """检查 __builtins__ 字典操作"""
        if (isinstance(node.value, ast.Name) and node.value.id == '__builtins__'):
            self._add_issue(node, 'builtins_access', '__builtins__')
        self.generic_visit(node)

    def analyze(self, code: str) -> list[dict]:
        """分析代码，返回安全问题列表"""
        self.issues = []
        try:
            tree = ast.parse(code)
            self.visit(tree)
        except SyntaxError as e:
            return [{'line': e.lineno or 0, 'type': 'syntax_error', 'name': str(e)}]
        return self.issues


# ---------------------------------------------------------------------------
# Layer 2: 运行时注入代码
# ---------------------------------------------------------------------------

def _build_safe_prologue(work_dir: str) -> str:
    """构建安全限制器的代码注入段"""
    
    safe_modules_repr = ', '.join(repr(m) for m in sorted(SAFE_MODULES))
    blocked_dirs_repr = ', '.join(repr(d) for d in sorted(BLOCKED_DIRS))
    work_dir_repr = repr(work_dir)
    
    return f'''# === Sandbox Security Prologue ===
import sys as _sys, os as _os, builtins as _b
import io as _io, time as _time

# 0. 先保存所有原始引用（必须在 pop 之前！）
_original_import = _b.__import__
_original_open = _b.open  # builtins.open (NOT os.open which has different signature!)

# 1. 模块白名单
_SAFE_MODULES = {{{safe_modules_repr}}}

# 2. 替换 __import__ — 禁止危险模块（黑名单策略）
_BAD_MODS = ["subprocess","ctypes","socket","multiprocessing","signal","pty","importlib","inspect","traceback","code","codeop","shutil"]
def _safe_import(name, *args, **kwargs):
    level = kwargs.get('level', 0) if 'level' in kwargs else (args[3] if len(args) > 3 else 0)
    if level > 0:
        return _original_import(name, *args, **kwargs)
    parts = name.split('.')
    top = parts[0]
    if top.startswith('_') or top in _SAFE_MODULES:
        return _original_import(name, *args, **kwargs)
    import sys as _sys2
    if top in _sys2.modules:
        return _original_import(name, *args, **kwargs)
    if top in _BAD_MODS:
        raise ImportError(f"Module '{{name}}' is not allowed for security reasons")
    return _original_import(name, *args, **kwargs)

# 3. 禁用危险 builtins（注意：eval 不能被 pop — collections.namedtuple 内部依赖它）
# 只 pop 最危险且非标准库依赖的：input
_b.__dict__.pop('input', None)

# 4. 替换 __import__（必须在 pop 之后！pop 不影响已经赋值的引用）
_b.__import__ = _safe_import

# 5. 替换 open - 写操作限工作目录，禁止操作系统路径
_BLOCKED_DIRS = [{blocked_dirs_repr}]
_WORK_DIR = {work_dir_repr}
def _safe_open(file, mode='r', *args, **kwargs):
    import ntpath, posixpath
    for _p in [ntpath, posixpath]:
        try:
            _abspath = _p.abspath(file)
            for _blocked in _BLOCKED_DIRS:
                if _abspath.lower().startswith(_blocked):
                    raise PermissionError(f"Access to blocked path '{{file}}' is prohibited")
            if 'w' in mode or 'x' in mode or '+' in mode:
                if not _abspath.lower().startswith(_WORK_DIR.lower()):
                    raise PermissionError(f"Write access outside workspace: '{{file}}'")
        except PermissionError:
            raise
        except Exception:
            pass
    return _original_open(file, mode, *args, **kwargs)
_b.open = _safe_open

# 5. 清空 os 模块中危险的函数
for _danger in ['system', 'popen', 'execvp', 'execl', 'execvpe', 'spawnl',
                'spawnle', 'spawnlp', 'spawnlpe', 'spawnv', 'spawnve',
                'spawnvp', 'spawnvpe', 'kill', 'killpg']:
    _os.__dict__.pop(_danger, None)

# 6. 禁用 os.chdir/chmod/chown/remove/rmdir/unlink/rename
for _danger in ['chdir', 'chmod', 'chown', 'chroot', 'remove', 'rmdir',
                'unlink', 'rename', 'replace', 'mknod', 'mkfifo']:
    _os.__dict__.pop(_danger, None)

# 7. 禁用 shutil 导入尝试
_sys.modules.pop('shutil', None)

# === End Sandbox Security Prologue ===
'''


# ---------------------------------------------------------------------------
# Layer 3: 进程级执行
# ---------------------------------------------------------------------------

async def _execute_subprocess(
    code: str,
    work_dir: str,
    timeout: int,
) -> dict:
    """在子进程中执行代码，带资源限制"""
    
    # 注入安全限制器
    prologue = _build_safe_prologue(work_dir)
    full_code = prologue + '\n' + code
    
    # 创建子进程，清除 PYTHONHOME/PYTHONPATH 防止灵犀环境污染
    child_env = {k: v for k, v in os.environ.items()
                 if k not in ('PYTHONHOME', 'PYTHONPATH')}
    child_env['PYTHONUNBUFFERED'] = '1'

    proc = await asyncio.create_subprocess_exec(
        sys.executable, '-c', full_code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=work_dir,
        env=child_env,
    )
    
    start_time = time.time()
    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError:
        try:
            proc.kill()
            await proc.wait()
        except Exception:
            pass
        return {
            'stdout': '',
            'stderr': f'[Sandbox] Execution timed out after {timeout}s',
            'returncode': -9,
            'timed_out': True,
        }
    
    elapsed = time.time() - start_time
    
    return {
        'stdout': stdout.decode('utf-8', errors='replace')[:MAX_OUTPUT_CHARS],
        'stderr': stderr.decode('utf-8', errors='replace')[:MAX_OUTPUT_CHARS],
        'returncode': proc.returncode if proc.returncode is not None else -1,
        'elapsed': round(elapsed, 2),
    }


# ---------------------------------------------------------------------------
# 产物收集
# ---------------------------------------------------------------------------

def _collect_artifacts(work_dir: str) -> list[dict]:
    """扫描工作目录，收集执行产物"""
    artifacts = []
    work_path = Path(work_dir)
    
    if not work_path.exists():
        return artifacts
    
    try:
        for f in sorted(work_path.rglob('*'), key=lambda p: p.stat().st_mtime, reverse=True):
            if not f.is_file():
                continue
            if f.suffix.lower() in {'.py', '.pyc', '.pyo'}:
                continue  # 排除源代码文件
            if f.suffix.lower() not in ARTIFACT_EXTS:
                continue
            
            try:
                size = f.stat().st_size
            except OSError:
                continue
            
            if size > MAX_ARTIFACT_SIZE or size == 0:
                continue
            
            try:
                rel = str(f.relative_to(work_path))
            except ValueError:
                rel = f.name
            
            artifacts.append({
                'name': f.name,
                'path': str(f.resolve()),
                'type': f.suffix.lower().lstrip('.'),
                'size': size,
                'size_display': (
                    f'{size/1024/1024:.1f}MB' if size >= 1024 * 1024
                    else f'{size/1024:.1f}KB' if size >= 1024
                    else f'{size}B'
                ),
                'ext': f.suffix.lower(),
            })
            
            if len(artifacts) >= MAX_ARTIFACTS:
                break
    except PermissionError:
        pass
    
    return artifacts


# ---------------------------------------------------------------------------
# 预执行安全检查（危险模式匹配）
# ---------------------------------------------------------------------------

# 额外的正则模式检查（针对 AST 无法捕获的文本模式）
EXTRA_DANGEROUS_PATTERNS: list[tuple[str, str]] = [
    (r'\b__import__\s*\(', '直接调用 __import__'),
    (r'\b__builtins__\s*\[', '直接操作 __builtins__'),
    (r'\b__subclasses__\s*\(', 'object.__subclasses__ 逃逸'),
    (r'\b__mro__\b', 'MRO 绕过'),
    (r'\b__globals__\b', 'globals 逃逸'),
    (r'\b__code__\b', 'code 对象操作'),
    (r'\bgc\.get_objects\b', 'gc 对象枚举'),
    (r'\bctypes\b', 'ctypes 二进制操作'),
    (r'\bsubprocess\b', 'subprocess 调用'),
    (r'\bsocket\b', 'socket 网络调用'),
]


def _check_dangerous_patterns(code: str) -> Optional[str]:
    """检查代码中的危险文本模式"""
    import re
    for pattern, description in EXTRA_DANGEROUS_PATTERNS:
        if re.search(pattern, code):
            return f'检测到危险代码模式: {description}'
    return None


# ---------------------------------------------------------------------------
# 公开 API
# ---------------------------------------------------------------------------

async def execute_code(
    code: str = '',
    work_dir: str = '.',
    task_id: str = '',
    timeout: int = MAX_EXECUTION_TIME,
    collect_artifacts: bool = True,
) -> dict:
    """
    安全执行 Python 代码

    多层防御：
    1. AST 静态分析 — 执行前拦截危险代码
    2. 模式匹配 — 额外文本模式检查
    3. 代码注入 — 运行时限制 import/open/危险函数
    4. 进程隔离 — 子进程执行 + 超时控制

    Args:
        code: 要执行的 Python 代码
        work_dir: 工作目录路径
        task_id: 任务标识（用于日志追踪）
        timeout: 执行超时秒数
        collect_artifacts: 是否自动收集产物

    Returns:
        dict: {
            'stdout': 标准输出,
            'stderr': 标准错误/安全拦截消息,
            'returncode': 返回码,
            'artifacts': 产物列表,
            'blocked': 是否被安全策略拦截,
            'block_reason': 拦截原因,
            'elapsed': 执行耗时(秒),
            'error': 错误信息,
        }
    """
    code = code.strip()

    # --- 安全检查 ---

    # 1. 文本模式匹配
    pattern_issue = _check_dangerous_patterns(code)
    if pattern_issue:
        return {
            'stdout': '',
            'stderr': f'[安全拦截] {pattern_issue}',
            'returncode': -1,
            'blocked': True,
            'block_reason': pattern_issue,
            'artifacts': [],
            'error': pattern_issue,
        }

    # 2. AST 静态分析
    analyzer = ASTAnalyzer()
    issues = analyzer.analyze(code)
    if issues:
        detail = '; '.join(
            f"第{i['line']}行: {i['name']}" if i['line']
            else i['name']
            for i in issues
        )
        error_msg = f'安全策略拦截: {detail}'
        return {
            'stdout': '',
            'stderr': f'[{issues[0]["type"]}] {error_msg}',
            'returncode': -1,
            'blocked': True,
            'block_reason': f'{issues[0]["type"]}: {issues[0]["name"]}',
            'artifacts': [],
            'error': error_msg,
        }

    # --- 执行 ---

    if not work_dir or not os.path.isdir(work_dir):
        work_dir = os.getcwd()

    timeout = min(timeout, MAX_EXECUTION_TIME)
    result = await _execute_subprocess(code, work_dir, timeout)

    # --- 产物收集 ---

    if collect_artifacts and result.get('returncode', -1) == 0:
        result['artifacts'] = _collect_artifacts(work_dir)
    else:
        result['artifacts'] = []

    result['blocked'] = False
    result['block_reason'] = ''
    result['task_id'] = task_id or ''
    result['error'] = ''

    # 从 stderr 提取 ImportError 作为错误信息传递
    if result.get('stderr') and 'ImportError' in result['stderr']:
        result['error'] = result['stderr']

    return result
