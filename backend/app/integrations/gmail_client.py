import base64
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.models.entities import ApplicationSetting, EmailLog, SocialAccount


def _get_setting(db: Session, key: str) -> Optional[str]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
    if not row:
        return None
    if row.is_secret and row.encrypted_value:
        return decrypt_secret(row.encrypted_value)
    return row.value


async def _refresh_google_token(db: Session, account: SocialAccount) -> Optional[str]:
    refresh_token = decrypt_secret(account.encrypted_refresh_token)
    client_id = _get_setting(db, "google_client_id")
    client_secret = _get_setting(db, "google_client_secret")
    if not refresh_token or not client_id or not client_secret:
        return None

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if resp.status_code != 200:
            account.last_error = f"Token refresh failed: {resp.text[:200]}"
            return None
        data = resp.json()
        new_token = data.get("access_token")
        if new_token:
            account.encrypted_access_token = encrypt_secret(new_token)
            account.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
            account.last_error = None
            db.flush()
            return new_token
    return None


async def send_gmail_message(
    db: Session,
    recipient_email: str,
    subject: str,
    body_text: str,
    category: str = "reminder",
    reminder_id: Optional[int] = None,
    farm_id: int = 1,
) -> EmailLog:
    account = db.query(SocialAccount).filter(SocialAccount.platform == "google").first()
    if not account or not account.is_connected or "gmail.send" not in (account.scopes or ""):
        log = EmailLog(
            farm_id=farm_id,
            recipient_email=recipient_email,
            subject=subject,
            body_preview=body_text[:400],
            category=category,
            reminder_id=reminder_id,
            status="Skipped",
            error_message="Google account not connected with gmail.send permission.",
        )
        db.add(log)
        db.flush()
        return log

    access_token = decrypt_secret(account.encrypted_access_token)
    msg = EmailMessage()
    msg["To"] = recipient_email
    msg["From"] = account.account_identifier or "me"
    msg["Subject"] = subject
    msg.set_content(body_text)
    raw_msg = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": raw_msg},
            )
            if resp.status_code == 401:
                refreshed = await _refresh_google_token(db, account)
                if refreshed:
                    resp = await client.post(
                        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                        headers={"Authorization": f"Bearer {refreshed}"},
                        json={"raw": raw_msg},
                    )
            if resp.status_code in (200, 201):
                data = resp.json()
                log = EmailLog(
                    farm_id=farm_id,
                    recipient_email=recipient_email,
                    subject=subject,
                    body_preview=body_text[:400],
                    category=category,
                    reminder_id=reminder_id,
                    status="Sent",
                    provider_message_id=data.get("id"),
                )
            else:
                log = EmailLog(
                    farm_id=farm_id,
                    recipient_email=recipient_email,
                    subject=subject,
                    body_preview=body_text[:400],
                    category=category,
                    reminder_id=reminder_id,
                    status="Failed",
                    error_message=resp.text[:400],
                )
    except Exception as exc:
        log = EmailLog(
            farm_id=farm_id,
            recipient_email=recipient_email,
            subject=subject,
            body_preview=body_text[:400],
            category=category,
            reminder_id=reminder_id,
            status="Failed",
            error_message=str(exc)[:400],
        )

    db.add(log)
    db.flush()
    return log
