@echo off
chcp 65001 >nul
title Agent X - 虚拟环境

echo ============================================
echo   Agent X - 激活虚拟环境
echo ============================================
echo.

REM 清除 PYTHONHOME 污染
set PYTHONHOME=
echo [1/3] PYTHONHOME 已清除

REM 激活虚拟环境
call "%~dp0.venv\Scripts\activate.bat"
echo [2/3] 虚拟环境已激活

REM 验证
python -c "import sys; print(f'  Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
echo [3/3] 环境就绪

echo.
echo -------------------------------------------------
echo  可用命令:
echo    python backend\main.py    启动后端
echo    npm run dev               启动完整开发环境
echo    deactivate                退出虚拟环境
echo -------------------------------------------------
echo.

cmd /k
