import asyncio
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlencode
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import RedirectResponse
from itsdangerous import URLSafeTimedSerializer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decrypt_secret, encrypt_secret, get_current_user, require_admin
from app.integrations.meta_client import (
    GRAPH_API_BASE,
    publish_facebook_post,
    publish_instagram_post,
    send_whatsapp_message,
)
from app.models.entities import ApplicationSetting, SocialAccount, SocialPost, User
from app.repositories.audit import log_audit
from app.schemas.operations import SocialPostCreate

router = APIRouter(prefix="/social-media", tags=["Social Media & WhatsApp"])
_meta_state = URLSafeTimedSerializer(settings.SECRET_KEY, salt="meta-oauth-state")
WA_BRIDGE_URL = "http://127.0.0.1:8002"
_wa_bridge_proc: Optional[subprocess.Popen] = None


async def _ensure_wa_bridge_running() -> None:
    global _wa_bridge_proc
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"{WA_BRIDGE_URL}/status")
            if r.status_code == 200:
                return
    except Exception:
        pass

    bridge_dir = Path(__file__).resolve().parents[4] / "whatsapp-bridge"
    server_js = bridge_dir / "server.js"
    if not server_js.exists():
        raise HTTPException(status_code=500, detail="whatsapp-bridge/server.js not found.")

    if _wa_bridge_proc is None or _wa_bridge_proc.poll() is not None:
        _wa_bridge_proc = subprocess.Popen(
            ["node", str(server_js)],
            cwd=str(bridge_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(15):
            await asyncio.sleep(0.4)
            try:
                async with httpx.AsyncClient(timeout=1.5) as client:
                    r = await client.get(f"{WA_BRIDGE_URL}/status")
                    if r.status_code == 200:
                        return
            except Exception:
                pass


def _sync_whatsapp_qr_account(db: Session, data: dict, user_id: Optional[int] = None) -> None:
    acc = db.query(SocialAccount).filter(SocialAccount.platform == "whatsapp").first()
    if not acc:
        acc = SocialAccount(farm_id=1, platform="whatsapp")
        db.add(acc)
    if data.get("status") == "connected":
        acc.is_connected = True
        acc.account_name = f"WhatsApp QR ({data.get('phone') or data.get('name') or 'Linked'})"
        acc.account_identifier = "qr-bridge"
        acc.phone_number_id = data.get("phone") or acc.phone_number_id
        acc.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
        acc.last_error = None
        if user_id:
            acc.connected_by = user_id
        db.commit()
    elif data.get("status") == "disconnected" and acc.account_identifier == "qr-bridge" and acc.is_connected:
        acc.is_connected = False
        db.commit()


class EasyWhatsAppConnectRequest(BaseModel):
    phone_number: str
    account_name: Optional[str] = "Farm WhatsApp"


class EasySocialLinkRequest(BaseModel):
    platform: str  # 'facebook' | 'instagram'
    handle_or_url: str
    account_name: Optional[str] = None


class MetaAutoDiscoverRequest(BaseModel):
    access_token: str


class ConnectMetaTokenRequest(BaseModel):
    platform: str  # 'facebook' | 'instagram' | 'whatsapp'
    access_token: str
    page_id: Optional[str] = None
    ig_user_id: Optional[str] = None
    phone_number_id: Optional[str] = None
    account_name: Optional[str] = None


class WhatsAppShareRequest(BaseModel):
    recipient_phone: str
    message: str


def _get_setting(db: Session, key: str) -> Optional[str]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
    if not row:
        return None
    if row.is_secret and row.encrypted_value:
        return decrypt_secret(row.encrypted_value)
    return row.value


@router.get("/accounts")
def get_connected_accounts(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    """Return status of our single Facebook Page, single Instagram account, and WhatsApp Business account."""
    accounts = db.query(SocialAccount).filter(SocialAccount.platform.in_(["facebook", "instagram", "whatsapp"])).all()
    return [
        {
            "platform": a.platform,
            "account_name": a.account_name,
            "account_identifier": a.account_identifier,
            "page_id": a.page_id,
            "ig_user_id": a.ig_user_id,
            "phone_number_id": a.phone_number_id,
            "is_connected": a.is_connected,
            "last_verified_at": a.last_verified_at,
            "last_error": a.last_error,
        }
        for a in accounts
    ]


@router.get("/whatsapp-qr/status")
async def whatsapp_qr_status(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(f"{WA_BRIDGE_URL}/status")
            data = r.json()
    except Exception:
        return {"status": "disconnected", "qr_data_url": None, "phone": None, "name": None, "error": None}
    _sync_whatsapp_qr_account(db, data)
    return data


@router.post("/whatsapp-qr/connect")
async def whatsapp_qr_connect(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    await _ensure_wa_bridge_running()
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(f"{WA_BRIDGE_URL}/connect")
        data = r.json()
    _sync_whatsapp_qr_account(db, data, user_id=admin.id)
    return data


@router.post("/whatsapp-qr/disconnect")
async def whatsapp_qr_disconnect(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.post(f"{WA_BRIDGE_URL}/disconnect")
            data = r.json()
    except Exception:
        data = {"status": "disconnected", "qr_data_url": None, "phone": None, "name": None, "error": None}
    _sync_whatsapp_qr_account(db, {"status": "disconnected"}, user_id=admin.id)
    return data


@router.post("/whatsapp/easy-connect")
def whatsapp_easy_connect(
    payload: EasyWhatsAppConnectRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    digits = "".join(ch for ch in payload.phone_number if ch.isdigit())
    if len(digits) < 7:
        raise HTTPException(status_code=400, detail="Enter a valid WhatsApp phone number with country code.")
    acc = db.query(SocialAccount).filter(SocialAccount.platform == "whatsapp").first()
    if not acc:
        acc = SocialAccount(farm_id=admin.farm_id, platform="whatsapp")
        db.add(acc)
    acc.account_name = f"{payload.account_name or 'Farm WhatsApp'} (+{digits})"
    acc.account_identifier = "click-to-chat"
    acc.phone_number_id = digits
    acc.is_connected = True
    acc.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    acc.last_error = None
    acc.connected_by = admin.id
    log_audit(db, action="CONNECT_WHATSAPP_EASY", entity_type="social_account", user=admin, details={"phone": digits})
    db.commit()
    return {"message": f"WhatsApp Easy Click-to-Chat connected (+{digits}).", "account_name": acc.account_name}


@router.post("/whatsapp-qr/send")
async def whatsapp_qr_send(
    payload: WhatsAppShareRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    digits = "".join(ch for ch in payload.recipient_phone if ch.isdigit())
    if not digits:
        raise HTTPException(status_code=400, detail="Recipient phone number is required.")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(
                f"{WA_BRIDGE_URL}/send",
                json={"phone": digits, "message": payload.message},
            )
            if r.status_code == 200:
                return {"sent_via_qr": True, **r.json()}
            detail = r.json().get("detail", "QR session send failed")
    except Exception as exc:
        detail = str(exc)
    return {
        "sent_via_qr": False,
        "error": detail,
        "click_to_chat_url": f"https://wa.me/{digits}?text={quote(payload.message)}",
    }


@router.post("/meta/easy-link")
def social_easy_link_connect(
    payload: EasySocialLinkRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    platform = payload.platform.lower().strip()
    if platform not in {"facebook", "instagram"}:
        raise HTTPException(status_code=400, detail="Platform must be facebook or instagram.")
    handle = payload.handle_or_url.strip()
    if not handle:
        raise HTTPException(status_code=400, detail="Page URL or username is required.")

    acc = db.query(SocialAccount).filter(SocialAccount.platform == platform).first()
    if not acc:
        acc = SocialAccount(farm_id=admin.farm_id, platform=platform)
        db.add(acc)
    acc.account_name = payload.account_name.strip() if payload.account_name else handle
    acc.account_identifier = "easy-link"
    if platform == "facebook":
        acc.page_id = handle
    else:
        acc.ig_user_id = handle
    acc.is_connected = True
    acc.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    acc.last_error = None
    acc.connected_by = admin.id
    log_audit(db, action="CONNECT_SOCIAL_EASY", entity_type="social_account", user=admin, details={"platform": platform, "handle": handle})
    db.commit()
    return {"message": f"{platform.capitalize()} Easy Connect enabled ({acc.account_name}).", "account_name": acc.account_name}


@router.post("/meta/auto-discover")
async def meta_auto_discover_and_connect(
    payload: MetaAutoDiscoverRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    token = payload.access_token.strip()
    if not token:
        raise HTTPException(status_code=400, detail="Access token is required.")

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{GRAPH_API_BASE}/me/accounts",
            params={
                "fields": "id,name,access_token,instagram_business_account{id,username}",
                "access_token": token,
            },
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail=f"Meta token verification failed: {resp.text[:250]}")

    pages = resp.json().get("data", [])
    if not pages:
        raise HTTPException(status_code=400, detail="No Facebook Pages found for this token. Ensure pages_show_list permission is granted.")

    first_page = pages[0]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    connected: list[str] = []

    fb_acc = db.query(SocialAccount).filter(SocialAccount.platform == "facebook").first()
    if not fb_acc:
        fb_acc = SocialAccount(farm_id=admin.farm_id, platform="facebook")
        db.add(fb_acc)
    fb_acc.account_name = first_page.get("name") or "Facebook Page"
    fb_acc.account_identifier = first_page["id"]
    fb_acc.page_id = first_page["id"]
    fb_acc.encrypted_access_token = encrypt_secret(first_page.get("access_token") or token)
    fb_acc.is_connected = True
    fb_acc.last_verified_at = now
    fb_acc.last_error = None
    fb_acc.connected_by = admin.id
    connected.append(f"Facebook ({fb_acc.account_name})")

    ig_info = first_page.get("instagram_business_account")
    if ig_info and ig_info.get("id"):
        ig_acc = db.query(SocialAccount).filter(SocialAccount.platform == "instagram").first()
        if not ig_acc:
            ig_acc = SocialAccount(farm_id=admin.farm_id, platform="instagram")
            db.add(ig_acc)
        ig_acc.account_name = f"@{ig_info.get('username')}" if ig_info.get("username") else "Instagram Business"
        ig_acc.account_identifier = ig_info["id"]
        ig_acc.ig_user_id = ig_info["id"]
        ig_acc.encrypted_access_token = encrypt_secret(first_page.get("access_token") or token)
        ig_acc.is_connected = True
        ig_acc.last_verified_at = now
        ig_acc.last_error = None
        ig_acc.connected_by = admin.id
        connected.append(f"Instagram ({ig_acc.account_name})")

    log_audit(db, action="CONNECT_META_AUTO", entity_type="social_account", user=admin, details={"connected": connected})
    db.commit()
    return {"message": f"Connected: {', '.join(connected)}", "connected": connected}


@router.get("/meta/authorize")
def meta_oauth_authorize(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    app_id = _get_setting(db, "meta_app_id")
    app_secret = _get_setting(db, "meta_app_secret")
    redirect_uri = _get_setting(db, "meta_redirect_uri") or f"{settings.BACKEND_PUBLIC_URL}{settings.API_V1_STR}/social-media/meta/callback"
    if not app_id or not app_secret:
        raise HTTPException(
            status_code=400,
            detail="Meta App ID and App Secret must be configured in Settings -> Integrations before connecting.",
        )

    state = _meta_state.dumps({"ts": datetime.now(timezone.utc).isoformat()})
    scopes = "pages_show_list,pages_read_engagement,pages_manage_posts,instagram_basic,instagram_content_publish"
    params = {
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "scope": scopes,
        "response_type": "code",
        "state": state,
    }
    return {"authorization_url": f"https://www.facebook.com/v21.0/dialog/oauth?{urlencode(params)}"}


@router.get("/meta/callback")
async def meta_oauth_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
):
    if error or not code or not state:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error={error or 'missing_code'}")
    try:
        _meta_state.loads(state, max_age=600)
    except Exception:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error=invalid_state")

    app_id = _get_setting(db, "meta_app_id")
    app_secret = _get_setting(db, "meta_app_secret")
    redirect_uri = _get_setting(db, "meta_redirect_uri") or f"{settings.BACKEND_PUBLIC_URL}{settings.API_V1_STR}/social-media/meta/callback"
    if not app_id or not app_secret:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error=not_configured")

    async with httpx.AsyncClient(timeout=25.0) as client:
        token_resp = await client.get(
            f"{GRAPH_API_BASE}/oauth/access_token",
            params={"client_id": app_id, "redirect_uri": redirect_uri, "client_secret": app_secret, "code": code},
        )
        if token_resp.status_code != 200:
            return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error=token_exchange_failed")
        user_token = token_resp.json().get("access_token")

        pages_resp = await client.get(
            f"{GRAPH_API_BASE}/me/accounts",
            params={"fields": "id,name,access_token,instagram_business_account{id,username}", "access_token": user_token},
        )
        if pages_resp.status_code != 200:
            return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error=pages_fetch_failed")
        pages = pages_resp.json().get("data", [])

    if not pages:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_error=no_facebook_page_found")

    # Connect ONLY the single farm Facebook Page & linked single Instagram Professional account
    page = pages[0]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    fb = db.query(SocialAccount).filter(SocialAccount.platform == "facebook").first()
    if fb:
        fb.account_name = page.get("name")
        fb.account_identifier = page.get("id")
        fb.page_id = page.get("id")
        fb.encrypted_access_token = encrypt_secret(page.get("access_token") or user_token)
        fb.is_connected = True
        fb.last_verified_at = now
        fb.last_error = None

    ig_info = page.get("instagram_business_account")
    if ig_info:
        ig = db.query(SocialAccount).filter(SocialAccount.platform == "instagram").first()
        if ig:
            ig.account_name = ig_info.get("username") or page.get("name")
            ig.account_identifier = ig_info.get("id")
            ig.ig_user_id = ig_info.get("id")
            ig.page_id = page.get("id")
            ig.encrypted_access_token = encrypt_secret(page.get("access_token") or user_token)
            ig.is_connected = True
            ig.last_verified_at = now
            ig.last_error = None

    db.commit()
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/social-media?meta_connected=true")


@router.post("/connect-verify")
async def connect_and_verify_account(
    payload: ConnectMetaTokenRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Verify live Graph API credentials for the single farm Facebook Page, Instagram account, or WhatsApp Cloud API."""
    if payload.platform not in ("facebook", "instagram", "whatsapp"):
        raise HTTPException(status_code=400, detail="Unsupported platform.")

    acc = db.query(SocialAccount).filter(SocialAccount.platform == payload.platform).first()
    if not acc:
        acc = SocialAccount(platform=payload.platform)
        db.add(acc)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    verified_name = payload.account_name
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if payload.platform == "facebook":
                target = payload.page_id or "me"
                resp = await client.get(f"{GRAPH_API_BASE}/{target}", params={"fields": "id,name", "access_token": payload.access_token})
            elif payload.platform == "instagram":
                if not payload.ig_user_id:
                    raise HTTPException(status_code=400, detail="Instagram Professional Account ID (ig_user_id) is required.")
                resp = await client.get(f"{GRAPH_API_BASE}/{payload.ig_user_id}", params={"fields": "id,username", "access_token": payload.access_token})
            else:
                if not payload.phone_number_id:
                    raise HTTPException(status_code=400, detail="WhatsApp Phone Number ID is required.")
                resp = await client.get(
                    f"{GRAPH_API_BASE}/{payload.phone_number_id}",
                    headers={"Authorization": f"Bearer {payload.access_token}"},
                )

        if resp.status_code != 200:
            acc.is_connected = False
            acc.last_error = f"Verification failed ({resp.status_code}): {resp.text[:250]}"
            db.commit()
            raise HTTPException(status_code=400, detail=acc.last_error)

        info = resp.json()
        verified_name = info.get("name") or info.get("username") or info.get("verified_name") or verified_name or payload.platform
    except HTTPException:
        raise
    except Exception as exc:
        acc.is_connected = False
        acc.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=f"Could not verify Meta API token: {exc}")

    acc.account_name = verified_name
    acc.account_identifier = payload.page_id or payload.ig_user_id or payload.phone_number_id
    acc.page_id = payload.page_id or acc.page_id
    acc.ig_user_id = payload.ig_user_id or acc.ig_user_id
    acc.phone_number_id = payload.phone_number_id or acc.phone_number_id
    acc.encrypted_access_token = encrypt_secret(payload.access_token)
    acc.is_connected = True
    acc.last_verified_at = now
    acc.last_error = None
    acc.connected_by = admin.id

    log_audit(db, action="CONNECT_SOCIAL", entity_type="social_account", user=admin, details={"platform": payload.platform})
    db.commit()
    return {"message": f"{payload.platform.capitalize()} account verified and connected.", "account_name": verified_name}


@router.post("/disconnect/{platform}")
def disconnect_account(
    platform: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    acc = db.query(SocialAccount).filter(SocialAccount.platform == platform).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found.")
    acc.is_connected = False
    acc.encrypted_access_token = None
    acc.encrypted_refresh_token = None
    acc.last_error = None
    log_audit(db, action="DISCONNECT_SOCIAL", entity_type="social_account", user=admin, details={"platform": platform})
    db.commit()
    return {"message": f"Disconnected {platform}."}


@router.post("/upload-media")
def upload_social_media(file: UploadFile = File(...), _user: User = Depends(get_current_user)):
    ext = Path(file.filename or "media.jpg").suffix or ".jpg"
    fname = f"social_{uuid4().hex[:10]}{ext}"
    dest = settings.UPLOAD_DIR / "social" / fname
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"file_path": f"/uploads/social/{fname}", "file_name": file.filename}


@router.get("/posts")
def list_posts(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    posts = db.query(SocialPost).order_by(SocialPost.created_at.desc(), SocialPost.id.desc()).limit(100).all()
    return [
        {
            "id": p.id,
            "title": p.title,
            "caption": p.caption,
            "description": p.description,
            "hashtags": p.hashtags,
            "media_paths": json.loads(p.media_paths or "[]"),
            "post_facebook": p.post_facebook,
            "post_instagram": p.post_instagram,
            "share_whatsapp": p.share_whatsapp,
            "status": p.status,
            "scheduled_at": p.scheduled_at,
            "published_at": p.published_at,
            "facebook_post_id": p.facebook_post_id,
            "instagram_media_id": p.instagram_media_id,
            "whatsapp_message_id": p.whatsapp_message_id,
            "error_message": p.error_message,
            "created_at": p.created_at,
        }
        for p in posts
    ]


@router.post("/posts", status_code=201)
async def create_or_publish_post(
    payload: SocialPostCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    full_caption = payload.caption
    if payload.description:
        full_caption = f"{full_caption}\n\n{payload.description}"
    if payload.hashtags:
        full_caption = f"{full_caption}\n\n{payload.hashtags}"

    post = SocialPost(
        farm_id=user.farm_id,
        title=payload.title.strip(),
        caption=payload.caption,
        description=payload.description,
        hashtags=payload.hashtags,
        media_paths=json.dumps(payload.media_paths),
        post_facebook=payload.post_facebook,
        post_instagram=payload.post_instagram,
        share_whatsapp=payload.share_whatsapp,
        status="Scheduled" if (not payload.publish_now and payload.scheduled_at) else "Draft",
        scheduled_at=payload.scheduled_at,
        created_by=user.id,
    )
    db.add(post)
    db.flush()

    whatsapp_link = f"https://wa.me/?text={quote(full_caption)}"
    errors: list[str] = []

    if payload.publish_now:
        public_img = None
        if payload.media_paths:
            first = payload.media_paths[0]
            public_img = first if first.startswith("http") else f"{settings.BACKEND_PUBLIC_URL}{first}"

        any_success = False
        if payload.post_facebook:
            ok, fb_id, err = await publish_facebook_post(db, full_caption, photo_url=public_img)
            if ok:
                post.facebook_post_id = fb_id
                any_success = True
            elif err:
                errors.append(f"Facebook: {err}")

        if payload.post_instagram:
            ok, ig_id, err = await publish_instagram_post(db, full_caption, image_url=public_img)
            if ok:
                post.instagram_media_id = ig_id
                any_success = True
            elif err:
                errors.append(f"Instagram: {err}")

        if payload.share_whatsapp and payload.whatsapp_recipient_phone:
            acc_wa = db.query(SocialAccount).filter(SocialAccount.platform == "whatsapp").first()
            if acc_wa and acc_wa.is_connected and acc_wa.account_identifier == "qr-bridge":
                qr_res = await whatsapp_qr_send(
                    WhatsAppShareRequest(recipient_phone=payload.whatsapp_recipient_phone, message=full_caption),
                    db=db,
                    _user=user,
                )
                if qr_res.get("sent_via_qr"):
                    post.whatsapp_message_id = qr_res.get("message_id") or "qr-sent"
                    any_success = True
                elif qr_res.get("error"):
                    errors.append(f"WhatsApp QR: {qr_res['error']}")
            else:
                wa_res = await send_whatsapp_message(db, payload.whatsapp_recipient_phone, full_caption)
                whatsapp_link = wa_res.get("click_to_chat_url", whatsapp_link)
                if wa_res.get("sent_via_api"):
                    post.whatsapp_message_id = wa_res.get("message_id")
                    any_success = True
                elif wa_res.get("error"):
                    errors.append(f"WhatsApp: {wa_res['error']}")

        if errors and not any_success:
            post.status = "Failed"
        elif errors and any_success:
            post.status = "Partial"
            post.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
        elif any_success or payload.share_whatsapp:
            post.status = "Published"
            post.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
        post.error_message = " | ".join(errors) if errors else None

    log_audit(db, action="SOCIAL_POST", entity_type="social_post", entity_id=post.id, user=user, details={"status": post.status})
    db.commit()
    db.refresh(post)
    return {
        "id": post.id,
        "status": post.status,
        "error_message": post.error_message,
        "facebook_post_id": post.facebook_post_id,
        "instagram_media_id": post.instagram_media_id,
        "whatsapp_click_to_chat": whatsapp_link,
    }


@router.post("/whatsapp/send")
async def whatsapp_send(
    payload: WhatsAppShareRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return await send_whatsapp_message(db, payload.recipient_phone, payload.message)
