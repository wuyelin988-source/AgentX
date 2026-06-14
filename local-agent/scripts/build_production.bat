@echo off
chcp 65001 >nul
echo ============================================
echo   Agent X - Production Build Script
echo ============================================
echo.

:: Set to production mode
set NODE_ENV=production

:: Check prerequisites
echo [1/5] Checking prerequisites...
where node >nul 2>&1 || ( echo ERROR: Node.js not found. Please install Node.js 18+. && exit /b 1 )
where python >nul 2>&1 || ( echo ERROR: Python not found. Please install Python 3.10+. && exit /b 1 )
echo  ✓ Node.js and Python found

:: Install frontend deps
echo.
echo [2/5] Installing frontend dependencies...
call npm install
if %errorlevel% neq 0 ( echo ERROR: npm install failed && exit /b 1 )
echo  ✓ Frontend dependencies installed

:: Type check
echo.
echo [3/5] Running TypeScript type check...
call npm run typecheck
if %errorlevel% neq 0 ( echo WARNING: TypeScript type check found issues (continuing...) )

:: Lint
echo.
echo [3b/5] Running ESLint...
call npx eslint . --max-warnings=50
if %errorlevel% neq 0 ( echo WARNING: ESLint found issues (continuing...) )

:: Build frontend
echo.
echo [4/5] Building frontend (production mode)...
call npx vite build --config vite.build.config.mjs
if %errorlevel% neq 0 ( echo ERROR: Vite build failed && exit /b 1 )
echo  ✓ Frontend built successfully

:: Build backend (optional PyInstaller)
echo.
echo [5/5] Checking backend build...
if "%SKIP_PYINSTALLER%"=="1" (
    echo  ⏭ Skipping PyInstaller backend build
    echo.
    echo ============================================
    echo   Build Complete!
    echo   Frontend: local-agent/dist/
    echo   Backend:  source mode (run with Python or build with build_backend.bat)
    echo ============================================
    exit /b 0
)

if exist "backend\build_backend.bat" (
    echo Building backend executable with PyInstaller...
    call backend\build_backend.bat
    if %errorlevel% neq 0 ( echo WARNING: Backend build had issues )
) else (
    echo  ⏭ No backend build script found, using Python source mode
)

echo.
echo ============================================
echo   Build Complete!
echo   Frontend: local-agent/dist/
echo   Backend:  source mode (run with Python)
echo ============================================
