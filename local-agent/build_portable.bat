@echo off
chcp 65001 >nul 2>&1
title Agent X — 打包便携版

echo.
echo   ============================================================
echo     Agent X 便携版打包 — U 盘即插即用
echo   ============================================================
echo.

set PORTABLE_DIR=%~dp0portable

:: Step 1: Build backend exe
echo   [1/3] 打包 Python 后端...
if not exist "release\agentx-backend.exe" (
    call build_backend.bat
    if %ERRORLEVEL% neq 0 (
        echo   [错误] 后端打包失败
        pause
        exit /b 1
    )
)
echo   后端 exe 就绪 ✓

:: Step 2: Build frontend + Electron
echo   [2/3] 打包前端 + Electron...
call npm run build
if %ERRORLEVEL% neq 0 (
    echo   [错误] 前端打包失败
    pause
    exit /b 1
)
echo   前端打包完成 ✓

:: Step 3: Assemble portable package
echo   [3/3] 组装便携包...
if exist "%PORTABLE_DIR%" rd /s /q "%PORTABLE_DIR%"
mkdir "%PORTABLE_DIR%"

:: 复制 Electron 打包后的 win-unpacked 目录
xcopy "release\win-unpacked\*" "%PORTABLE_DIR%\" /E /Y /Q >nul
:: 复制便携版启动器
copy "portable.bat" "%PORTABLE_DIR%\" /Y >nul

echo.
echo   ============================================================
echo   便携包已生成: portable\
echo.
echo   把这个目录拷到 U 盘根目录，双击 portable.bat 即可使用。
echo   所有数据（对话/配置/记忆）存储在 U 盘的 data\ 目录。
echo   ============================================================
echo.
pause
