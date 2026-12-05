from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.integrations.gmail_client import send_gmail_message
from app.models.entities import EmailLog, Notification, Reminder, User
from app.schemas.common import MessageResponse
from app.tasks.scheduler import run_reminder_sweep

router = APIRouter(tags=["Reminders & Notifications"])


class ReminderCreateRequest(BaseModel):
    title: str
    reminder_type: str = "medical"
    due_date: date
    remind_on_date: Optional[date] = None
    send_email: bool = True
    message: Optional[str] = None


class TestEmailRequest(BaseModel):
    recipient_email: str
    subject: str = "Goat Farm CRM - Test Email Notification"
    body: str = "Your Gmail API integration is working and ready to send farm reminders."


@router.get("/reminders")
def list_reminders(
    status: Optional[str] = Query(default=None),
    reminder_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Reminder)
    if status:
        q = q.filter(Reminder.status == status)
    if reminder_type:
        q = q.filter(Reminder.reminder_type == reminder_type)
    return q.order_by(Reminder.remind_on_date.asc(), Reminder.id.desc()).limit(200).all()


@router.post("/reminders", status_code=201)
def create_reminder(
    payload: ReminderCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rem = Reminder(
        farm_id=user.farm_id,
        title=payload.title.strip(),
        reminder_type=payload.reminder_type,
        due_date=payload.due_date,
        remind_on_date=payload.remind_on_date or payload.due_date,
        offset_days=0,
        status="Pending",
        send_email=payload.send_email,
        message=payload.message or payload.title,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    return rem


@router.post("/reminders/run-sweep")
def trigger_reminder_sweep(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    result = run_reminder_sweep(db)
    return {"message": "Reminder check completed.", **result}


@router.put("/reminders/{reminder_id}/status", response_model=MessageResponse)
def update_reminder_status(
    reminder_id: int,
    status: str = Query(..., pattern="^(Pending|Sent|Dismissed|Completed)$"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rem = db.query(Reminder).filter(Reminder.id == reminder_id).first()
    if not rem:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    rem.status = status
    db.commit()
    return MessageResponse(message=f"Reminder marked as {status}.")


@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(Notification).filter((Notification.user_id == user.id) | (Notification.user_id.is_(None)))
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))
    items = q.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(100).all()
    unread_count = (
        db.query(Notification)
        .filter(((Notification.user_id == user.id) | (Notification.user_id.is_(None))) & (Notification.is_read.is_(False)))
        .count()
    )
    return {"items": items, "unread_count": unread_count}


@router.put("/notifications/{notification_id}/read", response_model=MessageResponse)
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    n = db.query(Notification).filter(Notification.id == notification_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return MessageResponse(message="Notification marked as read.")


@router.put("/notifications/read-all", response_model=MessageResponse)
def mark_all_notifications_read(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.query(Notification).filter(
        ((Notification.user_id == user.id) | (Notification.user_id.is_(None))) & (Notification.is_read.is_(False))
    ).update({"is_read": True, "read_at": now}, synchronize_session=False)
    db.commit()
    return MessageResponse(message="All notifications marked as read.")


@router.get("/notifications/email-logs")
def list_email_logs(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(EmailLog).order_by(EmailLog.sent_at.desc(), EmailLog.id.desc()).limit(100).all()


@router.post("/notifications/test-email")
async def send_test_email(
    payload: TestEmailRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    log = await send_gmail_message(
        db=db,
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        body_text=payload.body,
        category="test",
        farm_id=admin.farm_id,
    )
    db.commit()
    db.refresh(log)
    return {"status": log.status, "error_message": log.error_message, "id": log.id}
