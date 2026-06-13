# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for Agent X Backend
打包 backend/main.py 为独立 Windows exe（无需安装 Python）
"""
import sys
from pathlib import Path

block_cipher = None

# backend 目录
BACKEND_DIR = Path(SPECPATH)  # SPECPATH = spec 文件所在目录

# 收集所有技能脚本
skill_datas = []
skills_dir = BACKEND_DIR / 'skills' / 'builtin'
if skills_dir.exists():
    for skill in skills_dir.iterdir():
        if skill.is_dir():
            scripts_dir = skill / 'scripts'
            if scripts_dir.exists():
                dst = f'skills/builtin/{skill.name}/scripts'
                skill_datas.append((str(scripts_dir), dst))
            # 也收集 references 和 template 目录
            for sub in ['references', 'template']:
                sub_dir = skill / sub
                if sub_dir.exists():
                    dst = f'skills/builtin/{skill.name}/{sub}'
                    skill_datas.append((str(sub_dir), dst))

a = Analysis(
    [str(BACKEND_DIR / 'main.py')],
    pathex=[str(BACKEND_DIR)],
    binaries=[],
    datas=[
        # .env 模板
        (str(BACKEND_DIR / '.env.example'), '.'),
        # skills 目录（SKILL.md 文件 + 资源）
        *[(str(s), '.') for s in skills_dir.rglob('*.md')],
        *[(str(s), str(s.relative_to(BACKEND_DIR).parent)) for s in skills_dir.rglob('*.txt')],
        *[(str(s), str(s.relative_to(BACKEND_DIR).parent)) for s in skills_dir.rglob('*.json')],
        *[(str(s), str(s.relative_to(BACKEND_DIR).parent)) for s in skills_dir.rglob('*.js')],
        *skill_datas,
        # 收集所有 Python 脚本（排除 __pycache__）
        *[(str(s), str(s.relative_to(BACKEND_DIR).parent))
          for s in BACKEND_DIR.rglob('*.py')
          if '__pycache__' not in str(s) and str(s.resolve()) != Path(SPECPATH).resolve()],
    ],
    hiddenimports=[
        'fastapi', 'uvicorn', 'uvicorn.logging', 'uvicorn.loops', 'uvicorn.protocols',
        'starlette', 'starlette.routing', 'pydantic',
        'httpx', 'requests',
        'python_multipart', 'websockets',
        'sqlite3', 'hashlib', 'logging', 'asyncio',
        'pathlib', 'shutil', 'subprocess', 'platform',
        'yaml', 're', 'json', 'os', 'sys', 'time', 'uuid',
        'services', 'services.agent_loop', 'services.skill_executor',
        'services.skill_loader', 'services.llm', 'services.sandbox',
        'services.task_manager', 'services.memory_service',
        'services.knowledge_base', 'services.mcp_adapter',
        'services.cron_scheduler', 'services.browser_runtime',
        'services.desktop_automation', 'services.search_service',
        'services.node_service', 'services.pip_service',
        'services.image_service', 'services.stt_service',
        'services.system_monitor', 'services.browser_service',
        'services.wps_collab_service', 'services.market_data',
        'services.lx_workflow', 'services.web_search',
        'routes', 'routes.chat', 'routes.models', 'routes.skills',
        'routes.image', 'routes.stt', 'routes.node', 'routes.search',
        'routes.system', 'routes.pip_route', 'routes.desktop',
        'routes.wps_collab', 'routes.export',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'matplotlib', 'numpy', 'scipy', 'pandas',
        'PIL', 'cv2', 'tensorflow', 'torch',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='agentx-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # 后端服务显示控制台便于调试
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(BACKEND_DIR / '..' / 'build' / 'icon.png') if (BACKEND_DIR / '..' / 'build' / 'icon.png').exists() else None,
)
