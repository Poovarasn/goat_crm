# Database Backup, Restore & Future Cloud Migration Guide

## 1. Local SQLite Storage & Automatic Backup

- **Database Location**: `d:\crm\data\goat_farm.db` (WAL mode with `PRAGMA foreign_keys=ON`).
- **Backup Location**: `d:\crm\backups\`.
- **Automatic Backups**: APScheduler runs `scheduled_backup_job` every 24 hours using SQLite's native online `sqlite3.Connection.backup()` API, ensuring consistent hot backups even while the CRM is actively serving requests. Up to 30 automatic backups are retained by default.

### Manual Backup & Restore
1. Log in as **Admin** and open **Backup & Restore** from the sidebar.
2. Click **Create Manual Backup** to create `goat_farm_manual_YYYYMMDD_HHMMSS.db`.
3. Click **Download** to copy the `.db` file to an external USB drive or cloud storage.
4. To restore, click **Restore** next to a snapshot (or upload a `.db` file via **Restore from .db File**). The system validates SQLite integrity (`PRAGMA integrity_check`) and automatically saves a `pre_restore` snapshot before overwriting the live database.

### Factory Reset (Admin only)
1. Open **Backup & Restore** and click **Factory Reset**.
2. Type `RESET` and confirm.

The system first saves and checks two files in `backups\`: `goat_farm_factory_reset_<date>.db` (database) and `goat_farm_factory_reset_<date>.uploads.zip` (photos and files). It then deletes all farm data and uploads, resets the farm profile and settings, and disconnects social accounts. User accounts and existing backups are kept. If the backup fails, nothing is deleted.

To undo a reset, click **Restore** next to the `factory reset` snapshot. This brings back the database and the uploaded files. WhatsApp must be linked again by scanning the QR code.

---

## 2. Sample Data Removal

The 200 initial goats, 10 cages, 2 seasons, purchases, weights, medical records, expenses, and sales are marked `is_sample = true`.
- Go to **Settings -> Sample Data -> Delete All Sample Data** to remove all sample records without affecting any real records you entered.

---

## 3. Future Cloud & PostgreSQL Migration

The application is built on **SQLAlchemy 2.0 ORM** and **Alembic**, with strict separation between React frontend, FastAPI REST APIs, and database storage.

### Steps to Migrate from Local SQLite to PostgreSQL + Cloud Hosting
1. **Provision PostgreSQL** (e.g., AWS RDS, Supabase, Neon, or self-hosted PostgreSQL 16).
2. **Set Environment Variables** in `backend\.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://user:password@host:5432/goat_farm
   SECRET_KEY=<strong-random-secret>
   ENCRYPTION_KEY=<fernet-key-from-data-.secrets.json>
   FRONTEND_URL=https://your-farm-domain.com
   BACKEND_PUBLIC_URL=https://api.your-farm-domain.com
   ```
3. **Install PostgreSQL Driver**:
   ```bash
   pip install psycopg[binary]
   ```
4. **Apply Schema Migrations**:
   ```bash
   alembic upgrade head
   ```
5. **Migrate Existing Data**: Export tables from SQLite or load via Python/pgloader into the PostgreSQL schema, preserving `ENCRYPTION_KEY` so encrypted OAuth tokens remain readable.
6. **File Storage**: Mount `uploads/` on persistent cloud block storage or swap file save helpers in `purchases.py`, `goats.py`, `expenses.py`, and `social_media.py` to an S3-compatible bucket.
7. **Deploy**: Run FastAPI behind Gunicorn/Uvicorn workers and serve the React `dist/` bundle via Nginx, Cloudflare Pages, or FastAPI static serving.
