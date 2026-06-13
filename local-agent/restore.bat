@echo off
chcp 65001 >nul 2>&1
title Agent X — 一键恢复

echo.
echo   ============================================================
echo     Agent X 数据恢复
echo   ============================================================
echo.

set DEST=%USERPROFILE%\.local-agent

:: 尝试找最近的备份
set BACKUP_SRC=
for /f "tokens=*" %%a in ('dir /b /ad /on "%USERPROFILE%\Desktop\AgentX-备份-*" 2^>nul') do set BACKUP_SRC=%USERPROFILE%\Desktop\%%a

if "%BACKUP_SRC%"=="" (
    echo   未在桌面找到备份文件夹。
    echo.
    echo   请把备份文件夹（AgentX-备份-日期）放到桌面，
    echo   或者直接拖拽备份文件夹到这里：
    echo.
    set /p BACKUP_SRC="备份路径: "
    if not exist "!BACKUP_SRC!" (
        echo   [错误] 路径不存在
        pause
        exit /b 1
    )
)

echo   备份来源: %BACKUP_SRC%
echo   恢复位置: %DEST%
echo.

choice /c yn /m "确认恢复？这将覆盖当前数据 [Y/N]"
if %ERRORLEVEL% neq 1 exit /b 0

echo.
echo   正在恢复数据...
mkdir "%DEST%" 2>nul

xcopy "%BACKUP_SRC%\*" "%DEST%\" /Y /Q /I /S /H >nul 2>&1

echo.
echo   ============================================================
echo   恢复完成！
echo.
echo   所有对话、技能、API Key、记忆已恢复。
echo   启动 Agent X 即可继续使用。
echo   ============================================================
echo.
pause
