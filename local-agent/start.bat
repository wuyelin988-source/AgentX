@echo off
chcp 65001 >nul 2>&1

:: Fix: 灵犀(WPS Lingxi)会设置 PYTHONHOME 指向其 Python 3.12 环境,
:: 导致本项目 .venv 的 Python 3.13 因 SRE MAGIC 不匹配而崩溃。
:: 必须在启动任何 Python 前清除这两个变量。
set PYTHONHOME=
set PYTHONPATH=

chcp 65001 >nul 2>&1
title Agent X (Stable)

echo ================================================================
echo   Agent X - Local AI Desktop Assistant
echo ================================================================
echo.

:: ============================================================
:: Phase 0: Check if already running
:: ============================================================
set BACKEND_PORT=18721
set FRONTEND_PORT=5173

echo [CHECK] Checking if Agent X is already running...

:: Check backend port
netstat -ano | findstr ":%BACKEND_PORT%.*LISTENING" >nul 2>&1
set BACKEND_RUNNING=%ERRORLEVEL%

:: Check frontend port
netstat -ano | findstr ":%FRONTEND_PORT%.*LISTENING" >nul 2>&1
set FRONTEND_RUNNING=%ERRORLEVEL%

if %BACKEND_RUNNING% equ 0 (
    if %FRONTEND_RUNNING% equ 0 (
        echo [OK] Agent X is already running.
        echo   Backend:  http://localhost:%BACKEND_PORT%
        echo   Frontend: http://localhost:%FRONTEND_PORT%
        echo.
        echo No action needed. Close this window.
        pause
        exit /b 0
    )
)

:: If only one is running (dirty state), clean up zombie
if %BACKEND_RUNNING% equ 0 (
    echo [WARN] Backend is running but frontend is not. Cleaning up zombie...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT%.*LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    timeout /t 1 /nobreak >nul
)

if %FRONTEND_RUNNING% equ 0 (
    echo [WARN] Frontend is running but backend is not. Cleaning up zombie...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%FRONTEND_PORT%.*LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    timeout /t 1 /nobreak >nul
)

:: ============================================================
:: Phase 1: Check dependencies
:: ============================================================
echo [DEP] Checking dependencies...

where node >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Node.js not found. Please install Node.js 18+
    pause
    exit /b 1
)

where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

:: ============================================================
:: Phase 2: Install deps if needed
:: ============================================================
if not exist "node_modules\electron\dist\electron.exe" (
    echo [INSTALL] Installing dependencies...
    call npm install
    echo.
)

:: ============================================================
:: Phase 3: Start Agent X
:: ============================================================
echo [START] Starting Agent X (Electron + Vite + Python Backend)...
echo   Frontend: http://localhost:%FRONTEND_PORT%
echo   Backend:  http://localhost:%BACKEND_PORT%
echo.
echo Press Ctrl+C to stop all services.
echo ================================================================
echo.

:: Set log file for crash tracking
set LOG_DIR=%~dp0logs
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
echo [%date% %time%] Agent X started >> "%LOG_DIR%\agentx-startup.log"

:: Start everything via Vite (handles electron + frontend)
call npx vite --config vite.config.ts

:: If we reach here, Vite/Electron exited
echo.
echo [STOP] Agent X has stopped.
echo [%date% %time%] Agent X stopped (exit code: %ERRORLEVEL%) >> "%LOG_DIR%\agentx-startup.log"
pause