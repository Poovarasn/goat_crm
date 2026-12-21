"""Factory reset: back everything up, then erase all farm data except user accounts."""
import logging
import sqlite3
import zipfile
from pathlib import Path

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base
from app.models.entities import Farm, User
from app.repositories.audit import log_audit
from app.services.bootstrap import DEFAULT_FARM, bootstrap_defaults
from app.tasks.scheduler import create_sqlite_backup

logger = logging.getLogger("goatfarm.factory_reset")

# Users survive a reset, and every user row points at a farm row.
KEPT_TABLES = {"users", "farms"}


class BackupVerificationError(RuntimeError):
    pass


def uploads_archive_for(db_backup: Path) -> Path:
    return db_backup.with_suffix(".uploads.zip")


def _count_rows(db: Session) -> dict[str, int]:
    return {
        table.name: db.execute(select(func.count()).select_from(table)).scalar_one()
        for table in Base.metadata.sorted_tables
    }


def _verify_db_backup(backup: Path, expected: dict[str, int]) -> None:
    conn = sqlite3.connect(str(backup))
    try:
        if conn.execute("PRAGMA integrity_check;").fetchone()[0] != "ok":
            raise BackupVerificationError("Backup failed its integrity check.")
        for table, count in expected.items():
            saved = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            if saved != count:
                raise BackupVerificationError(f"Backup of {table} is incomplete ({saved} of {count} rows).")
    finally:
        conn.close()


def _backup_uploads(archive: Path) -> list[Path]:
    """Zip every uploaded file and return exactly the files that were saved."""
    files = [p for p in settings.UPLOAD_DIR.rglob("*") if p.is_file()]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(path, path.relative_to(settings.UPLOAD_DIR).as_posix())
    with zipfile.ZipFile(archive) as zf:
        if zf.testzip() is not None or len(zf.namelist()) != len(files):
            raise BackupVerificationError("Backup of uploaded files is incomplete.")
    return files


def restore_uploads(db_backup: Path) -> int:
    """Put back the uploaded files saved with a factory-reset backup, if it has any."""
    archive = uploads_archive_for(db_backup)
    if not archive.exists():
        return 0
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(settings.UPLOAD_DIR)
        return len(zf.namelist())


def factory_reset(db: Session, admin: User) -> dict:
    admin_id = admin.id
    db.rollback()
    # Hold the write lock from backup to commit, so no record can be added in between and lost.
    db.execute(text("BEGIN IMMEDIATE"))
    backup = None
    try:
        counts = _count_rows(db)
        backup = create_sqlite_backup(prefix="factory_reset")
        _verify_db_backup(backup, counts)
        saved_files = _backup_uploads(uploads_archive_for(backup))

        for table in reversed(Base.metadata.sorted_tables):
            if table.name not in KEPT_TABLES:
                db.execute(table.delete())
        blank_farm = {c.name: None for c in Farm.__table__.columns if c.nullable}
        db.execute(update(Farm).values({**blank_farm, **DEFAULT_FARM}))
        db.expire_all()

        deleted_rows = sum(n for name, n in counts.items() if name not in KEPT_TABLES)
        log_audit(
            db,
            action="FACTORY_RESET",
            entity_type="system",
            user=db.get(User, admin_id),
            details={"backup": backup.name, "deleted_rows": deleted_rows, "uploaded_files": len(saved_files)},
        )
        bootstrap_defaults(db)  # recreates default settings and commits everything above
    except Exception:
        db.rollback()
        if backup is not None:
            uploads_archive_for(backup).unlink(missing_ok=True)
            backup.unlink(missing_ok=True)
        raise

    # Files go last: they cannot be rolled back.
    undeleted = 0
    for path in saved_files:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            undeleted += 1
            logger.warning("Could not delete %s: %s", path, exc)

    return {
        "backup_file": backup.name,
        "deleted_rows": deleted_rows,
        "deleted_files": len(saved_files) - undeleted,
        "undeleted_files": undeleted,
        "users_kept": counts["users"],
    }
