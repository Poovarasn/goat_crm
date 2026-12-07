import asyncio
import logging
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.integrations.gmail_client import send_gmail_message
from app.models.entities import (
    ApplicationSetting,
    BreedingRecord,
    Goat,
    Invoice,
    MedicalRecord,
    Notification,
    Reminder,
    Season,
    SocialPost,
    User,
)

logger = logging.getLogger("goatfarm.scheduler")
scheduler = BackgroundScheduler()


def create_sqlite_backup(prefix: str = "auto") -> Path:
    db_path = settings.DATA_DIR / "goat_farm.db"
    if not db_path.exists():
        raise FileNotFoundError("SQLite database file not found.")

    settings.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = settings.BACKUP_DIR / f"goat_farm_{prefix}_{stamp}.db"

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(backup_file))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return backup_file


def prune_auto_backups(retain_count: int = 30) -> None:
    auto_files = sorted(settings.BACKUP_DIR.glob("goat_farm_auto_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_file in auto_files[retain_count:]:
        try:
            old_file.unlink()
        except Exception:
            pass


def run_reminder_sweep(db: Session) -> dict[str, int]:
    today = date.today()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    triggered = 0
    emails_attempted = 0

    # 1. Mark overdue medical records
    overdue_meds = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.status == "Scheduled", MedicalRecord.next_due_date < today)
        .all()
    )
    for med in overdue_meds:
        med.status = "Overdue"

    # 2. Generate payment/invoice follow-up reminders if not present
    unpaid_invoices = (
        db.query(Invoice)
        .filter(Invoice.balance_due > 0, Invoice.invoice_type == "sale_invoice")
        .all()
    )
    for inv in unpaid_invoices:
        exists = (
            db.query(Reminder)
            .filter(
                Reminder.entity_type == "invoice",
                Reminder.entity_id == inv.id,
                Reminder.status == "Pending",
            )
            .first()
        )
        if not exists:
            due = inv.due_date or inv.invoice_date
            db.add(
                Reminder(
                    farm_id=inv.farm_id,
                    title=f"Payment follow-up: {inv.invoice_number}",
                    reminder_type="payment",
                    entity_type="invoice",
                    entity_id=inv.id,
                    due_date=due,
                    remind_on_date=today,
                    offset_days=0,
                    status="Pending",
                    send_email=True,
                    message=f"Invoice {inv.invoice_number} has balance due of Rs. {inv.balance_due:,.2f}.",
                    is_sample=inv.is_sample,
                )
            )

    # 3. Generate season expected maturity reminders
    seasons = db.query(Season).filter(Season.expected_sale_date.isnot(None)).all()
    for sea in seasons:
        if sea.expected_sale_date and (sea.expected_sale_date - today).days in (7, 3, 0):
            exists = (
                db.query(Reminder)
                .filter(
                    Reminder.entity_type == "season",
                    Reminder.entity_id == sea.id,
                    Reminder.remind_on_date == today,
                )
                .first()
            )
            if not exists:
                ready_cnt = db.query(Goat).filter(Goat.season_id == sea.id, Goat.sale_status == "Ready for Sale").count()
                db.add(
                    Reminder(
                        farm_id=sea.farm_id,
                        title=f"Season maturity check: {sea.name}",
                        reminder_type="maturity",
                        entity_type="season",
                        entity_id=sea.id,
                        due_date=sea.expected_sale_date,
                        remind_on_date=today,
                        offset_days=(sea.expected_sale_date - today).days,
                        status="Pending",
                        send_email=True,
                        message=f"{sea.name} expected sale date is {sea.expected_sale_date}. {ready_cnt} goat(s) are Ready for Sale.",
                        is_sample=sea.is_sample,
                    )
                )

    # 3b. Generate kidding / lambing due-date reminders for pregnant females
    active_pregs = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.status == "Bred / Pregnant",
            BreedingRecord.expected_due_date.isnot(None),
        )
        .all()
    )
    for br in active_pregs:
        days_left = (br.expected_due_date - today).days
        if days_left in (7, 3, 0) or days_left < 0:
            exists = (
                db.query(Reminder)
                .filter(
                    Reminder.entity_type == "breeding",
                    Reminder.entity_id == br.id,
                    Reminder.remind_on_date == today,
                )
                .first()
            )
            if not exists:
                dam = db.query(Goat).filter(Goat.id == br.dam_id).first()
                dam_label = f"{dam.species} {dam.goat_code}" if dam else f"Dam #{br.dam_id}"
                due_label = "overdue" if days_left < 0 else ("due today" if days_left == 0 else f"due in {days_left} day(s)")
                db.add(
                    Reminder(
                        farm_id=br.farm_id,
                        title=f"Delivery {due_label}: {dam_label}",
                        reminder_type="breeding",
                        entity_type="breeding",
                        entity_id=br.id,
                        due_date=br.expected_due_date,
                        remind_on_date=today,
                        offset_days=days_left,
                        status="Pending",
                        send_email=True,
                        message=f"{dam_label} ({br.breeding_code}) is {due_label} (expected {br.expected_due_date}).",
                        is_sample=br.is_sample,
                    )
                )

    db.flush()

    # 4. Trigger due reminders -> create CRM notifications + send Gmail emails if configured
    due_reminders = (
        db.query(Reminder)
        .filter(Reminder.status == "Pending", Reminder.remind_on_date <= today)
        .all()
    )

    recip_row = db.query(ApplicationSetting).filter(ApplicationSetting.key == "reminder_recipients").first()
    recipients = [r.strip() for r in (recip_row.value or "").split(",") if r.strip()] if recip_row else []
    users = db.query(User).filter(User.is_active.is_(True)).all()

    for rem in due_reminders:
        severity = "critical" if rem.due_date < today else ("warning" if rem.due_date == today else "info")
        link_map = {
            "vaccination": "/health",
            "deworming": "/health",
            "liver_tonic": "/health",
            "medical": "/health",
            "payment": "/billing",
            "invoice": "/billing",
            "maturity": "/seasons",
            "weight": "/weights",
            "social_post": "/social-media",
            "breeding": "/goats",
        }
        for u in users:
            db.add(
                Notification(
                    farm_id=rem.farm_id,
                    user_id=u.id,
                    reminder_id=rem.id,
                    title=rem.title,
                    message=rem.message or rem.title,
                    category=rem.reminder_type,
                    severity=severity,
                    link_path=link_map.get(rem.reminder_type, "/notifications"),
                    is_sample=rem.is_sample,
                )
            )
        if rem.send_email and recipients and not rem.email_sent:
            for email_addr in recipients:
                try:
                    asyncio.run(
                        send_gmail_message(
                            db=db,
                            recipient_email=email_addr,
                            subject=f"[Goat Farm CRM] {rem.title}",
                            body_text=rem.message or rem.title,
                            category=rem.reminder_type,
                            reminder_id=rem.id,
                            farm_id=rem.farm_id,
                        )
                    )
                    emails_attempted += 1
                except Exception as exc:
                    logger.warning("Email send error: %s", exc)
            rem.email_sent = True

        rem.status = "Sent"
        triggered += 1

    # 5. Check scheduled social posts due now
    due_posts = (
        db.query(SocialPost)
        .filter(SocialPost.status == "Scheduled", SocialPost.scheduled_at <= now)
        .all()
    )
    for post in due_posts:
        for u in users:
            db.add(
                Notification(
                    farm_id=post.farm_id,
                    user_id=u.id,
                    title=f"Scheduled social post due: {post.title}",
                    message="Open Social Media Manager to review/confirm scheduled publish.",
                    category="social_post",
                    severity="info",
                    link_path="/social-media",
                )
            )

    db.commit()
    return {"triggered_reminders": triggered, "emails_attempted": emails_attempted}


def scheduled_reminder_job() -> None:
    db = SessionLocal()
    try:
        run_reminder_sweep(db)
    except Exception as exc:
        logger.exception("Scheduled reminder job failed: %s", exc)
    finally:
        db.close()


def scheduled_backup_job() -> None:
    db = SessionLocal()
    try:
        enabled = db.query(ApplicationSetting).filter(ApplicationSetting.key == "auto_backup_enabled").first()
        if enabled and (enabled.value or "").lower() != "true":
            return
        retain_row = db.query(ApplicationSetting).filter(ApplicationSetting.key == "auto_backup_retain_count").first()
        retain = int(retain_row.value) if retain_row and retain_row.value else 30
    finally:
        db.close()

    try:
        path = create_sqlite_backup(prefix="auto")
        prune_auto_backups(retain)
        logger.info("Automatic SQLite backup created: %s", path)
    except Exception as exc:
        logger.exception("Automatic backup job failed: %s", exc)


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(scheduled_reminder_job, "interval", minutes=15, id="reminder_sweep", replace_existing=True)
    scheduler.add_job(scheduled_backup_job, "interval", hours=24, id="auto_backup", replace_existing=True)
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
