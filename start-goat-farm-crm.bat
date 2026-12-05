@echo off
title Goat Farm CRM & ERP
echo ========================================================
echo   Goat Farm Management CRM ^& ERP - Local Windows Launch
echo ========================================================

cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo Applying database migrations...
.venv\Scripts\alembic.exe upgrade head

if not exist "..\frontend\dist\index.html" (
    echo Building frontend production bundle...
    cd /d "%~dp0frontend"
    call npm.cmd install
    call npm.cmd run build
    cd /d "%~dp0backend"
)

echo Starting Goat Farm CRM server at http://localhost:8000 ...
start "" "http://localhost:8000"
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
pause
