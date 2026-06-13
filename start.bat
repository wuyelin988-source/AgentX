@echo off
chcp 65001 >nul 2>&1
title Agent X - Launcher
color 0A

echo.
echo  ==========================================
echo  ^|          Agent X  v0.2.0              ^|
echo  ^|     LX-like AI Desktop Assistant       ^|
echo  ==========================================
echo  ^|                                        ^|
echo  ^|   [1] Browser Mode - Recommended       ^|
echo  ^|                                        ^|
echo  ^|   [2] Electron Desktop Mode             ^|
echo  ^|                                        ^|
echo  ^|   [0] Exit                             ^|
echo  ^|                                        ^|
echo  ==========================================
echo.

set /p "choice=Select (1/2/0): "

if "%choice%"=="1" (
    call "%~dp0portable_web.bat"
    exit /b
)
if "%choice%"=="2" (
    if exist "%~dp0AgentX-Electron\portable.bat" (
        pushd "%~dp0AgentX-Electron"
        call "%~dp0AgentX-Electron\portable.bat"
        popd
    ) else (
        echo AgentX-Electron directory not found
        pause
    )
    exit /b
)
if "%choice%"=="0" exit /b

echo Invalid choice
pause
