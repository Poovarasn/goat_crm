import logging
import shutil
import sqlite3
from pathlib import Path
from typing import List
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import encrypt_secret, get_current_user, mask_secret, require_admin
from app.models.entities import ApplicationSetting, AuditLog, Farm, Goat, User
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.farm import FarmOut, FarmUpdate
from app.schemas.operations import FactoryResetRequest, SettingUpdateItem
from app.services.factory_reset import factory_reset, restore_uploads
from app.tasks.scheduler import create_sqlite_backup

router = APIRouter(tags=["Settings & Backup"])
logger = logging.getLogger("goatfarm.settings")


@router.get("/settings/farm", response_model=FarmOut)
def get_farm_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    farm = db.query(Farm).filter(Farm.id == user.farm_id).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm profile not found.")
    return farm


@router.put("/settings/farm", response_model=FarmOut)
def update_farm_profile(
    payload: FarmUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    farm = db.query(Farm).filter(Farm.id == admin.farm_id).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm profile not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(farm, k, v)
    log_audit(db, action="UPDATE_FARM", entity_type="farm", entity_id=farm.id, user=admin)
    db.commit()
    db.refresh(farm)
    return farm


@router.post("/settings/farm/logo")
def upload_farm_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    farm = db.query(Farm).filter(Farm.id == admin.farm_id).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found.")
    ext = Path(file.filename or "logo.png").suffix or ".png"
    fname = f"farm_logo_{uuid4().hex[:6]}{ext}"
    dest = settings.UPLOAD_DIR / "logo" / fname
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    farm.logo_path = f"/uploads/logo/{fname}"
    db.commit()
    return {"logo_path": farm.logo_path}


@router.get("/settings/pricing-defaults")
def get_pricing_defaults(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    keys = {
        "price_per_kg_goat_kid": 550.0,
        "price_per_kg_goat_mature": 500.0,
        "price_per_kg_sheep_kid": 520.0,
        "price_per_kg_sheep_mature": 480.0,
        "price_per_animal_goat_kid": 9000.0,
        "price_per_animal_goat_mature": 12000.0,
        "price_per_animal_sheep_kid": 8500.0,
        "price_per_animal_sheep_mature": 11500.0,
    }
    rows = db.query(ApplicationSetting).filter(ApplicationSetting.key.in_(list(keys.keys()))).all()
    for r in rows:
        try:
            if r.value is not None and str(r.value).strip() != "":
                keys[r.key] = float(r.value)
        except ValueError:
            pass
    return keys


@router.get("/settings")
def list_settings(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    rows = db.query(ApplicationSetting).order_by(ApplicationSetting.category.asc(), ApplicationSetting.key.asc()).all()
    from app.core.security import decrypt_secret

    result = []
    for r in rows:
        display_val = r.value
        if r.is_secret:
            plain = decrypt_secret(r.encrypted_value)
            display_val = mask_secret(plain) or ""
        result.append(
            {
                "key": r.key,
                "value": display_val,
                "is_secret": r.is_secret,
                "has_value": bool(r.encrypted_value if r.is_secret else r.value),
                "category": r.category,
                "description": r.description,
            }
        )
    return result


@router.put("/settings", response_model=MessageResponse)
def update_settings(
    items: List[SettingUpdateItem],
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    for item in items:
        row = db.query(ApplicationSetting).filter(ApplicationSetting.key == item.key).first()
        if not row:
            row = ApplicationSetting(
                key=item.key,
                is_secret=item.is_secret,
                category=item.category or "general",
            )
            db.add(row)

        if item.is_secret or row.is_secret:
            row.is_secret = True
            # Only overwrite secret if user sent a non-masked real value
            if item.value is not None and "•" not in item.value:
                row.encrypted_value = encrypt_secret(item.value.strip()) if item.value.strip() else None
                row.value = None
        else:
            row.value = item.value
        row.updated_by = admin.id

    log_audit(db, action="UPDATE_SETTINGS", entity_type="application_settings", user=admin, details={"keys": [i.key for i in items]})
    db.commit()
    return MessageResponse(message="Application settings saved.")


@router.get("/settings/audit-logs")
def get_audit_logs(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(150).all()


@router.get("/settings/sample-data/status")
def sample_data_status(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    sample_goats = db.query(Goat).filter(Goat.is_sample.is_(True)).count()
    total_goats = db.query(Goat).count()
    return {"sample_goats": sample_goats, "total_goats": total_goats, "has_sample_data": sample_goats > 0}


@router.delete("/settings/sample-data", response_model=MessageResponse)
def delete_sample_data(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.services.sample_data import clear_sample_data

    removed = clear_sample_data(db)
    log_audit(db, action="DELETE_SAMPLE_DATA", entity_type="system", user=admin, details=removed)
    db.commit()
    return MessageResponse(message="All sample data has been deleted cleanly.", detail=str(removed))


@router.post("/settings/sample-data/reseed", response_model=MessageResponse)
def reseed_sample_data(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    from app.services.sample_data import seed_sample_data

    created = seed_sample_data(db)
    log_audit(db, action="SEED_SAMPLE_DATA", entity_type="system", user=admin, details=created)
    db.commit()
    return MessageResponse(message="Sample data seeded (200 goats, 10 cages, 2 seasons).", detail=str(created))


# --- Backup & Restore ---
@router.get("/backup/list")
def list_backups(_admin: User = Depends(require_admin)):
    settings.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(settings.BACKUP_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "file_name": f.name,
            "size_bytes": f.stat().st_size,
            "created_at": f.stat().st_mtime,
            "backup_type": next(
                (t for t in ("auto", "pre_restore", "factory_reset") if f"_{t}_" in f.name), "manual"
            ),
        }
        for f in files
    ]


@router.post("/backup/create")
def trigger_manual_backup(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    path = create_sqlite_backup(prefix="manual")
    log_audit(db, action="CREATE_BACKUP", entity_type="backup", user=admin, details={"file": path.name})
    db.commit()
    return {"file_name": path.name, "size_bytes": path.stat().st_size, "message": f"Backup {path.name} created."}


@router.get("/backup/download/{file_name}")
def download_backup(file_name: str, _admin: User = Depends(require_admin)):
    safe_name = Path(file_name).name
    target = settings.BACKUP_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Backup file not found.")
    return FileResponse(path=target, filename=safe_name, media_type="application/octet-stream")


@router.post("/backup/restore/{file_name}", response_model=MessageResponse)
def restore_from_backup_file(file_name: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    safe_name = Path(file_name).name
    backup_path = settings.BACKUP_DIR / safe_name
    if not backup_path.exists():
        raise HTTPException(status_code=404, detail="Backup file not found.")

    # Create pre-restore safety snapshot first
    create_sqlite_backup(prefix="pre_restore")
    db.close()

    live_db = settings.DATA_DIR / "goat_farm.db"
    src_conn = sqlite3.connect(str(backup_path))
    dst_conn = sqlite3.connect(str(live_db))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    restored_files = restore_uploads(backup_path)
    files_note = f" {restored_files} uploaded file(s) were also restored." if restored_files else ""
    return MessageResponse(
        message=f"Database restored from {safe_name}.{files_note} A pre-restore snapshot was saved automatically."
    )


@router.post("/backup/restore-upload", response_model=MessageResponse)
async def restore_from_uploaded_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    if not (file.filename or "").endswith(".db"):
        raise HTTPException(status_code=400, detail="Please upload a valid .db SQLite backup file.")
    temp_path = settings.BACKUP_DIR / f"uploaded_restore_{uuid4().hex[:6]}.db"
    with temp_path.open("wb") as buf:
        shutil.copyfileobj(file.file, buf)

    # Validate SQLite integrity
    try:
        conn = sqlite3.connect(str(temp_path))
        res = conn.execute("PRAGMA integrity_check;").fetchone()
        conn.close()
        if not res or res[0] != "ok":
            temp_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Uploaded database failed integrity check.")
    except HTTPException:
        raise
    except Exception as exc:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid SQLite database file: {exc}")

    create_sqlite_backup(prefix="pre_restore")
    db.close()

    live_db = settings.DATA_DIR / "goat_farm.db"
    src_conn = sqlite3.connect(str(temp_path))
    dst_conn = sqlite3.connect(str(live_db))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return MessageResponse(message="Database restored successfully from uploaded backup file.")


# --- Factory Reset ---
def _logout_whatsapp() -> bool:
    """Unlink the WhatsApp session. It lives in the bridge process, outside the database."""
    from app.api.v1.endpoints.social_media import WA_BRIDGE_URL

    try:
        httpx.post(f"{WA_BRIDGE_URL}/disconnect", timeout=15.0).raise_for_status()
        return True
    except httpx.ConnectError:
        # Bridge is not running, so its saved session can be removed directly.
        shutil.rmtree(settings.DATA_DIR / "wa-session", ignore_errors=True)
        return not (settings.DATA_DIR / "wa-session").exists()
    except httpx.HTTPError as exc:
        logger.warning("WhatsApp logout failed during factory reset: %s", exc)
        return False


@router.post("/backup/factory-reset")
def run_factory_reset(
    payload: FactoryResetRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if payload.confirmation != "RESET":
        raise HTTPException(status_code=400, detail="Type RESET to confirm the factory reset.")
    try:
        result = factory_reset(db, admin)
    except Exception as exc:
        logger.exception("Factory reset failed")
        raise HTTPException(status_code=500, detail="Factory reset failed. No data was deleted.") from exc

    message = (
        f"Factory reset complete. Backup saved as {result['backup_file']}. "
        f"All {result['users_kept']} user account(s) were kept."
    )
    if result["undeleted_files"]:
        message += f" {result['undeleted_files']} uploaded file(s) were in use and could not be deleted."
    if not _logout_whatsapp():
        message += " WhatsApp could not be disconnected; disconnect it from Social Media."
    return {**result, "message": message}
