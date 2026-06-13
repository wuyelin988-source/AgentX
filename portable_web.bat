@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
title Agent X (Browser)

if defined PYTHONHOME set "PYTHONHOME="
if defined PYTHONPATH set "PYTHONPATH="

set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"

set "BACKEND_PORT=18721"
set "READY_FILE=%BASE_DIR%\.ready"

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT%" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul

set RESTART_COUNT=0

:watchdog
set /a RESTART_COUNT+=1
if !RESTART_COUNT! GEQ 6 (
    echo Backend failed 5 times.
    pause
    exit /b 1
)

echo Starting Agent X backend (attempt !RESTART_COUNT!)...
start "" /B "%BASE_DIR%\agentx-backend.exe" --port %BACKEND_PORT% --agent-dir %BASE_DIR% >nul 2>&1

echo Waiting for backend...
set WAIT_SEC=0

:wait_ready
timeout /t 1 /nobreak >nul
set /a WAIT_SEC+=1
if !WAIT_SEC! GEQ 60 (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT%" ^| findstr "LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    goto watchdog
)
powershell -NoProfile -Command "if (Test-Path '%READY_FILE%') { exit 0 } else { exit 1 }" >NUL 2>&1
if !errorlevel! NEQ 0 goto wait_ready

echo Backend ready!
echo Opening browser...
start http://127.0.0.1:%BACKEND_PORT%

echo.
echo  Agent X running at http://127.0.0.1:%BACKEND_PORT%
echo  Close this window to stop.

:monitor
timeout /t 10 /nobreak >nul
powershell -NoProfile -Command "try{[void][System.Net.WebRequest]::Create('http://localhost:%BACKEND_PORT%/api/health').GetResponse()}catch{exit 1}" >NUL 2>&1
if !errorlevel! NEQ 0 (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT%" ^| findstr "LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    goto watchdog
)
goto monitor
