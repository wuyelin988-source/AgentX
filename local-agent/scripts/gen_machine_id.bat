@echo off
chcp 65001 >nul 2>&1
title Agent X — 获取机器码

echo.
echo   ============================================================
echo     Agent X 机器码
echo   ============================================================
echo.
echo   正在生成机器码...

:: 用主板 UUID + 主机名 + 用户名生成唯一机器码
for /f "tokens=*" %%a in ('wmic csproduct get uuid /value ^| find "="') do set %%a >nul 2>&1
for /f "tokens=*" %%a in ('hostname') do set HOST=%%a

set MACHINE_ID=%UUID%%HOST%%USERNAME%
:: 取 MD5 前 16 位作为机器码
for /f "tokens=*" %%a in ('powershell -Command "[BitConverter]::ToString([Security.Cryptography.MD5]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes('%MACHINE_ID%'))).Replace('-','').Substring(0,16).ToUpper()"') do set CODE=%%a

echo.
echo   ============================================================
echo    你的机器码: %CODE%
echo   ============================================================
echo.
echo   把上面这串机器码发给管理员获取授权文件。
echo.
pause
