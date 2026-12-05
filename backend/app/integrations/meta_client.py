from typing import Optional
from urllib.parse import quote
import httpx
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.entities import ApplicationSetting, SocialAccount

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


def _get_setting(db: Session, key: str) -> Optional[str]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
    if not row:
        return None
    if row.is_secret and row.encrypted_value:
        return decrypt_secret(row.encrypted_value)
    return row.value


async def publish_facebook_post(
    db: Session,
    message: str,
    photo_url: Optional[str] = None,
) -> tuple[bool, Optional[str], Optional[str]]:
    fb = db.query(SocialAccount).filter(SocialAccount.platform == "facebook").first()
    if not fb or not fb.is_connected or not fb.page_id or not fb.encrypted_access_token:
        return False, None, "Facebook Page is not connected. Complete Meta OAuth authorization in Social Media -> Connections."

    token = decrypt_secret(fb.encrypted_access_token)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if photo_url:
                resp = await client.post(
                    f"{GRAPH_API_BASE}/{fb.page_id}/photos",
                    data={"url": photo_url, "caption": message, "access_token": token},
                )
            else:
                resp = await client.post(
                    f"{GRAPH_API_BASE}/{fb.page_id}/feed",
                    data={"message": message, "access_token": token},
                )
            if resp.status_code in (200, 201):
                data = resp.json()
                return True, data.get("id") or data.get("post_id"), None
            return False, None, f"Meta API error ({resp.status_code}): {resp.text[:300]}"
    except Exception as exc:
        return False, None, str(exc)


async def publish_instagram_post(
    db: Session,
    caption: str,
    image_url: Optional[str] = None,
) -> tuple[bool, Optional[str], Optional[str]]:
    ig = db.query(SocialAccount).filter(SocialAccount.platform == "instagram").first()
    if not ig or not ig.is_connected or not ig.ig_user_id or not ig.encrypted_access_token:
        return False, None, "Instagram Professional account is not connected. Complete Meta OAuth authorization first."
    if not image_url:
        return False, None, "Instagram Graph API requires a publicly reachable image URL to publish media."

    token = decrypt_secret(ig.encrypted_access_token)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            container = await client.post(
                f"{GRAPH_API_BASE}/{ig.ig_user_id}/media",
                data={"image_url": image_url, "caption": caption, "access_token": token},
            )
            if container.status_code not in (200, 201):
                return False, None, f"Instagram container error: {container.text[:300]}"
            creation_id = container.json().get("id")
            pub = await client.post(
                f"{GRAPH_API_BASE}/{ig.ig_user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": token},
            )
            if pub.status_code in (200, 201):
                return True, pub.json().get("id"), None
            return False, None, f"Instagram publish error: {pub.text[:300]}"
    except Exception as exc:
        return False, None, str(exc)


async def send_whatsapp_message(
    db: Session,
    recipient_phone: str,
    text_body: str,
) -> dict:
    wa = db.query(SocialAccount).filter(SocialAccount.platform == "whatsapp").first()
    clean_digits = "".join(ch for ch in recipient_phone if ch.isdigit())
    country_code = _get_setting(db, "whatsapp_default_country_code") or "91"
    if len(clean_digits) == 10:
        clean_digits = f"{country_code}{clean_digits}"
    click_to_chat_url = f"https://wa.me/{clean_digits}?text={quote(text_body)}"

    if not wa or not wa.is_connected or not wa.phone_number_id or not wa.encrypted_access_token:
        return {
            "sent_via_api": False,
            "fallback": "click_to_chat",
            "click_to_chat_url": click_to_chat_url,
            "error": "WhatsApp Business Cloud API not connected; generated Click-to-Chat link instead.",
        }

    token = decrypt_secret(wa.encrypted_access_token)
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{GRAPH_API_BASE}/{wa.phone_number_id}/messages",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={
                    "messaging_product": "whatsapp",
                    "to": clean_digits,
                    "type": "text",
                    "text": {"body": text_body},
                },
            )
            if resp.status_code in (200, 201):
                msg_id = (resp.json().get("messages") or [{}])[0].get("id")
                return {
                    "sent_via_api": True,
                    "message_id": msg_id,
                    "click_to_chat_url": click_to_chat_url,
                }
            return {
                "sent_via_api": False,
                "fallback": "click_to_chat",
                "click_to_chat_url": click_to_chat_url,
                "error": f"WhatsApp API error ({resp.status_code}): {resp.text[:250]}",
            }
    except Exception as exc:
        return {
            "sent_via_api": False,
            "fallback": "click_to_chat",
            "click_to_chat_url": click_to_chat_url,
            "error": str(exc),
        }
