@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
title Agent X (Electron)

if defined PYTHONHOME set "PYTHONHOME="
if defined PYTHONPATH set "PYTHONPATH="

set "AGENT_DIR=%~dp0"
if "%AGENT_DIR:~-1%"=="\" set "AGENT_DIR=%AGENT_DIR:~0,-1%"

set "DATA_DIR=%AGENT_DIR%\data"
set "LOG_FILE=%AGENT_DIR%\portable.log"
set "READY_FILE=%AGENT_DIR%\.ready"
set "PORT=18721"

echo [%date% %time%] Agent X Electron starting... > "%LOG_FILE%"
echo AGENT_DIR=%AGENT_DIR% >> "%LOG_FILE%"

if not exist "%DATA_DIR%" mkdir "%DATA_DIR%"

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%PORT%" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul

set RESTART_COUNT=0

:watchdog
set /a RESTART_COUNT+=1
if !RESTART_COUNT! GEQ 6 (
    echo Backend failed 5 times. Check portable.log
    pause
    exit /b 1
)

echo [%date% %time%] Starting backend (attempt !RESTART_COUNT!)... >> "%LOG_FILE%"
echo Starting Agent X backend...

if exist "%READY_FILE%" del "%READY_FILE%" >nul 2>&1

start "" /B "%AGENT_DIR%\agentx-backend.exe" --port %PORT% --agent-dir %AGENT_DIR% >nul 2>&1

echo Waiting for backend...
set WAIT_SEC=0

:wait_ready
timeout /t 1 /nobreak >nul
set /a WAIT_SEC+=1
if !WAIT_SEC! GEQ 60 (
    echo [%date% %time%] Timeout after 60s >> "%LOG_FILE%"
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%PORT%" ^| findstr "LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    goto watchdog
)
powershell -NoProfile -Command "if (Test-Path '%READY_FILE%') { exit 0 } else { exit 1 }" >NUL 2>&1
if !errorlevel! NEQ 0 goto wait_ready

echo [%date% %time%] Backend ready !WAIT_SEC!s >> "%LOG_FILE%"
echo Backend ready.

if exist "%READY_FILE%" del "%READY_FILE%" >nul 2>&1

start "" "%AGENT_DIR%\Agent X.exe"
echo Agent X Electron started.

echo Close this window to stop Agent X.

:monitor
timeout /t 10 /nobreak >nul
powershell -NoProfile -Command "try{[void][System.Net.WebRequest]::Create('http://localhost:%PORT%/api/health').GetResponse()}catch{exit 1}" >NUL 2>&1
if !errorlevel! NEQ 0 (
    echo [%date% %time%] Backend lost, restarting... >> "%LOG_FILE%"
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%PORT%" ^| findstr "LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    goto watchdog
)
goto monitor
