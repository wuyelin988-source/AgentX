@echo off
chcp 65001 >nul 2>&1
title Agent X — 构建 Python 后端

:: 清除 WPS 灵犀的 PYTHONHOME，否则会和 .venv 冲突
set PYTHONHOME=
set PYTHONPATH=

echo.
echo   ============================================================
echo     Agent X Backend — PyInstaller 打包
echo   ============================================================
echo.

cd /d "%~dp0backend"

:: 1. Check PyInstaller
echo   [1/3] 检查 PyInstaller...
.venv\Scripts\pip show pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo   正在安装 PyInstaller...
    .venv\Scripts\pip install pyinstaller
)
echo   PyInstaller ✓

:: 2. Build
echo.
echo   [2/3] 开始打包（可能需要 2-5 分钟）...
.venv\Scripts\python -m PyInstaller main.spec --distpath "../release" --workpath "../build/pyinstaller" --noconfirm
if %ERRORLEVEL% neq 0 (
    echo.
    echo   [错误] PyInstaller 打包失败
    pause
    exit /b 1
)
echo   打包完成 ✓

:: 3. Verify
echo.
echo   [3/3] 验证产物...
if exist "..\release\agentx-backend.exe" (
    for %%A in ("..\release\agentx-backend.exe") do echo    agentx-backend.exe   %%A   %%~zA bytes
    echo.
    echo   ============================================================
    echo    Python 后端已打包为独立 exe
    echo    位置: release\agentx-backend.exe
    echo.
    echo    现在可以运行 npm run build 打包整个桌面应用
    echo   ============================================================
) else (
    echo   [错误] 产物未生成，请检查上方错误信息
)
echo.
pause
