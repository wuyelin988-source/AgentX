# Agent X - PowerShell virtual environment activation script
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Agent X - Activate Virtual Environment" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Clear PYTHONHOME pollution
Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
Write-Host "[1/3] PYTHONHOME cleared" -ForegroundColor Green

# Activate virtual environment
$venvActivate = Join-Path (Join-Path $PSScriptRoot ".venv") "Scripts/Activate.ps1"
if (Test-Path $venvActivate) {
    & $venvActivate
    Write-Host "[2/3] Virtual environment activated" -ForegroundColor Green
} else {
    Write-Host "[ERROR] Virtual environment not found: $venvActivate" -ForegroundColor Red
    exit 1
}

# Verify
$ver = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
Write-Host "[3/3] Ready - Python $ver" -ForegroundColor Green

Write-Host ""
Write-Host "-------------------------------------------------" -ForegroundColor Yellow
Write-Host "  Available commands:" -ForegroundColor Yellow
Write-Host "    python backend/main.py    Start backend" -ForegroundColor Yellow
Write-Host "    npm run dev               Start full dev environment" -ForegroundColor Yellow
Write-Host "    deactivate                Exit virtual environment" -ForegroundColor Yellow
Write-Host "-------------------------------------------------" -ForegroundColor Yellow
