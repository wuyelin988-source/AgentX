@echo off
echo Stopping Agent X...
taskkill /IM electron.exe /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :18721 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5173 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
echo Stopped.
