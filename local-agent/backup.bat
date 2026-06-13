@echo off
chcp 65001 >nul 2>&1
title Agent X — 一键备份

echo.
echo   ============================================================
echo     Agent X 数据备份
echo   ============================================================
echo.

set SOURCE=%USERPROFILE%\.local-agent
set BACKUP_DIR=%USERPROFILE%\Desktop\AgentX-备份-%date:~0,4%%date:~5,2%%date:~8,2%

if not exist "%SOURCE%" (
    echo   [错误] 找不到数据目录: %SOURCE%
    echo   请先启动一次 Agent X，数据目录会自动创建。
    pause
    exit /b 1
)

echo   数据目录: %SOURCE%
echo   备份位置: %BACKUP_DIR%
echo.

choice /c yn /m "确认备份？[Y/N]"
if %ERRORLEVEL% neq 1 exit /b 0

echo.
echo   [1/4] 备份 API Key 和模型配置...
xcopy "%SOURCE%\model_configs.json" "%BACKUP_DIR%\" /Y /Q >nul
xcopy "%SOURCE%\keys\*" "%BACKUP_DIR%\keys\" /Y /Q /I >nul
xcopy "%SOURCE%\auth.token" "%BACKUP_DIR%\" /Y /Q >nul 2>nul

echo   [2/4] 备份对话历史和记忆...
xcopy "%SOURCE%\agent.db" "%BACKUP_DIR%\" /Y /Q >nul 2>nul
xcopy "%SOURCE%\conversation_history.json" "%BACKUP_DIR%\" /Y /Q >nul 2>nul
xcopy "%SOURCE%\USER.md" "%BACKUP_DIR%\" /Y /Q >nul
xcopy "%SOURCE%\memory\*" "%BACKUP_DIR%\memory\" /Y /Q /I /S >nul 2>nul

echo   [3/4] 备份技能和定时任务...
xcopy "%SOURCE%\skills\user\*" "%BACKUP_DIR%\skills\user\" /Y /Q /I /S >nul 2>nul
xcopy "%SOURCE%\cron_tasks.json" "%BACKUP_DIR%\" /Y /Q >nul 2>nul

echo   [4/4] 备份工作区产物...
xcopy "%SOURCE%\workspace\*" "%BACKUP_DIR%\workspace\" /Y /Q /I /S >nul 2>nul

echo.
echo   ============================================================
echo   备份完成！
echo.
echo   备份位置: %BACKUP_DIR%
echo.
echo   重装系统前，把这个文件夹拷到 U 盘/移动硬盘。
echo   重装完双击 restore.bat 即可恢复全部数据。
echo   ============================================================
echo.
pause
