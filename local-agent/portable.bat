@echo off
chcp 65001 >nul 2>&1
title Agent X (Portable)

set "AGENT_DIR=%~dp0"
set "BACKEND_EXE=%~dp0agentx-backend.exe"
set "FRONTEND_EXE=%~dp0Agent X.exe"
set "DATA_DIR=%~dp0data"
set "LOG_FILE=%~dp0portable.log"

echo [%date% %time%] Starting Agent X Portable... > "%LOG_FILE%"

if not exist "%BACKEND_EXE%" (
    echo Error: agentx-backend.exe not found >> "%LOG_FILE%"
    echo Error: agentx-backend.exe not found
    pause
    exit /b 1
)
if not exist "%FRONTEND_EXE%" (
    echo Error: Agent X.exe not found >> "%LOG_FILE%"
    echo Error: Agent X.exe not found
    pause
    exit /b 1
)

if not exist "%DATA_DIR%" mkdir "%DATA_DIR%"

echo [%date% %time%] Starting backend... >> "%LOG_FILE%"
start "AgentX-Backend" /B "%BACKEND_EXE%" --port 18721 --agent-dir "%DATA_DIR%" >> "%LOG_FILE%" 2>&1

echo Starting backend, please wait...
set READY=0
for /L %%i in (1,1,30) do (
    if !READY!==0 (
        timeout /t 1 /nobreak >nul
        powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://localhost:18721/api/health -UseBasicParsing -TimeoutSec 2 } catch {}" >nul 2>&1
        if !errorlevel!==0 set READY=1
    )
)

if "%READY%"=="0" (
    echo [%date% %time%] Backend failed >> "%LOG_FILE%"
    echo Backend startup failed. Check portable.log
    pause
    exit /b 1
)

echo [%date% %time%] Backend ready >> "%LOG_FILE%"

echo [%date% %time%] Starting frontend... >> "%LOG_FILE%"
start "" "%FRONTEND_EXE%"

echo [%date% %time%] Frontend launched >> "%LOG_FILE%"
echo Agent X started. You can close this window.
echo If issues, check portable.log

timeout /t 10 /nobreak >nul
exit
