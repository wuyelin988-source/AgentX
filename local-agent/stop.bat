@echo off
chcp 65001 >nul 2>&1
title Stop Agent X
echo Stopping Agent X services...

:: Kill processes on port 18721 (backend)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":18721.*LISTENING" 2^>nul') do (
    taskkill /F /PID %%a >nul 2>&1
    echo   Killed backend PID %%a
)

:: Kill processes on port 5173 (frontend)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173.*LISTENING" 2^>nul') do (
    taskkill /F /PID %%a >nul 2>&1
    echo   Killed frontend PID %%a
)

:: Kill any lingering electron
taskkill /F /IM electron.exe >nul 2>&1
echo.
echo Agent X stopped.
pause
