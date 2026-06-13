@echo off
chcp 65001 >nul

:: Fix: 灵犀(WPS Lingxi)会设置 PYTHONHOME 指向其 Python 3.12 环境,
:: 导致本项目 .venv 的 Python 3.13 因 SRE MAGIC 不匹配而崩溃。
:: 必须在启动任何 Python 前清除这两个变量。
set PYTHONHOME=
set PYTHONPATH=

echo ========================================
echo   Agent X - Local AI Desktop Agent
echo ========================================
echo.

:: Kill old processes
taskkill /IM electron.exe /F >nul 2>&1
timeout /t 1 /nobreak >nul

:: Check Python backend
echo [1/3] Starting Python backend...
start "AgentX-Backend" cmd /c "cd /d %~dp0backend && python main.py --port 18721"
echo       Backend: http://localhost:18721

:: Wait for backend
timeout /t 3 /nobreak >nul

:: Start Vite (if Node version compatible)
echo [2/3] Starting Vite dev server...
:: Note: If Node v24 causes vite-plugin-electron issues, 
:: the app loads from pre-built dist/ instead
start "AgentX-Vite" cmd /c "cd /d %~dp0 && npx vite --config vite.dev.config.mjs"
timeout /t 5 /nobreak >nul

:: Start Electron pointing to Vite or dist
echo [3/3] Starting Electron...
start "" "%~dp0node_modules\electron\dist\electron.exe" "%~dp0dist-electron\main.js" --no-sandbox

echo.
echo Agent X started! If the window is blank, check:
echo   1. Backend running: http://localhost:18721
echo   2. Vite running:   http://localhost:5173
echo   3. Electron logs in terminal windows
echo.
echo To stop: close the Electron window + terminal windows
echo.