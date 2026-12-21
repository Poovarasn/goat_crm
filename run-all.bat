@echo off
setlocal
title Goat Farm CRM - Run All
set "ROOT=%~dp0"

where python >nul 2>nul || (echo Python is not installed or not on PATH. & pause & exit /b 1)
where node >nul 2>nul || (echo Node.js is not installed or not on PATH. & pause & exit /b 1)

echo [1/4] Checking packages...
cd /d "%ROOT%backend"
if not exist ".venv\Scripts\uvicorn.exe" (
    python -m venv .venv || goto :failed
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :failed
)
cd /d "%ROOT%frontend"
if not exist "node_modules" (
    call npm.cmd install || goto :failed
)
cd /d "%ROOT%whatsapp-bridge"
if not exist "node_modules" (
    call npm.cmd install || goto :failed
)

echo [2/4] Updating database...
cd /d "%ROOT%backend"
.venv\Scripts\alembic.exe upgrade head || goto :failed

echo [3/4] Starting backend, frontend and WhatsApp bridge...
call :backend_running && (echo   Backend is already running or starting on port 8000, skipping.) || start "GoatFarm Backend" /D "%ROOT%backend" cmd /k ".venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
call :running 8002 && (echo   WhatsApp is already running on port 8002, skipping.) || start "GoatFarm WhatsApp" /D "%ROOT%whatsapp-bridge" cmd /k "npm.cmd start"
call :running 5173 && (echo   Frontend is already running on port 5173, skipping.) || start "GoatFarm Frontend" /D "%ROOT%frontend" cmd /k "npm.cmd run dev"

echo [4/4] Waiting for the app to be ready...
curl.exe -s -o nul --retry 60 --retry-delay 1 --retry-all-errors http://127.0.0.1:8000/docs || goto :failed
curl.exe -s -o nul --retry 60 --retry-delay 1 --retry-all-errors http://localhost:5173 || goto :failed
start "" "http://localhost:5173"
echo Ready: http://localhost:5173
echo To stop the app, close the three GoatFarm windows.
exit /b 0

:failed
echo.
echo Something failed. Read the error above or in the GoatFarm windows.
pause
exit /b 1

:running
netstat -ano -p TCP | findstr /R /C:":%1 .*LISTENING" >nul && exit /b 0
netstat -ano -p TCPv6 | findstr /R /C:":%1 .*LISTENING" >nul && exit /b 0
exit /b 1

:backend_running
call :running 8000 && exit /b 0
rem The port opens only after startup finishes, so also look for the process.
powershell.exe -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'uvicorn.exe' -and $_.CommandLine -like '*--port 8000*' }) { exit 0 } else { exit 1 }"
exit /b %errorlevel%
