@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
title Agent X (Electron DEBUG)

if defined PYTHONHOME set "PYTHONHOME="
if defined PYTHONPATH set "PYTHONPATH="

set "AGENT_DIR=%~dp0"
if "%AGENT_DIR:~-1%"=="\" set "AGENT_DIR=%AGENT_DIR:~0,-1%"

set "READY_FILE=%AGENT_DIR%\.ready"
set "PORT=18721"
set "LOG_FILE=%AGENT_DIR%\portable.log"

echo [%date% %time%] DEBUG AGENT_DIR=%AGENT_DIR% > "%LOG_FILE%"

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%PORT%" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul

echo DEBUG Starting exe...
if exist "%READY_FILE%" del "%READY_FILE%" >nul 2>&1
start "" /B "%AGENT_DIR%\agentx-backend.exe" --port %PORT% --agent-dir %AGENT_DIR% >nul 2>&1

echo DEBUG Waiting for .ready...
set WAIT_SEC=0

:wait_ready
timeout /t 1 /nobreak >nul
set /a WAIT_SEC+=1
if !WAIT_SEC! GEQ 30 goto timeout
if not exist "%READY_FILE%" goto wait_ready

echo DEBUG .ready found at !WAIT_SEC!s
echo [%date% %time%] Backend ready !WAIT_SEC!s >> "%LOG_FILE%"

echo DEBUG Launching Electron...
start "" "%AGENT_DIR%\Agent X.exe"
echo [%date% %time%] Electron launched >> "%LOG_FILE%"

echo DEBUG Entering monitor...
:monitor
timeout /t 5 /nobreak >nul
goto monitor

:timeout
echo [%date% %time%] Timeout >> "%LOG_FILE%"
pause
exit /b 1
