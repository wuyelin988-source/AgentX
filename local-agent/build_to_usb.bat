@echo off
chcp 65001 >nul 2>&1
title Agent X — 打包到 U 盘

:: 清除 WPS 灵犀的 PYTHONHOME，否则会和 .venv 冲突
set PYTHONHOME=
set PYTHONPATH=

echo.
echo   ============================================================
echo     Agent X 打包到 U 盘
echo     目标: F:\AI项目\AgentX
echo   ============================================================
echo.

set USB_DIR=F:\AI项目\AgentX

:: 检查 U 盘是否存在
if not exist "F:\" (
    echo   [错误] U 盘 F: 未插入
    pause
    exit /b 1
)

:: Step 1: 打包 Python 后端
echo   [1/4] 打包 Python 后端...
if not exist "release\agentx-backend.exe" (
    echo   正在打包...
    call build_backend.bat
    if %ERRORLEVEL% neq 0 (
        echo   [错误] 后端打包失败
        pause
        exit /b 1
    )
)
echo   后端 exe 就绪 ✓

:: Step 2: 打包前端 + Electron
echo.
echo   [2/4] 打包前端 + Electron...
call npm run build
if %ERRORLEVEL% neq 0 (
    echo   [错误] 前端打包失败
    pause
    exit /b 1
)
echo   前端打包完成 ✓

:: Step 3: 创建 U 盘目录
echo.
echo   [3/4] 创建 U 盘目录...
if not exist "%USB_DIR%" mkdir "%USB_DIR%"

:: 复制 Electron 便携版
echo   复制应用文件...
xcopy "release\win-unpacked\*" "%USB_DIR%\" /E /Y /Q >nul 2>&1

:: 复制便携启动器
copy "portable.bat" "%USB_DIR%\" /Y >nul

:: 复制 Python 后端独立 exe
if exist "release\agentx-backend.exe" (
    copy "release\agentx-backend.exe" "%USB_DIR%\" /Y >nul
    echo   后端 exe 已复制 ✓
) else (
    echo   [警告] release\agentx-backend.exe 不存在，请先运行 build_backend.bat
)
echo   文件复制完成 ✓

:: Step 4: 验证
echo.
echo   [4/4] 验证...
if exist "%USB_DIR%\agentx-backend.exe" (
    for %%A in ("%USB_DIR%\agentx-backend.exe") do echo   后端: agentx-backend.exe %%~zA bytes ✓
) else (
    echo   [错误] 后端 exe 未复制成功，请先运行 build_backend.bat
)
if exist "%USB_DIR%\portable.bat" (
    echo   启动器: portable.bat ✓
)
if exist "%USB_DIR%\resources" (
    echo   资源目录: resources\ ✓
)

echo.
echo   ============================================================
echo   打包完成！
echo.
echo   U 盘路径: %USB_DIR%
echo.
echo   使用方法：
echo     1. 插入 U 盘
echo     2. 打开 F:\AI项目\AgentX
echo     3. 双击 portable.bat
echo.
echo   所有数据存储在 F:\AI项目\AgentX\data\
echo   换电脑插上即用，数据跟 U 盘走。
echo   ============================================================
echo.
pause
