@echo off
chcp 65001 >nul 2>&1
title Agent X — 生成授权文件

echo.
echo   ============================================================
echo     Agent X 授权生成器
echo   ============================================================
echo.

set /p MACHINE_CODE="输入同事的机器码: "
set /p PERSON_NAME="同事名字: "

if "%MACHINE_CODE%"=="" (
    echo   [错误] 机器码不能为空
    pause
    exit /b 1
)

:: 用内置密钥签名
set SECRET=AgentX2026InternalUseOnly
set RAW=%MACHINE_CODE%%SECRET%%PERSON_NAME%
for /f "tokens=*" %%a in ('powershell -Command "[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes('%RAW%'))).Replace('-','').Substring(0,32).ToUpper()"') do set SIG=%%a

:: 生成授权文件
set LICENSE_FILE=license_%PERSON_NAME%.key
(
echo {
echo   "machine": "%MACHINE_CODE%",
echo   "name": "%PERSON_NAME%",
echo   "sig": "%SIG%",
echo   "issued": "%date%"
echo }
) > "%LICENSE_FILE%"

echo.
echo   ============================================================
echo   授权文件已生成: %LICENSE_FILE%
echo   ============================================================
echo.
echo   把这个文件发给 %PERSON_NAME%，让他放到:
echo   %%USERPROFILE%%\.local-agent\license.key
echo.
pause
