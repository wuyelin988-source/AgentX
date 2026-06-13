@echo off
chcp 65001 >nul 2>&1
title Agent X Watchdog (Backend Guardian)

:: ============================================================
:: Agent X Watchdog — 后端守护进程
:: 监控后端端口，崩溃自动重启，记录日志
:: 用法：双击运行，最小化到后台
:: ============================================================

set BACKEND_PORT=18721
set AGENTX_ROOT=E:\lingxifuz\local-agent
set CHECK_INTERVAL=15
set LOG_DIR=%AGENTX_ROOT%\logs
set MAX_RESTARTS_PER_HOUR=10

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
set LOG_FILE=%LOG_DIR%\watchdog.log

echo [%date% %time%] Watchdog started (port=%BACKEND_PORT%, interval=%CHECK_INTERVAL%s) >> "%LOG_FILE%"

:: Restart counter (reset every hour)
set RESTART_COUNT=0
set RESTART_WINDOW_START=%time%

:loop

:: Check if backend port is listening
netstat -ano | findstr ":%BACKEND_PORT%.*LISTENING" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    :: Rate limit: max restarts per hour
    call :check_rate_limit
    if %RATE_LIMITED% equ 1 (
        echo [%date% %time%] FATAL: Restart rate limit reached (%MAX_RESTARTS_PER_HOUR%/hour). Waiting 5min... >> "%LOG_FILE%"
        timeout /t 300 /nobreak >nul
        set RESTART_COUNT=0
        goto :loop
    )

    echo [%date% %time%] CRASH: Backend port %BACKEND_PORT% not responding. Restarting... >> "%LOG_FILE%"

    :: Kill any zombie processes on that port
    for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":%BACKEND_PORT%"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    timeout /t 3 /nobreak >nul

    :: Start backend using virtual environment Python
    cd /d "%AGENTX_ROOT%"
    if exist ".venv\Scripts\python.exe" (
        echo [%date% %time%] INFO: Starting backend with .venv Python... >> "%LOG_FILE%"
        start "AgentX Backend" /MIN .venv\Scripts\python.exe backend\main.py --port %BACKEND_PORT%
    ) else (
        echo [%date% %time%] INFO: Starting backend with system Python... >> "%LOG_FILE%"
        start "AgentX Backend" /MIN python backend\main.py --port %BACKEND_PORT%
    )

    set /a RESTART_COUNT+=1
    echo [%date% %time%] INFO: Backend restarted (count #%RESTART_COUNT% this window) >> "%LOG_FILE%"

    :: Give backend time to start before next check
    timeout /t 10 /nobreak >nul
)

:: Wait before next check
timeout /t %CHECK_INTERVAL% /nobreak >nul
goto :loop


:check_rate_limit
set RATE_LIMITED=0
:: Extract current hour from time
set CURRENT_HOUR=%time:~0,2%
set WINDOW_HOUR=%RESTART_WINDOW_START:~0,2%
:: Remove leading space if any
if "%CURRENT_HOUR:~0,1%"==" " set CURRENT_HOUR=0%CURRENT_HOUR:~1,1%
if "%WINDOW_HOUR:~0,1%"==" " set WINDOW_HOUR=0%WINDOW_HOUR:~1,1%

if not "%CURRENT_HOUR%"=="%WINDOW_HOUR%" (
    :: New hour, reset counter
    set RESTART_COUNT=0
    set RESTART_WINDOW_START=%time%
)
if %RESTART_COUNT% geq %MAX_RESTARTS_PER_HOUR% set RATE_LIMITED=1
exit /b
