# Complete Goat Farm Management CRM & ERP

A local-first, production-ready Goat Farm Management CRM & ERP built with **Python (FastAPI + SQLAlchemy 2.0 + Alembic + SQLite + APScheduler + ReportLab + OpenPyXL)** and **React + TypeScript + Vite + Tailwind CSS + shadcn/ui + Recharts**.

Designed for **200 goats initially** and indexed/paginated to scale cleanly to **1,000+ goats per season** and **10,000+ goat records**, with zero mandatory cloud dependency and seamless future migration to PostgreSQL & cloud hosting.

---

## 1. Windows Installation & One-Click Startup

### Prerequisites
- Windows 10 / 11
- Python 3.11+ (`python --version`)
- Node.js 20+ (`node --version`) — needed only if rebuilding the frontend

### Quick Launch (One-Click)
Double-click `d:\crm\start-goat-farm-crm.bat` (or run it from Command Prompt / PowerShell):
1. Creates `backend\.venv` and installs `backend\requirements.txt` if not already installed.
2. Runs Alembic migrations (`alembic upgrade head`) against `d:\crm\data\goat_farm.db`.
3. Builds `frontend\dist` if missing.
4. Starts the FastAPI server at `http://localhost:8000` (which serves both the REST API `/api/v1/...`, Swagger UI at `/docs`, and the React SPA).

### Development Mode
Run `d:\crm\start-dev.bat` to launch:
- FastAPI backend on `http://localhost:8000` (`--reload`)
- Vite frontend dev server on `http://localhost:5173` (proxying `/api` and `/uploads` to `:8000`)

### Windows Startup Option (for Background Reminders)
Scheduled background reminders (vaccinations, deworming, liver tonic, maturity checks, payment follow-ups, daily auto-backups) run via APScheduler **while the local CRM application is running**.
To launch automatically minimized on Windows sign-in, run:
```powershell
powershell -ExecutionPolicy Bypass -File d:\crm\install-windows-startup.ps1
```

---

## 2. Default Accounts & Sample Data

- **Admin Account**: `admin` / `Admin@123` (full access: users, settings, OAuth, backup/restore, capacity override)
- **Normal User Account**: `staff` / `Staff@123` (daily operations: goats, purchases, weights, health, expenses, sales, invoices, reports)

On first launch, the application automatically seeds **200 sample goats across 10 cages and 2 seasons** (plus sample purchases, weight histories, medical schedules, expenses, customers, suppliers, sales, invoices, and reminders). All sample rows are flagged with `is_sample = true` and can be deleted cleanly with one click in **Settings -> Sample Data -> Delete All Sample Data**.

---

## 3. Architecture & Documentation

- API Swagger Documentation: `http://localhost:8000/docs`
- [Google OAuth, Gmail, Meta (FB/IG) & WhatsApp Setup](docs/INTEGRATIONS_SETUP.md)
- [Database Backup, Restore & Cloud/PostgreSQL Migration Guide](docs/BACKUP_AND_CLOUD_MIGRATION.md)
- [Farm Operator & Admin User Manual](docs/USER_MANUAL.md)
