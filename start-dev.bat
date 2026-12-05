@echo off
title Goat Farm CRM & ERP (Dev Mode)
cd /d "%~dp0"
start "GoatFarm Backend" cmd /k "cd /d d:\crm\backend && .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
start "GoatFarm Frontend" cmd /k "set PATH=C:\Program Files\nodejs;%PATH% && cd /d d:\crm\frontend && npm.cmd run dev"
timeout /t 3 >nul
start "" "http://localhost:5173"
