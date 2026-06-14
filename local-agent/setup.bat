@echo off
chcp 65001 >nul
echo ============================================
echo   Agent X - 环境初始化工具
echo ============================================
echo.

:: 检查 Node.js
where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Node.js，请从 https://nodejs.org 安装 ^>=18 版本
    pause
    exit /b 1
)
for /f "tokens=2 delims=v." %%a in ('node --version') do set nodever=%%a
echo [✓] Node.js v%nodever%+

:: 检查 Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请从 https://python.org 安装 ^>=3.10 版本
    pause
    exit /b 1
)
python --version
echo [✓] Python 可用

:: 创建虚拟环境
echo.
echo [1/4] 创建 Python 虚拟环境...
if not exist "backend\.venv" (
    python -m venv backend\.venv
    if %errorlevel% neq 0 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
    echo [✓] 虚拟环境已创建
) else (
    echo [○] 虚拟环境已存在，跳过
)

:: 安装后端依赖
echo.
echo [2/4] 安装后端依赖...
call backend\.venv\Scripts\activate.bat
pip install -r backend\requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [警告] 部分依赖安装可能失败，请检查输出
) else (
    echo [✓] 后端依赖安装完成
)

:: 创建 .env（如不存在）
echo.
echo [3/4] 配置环境变量...
if not exist "backend\.env" (
    copy backend\.env.example backend\.env
    echo [✓] .env 模板已创建（请按需编辑）
) else (
    echo [○] .env 已存在，跳过
)

:: 安装前端依赖
echo.
echo [4/4] 安装前端依赖...
call npm install
if %errorlevel% neq 0 (
    echo [错误] npm install 失败
    pause
    exit /b 1
)
echo [✓] 前端依赖安装完成

echo.
echo ============================================
echo  环境初始化完成！
echo.
echo  启动方法：
echo    npm run dev
echo  或双击 start.bat
echo ============================================
pause
