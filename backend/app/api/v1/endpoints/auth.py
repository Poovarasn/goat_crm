import json
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decrypt_secret,
    encrypt_secret,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.entities import ApplicationSetting, SocialAccount, User
from app.repositories.audit import log_audit
from app.schemas.auth import ChangePasswordRequest, LoginRequest, TokenResponse, UserOut
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])
_state_serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="google-oauth-state")


def _get_setting(db: Session, key: str) -> Optional[str]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first()
    if not row:
        return None
    if row.is_secret and row.encrypted_value:
        return decrypt_secret(row.encrypted_value)
    return row.value


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter((User.username == payload.username) | (User.email == payload.username))
        .first()
    )
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")

    user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
    log_audit(
        db,
        action="LOGIN",
        entity_type="user",
        entity_id=user.id,
        user=user,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.password_hash or not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    log_audit(db, action="CHANGE_PASSWORD", entity_type="user", entity_id=current_user.id, user=current_user)
    db.commit()
    return MessageResponse(message="Password updated successfully.")


@router.get("/google/status")
def google_oauth_status(db: Session = Depends(get_db)):
    client_id = _get_setting(db, "google_client_id")
    client_secret = _get_setting(db, "google_client_secret")
    redirect_uri = _get_setting(db, "google_redirect_uri") or f"{settings.BACKEND_PUBLIC_URL}{settings.API_V1_STR}/auth/google/callback"
    account = db.query(SocialAccount).filter(SocialAccount.platform == "google").first()
    scopes = (account.scopes or "") if account else ""
    return {
        "configured": bool(client_id and client_secret),
        "client_id_present": bool(client_id),
        "client_secret_present": bool(client_secret),
        "redirect_uri": redirect_uri,
        "connected": bool(account and account.is_connected),
        "google_email": account.account_identifier if account else None,
        "gmail_send_authorized": "gmail.send" in scopes and bool(account and account.is_connected),
        "last_verified_at": account.last_verified_at if account else None,
        "last_error": account.last_error if account else None,
    }


@router.get("/google/authorize")
def google_authorize(
    purpose: str = Query(default="login", pattern="^(login|gmail)$"),
    db: Session = Depends(get_db),
):
    client_id = _get_setting(db, "google_client_id")
    client_secret = _get_setting(db, "google_client_secret")
    redirect_uri = _get_setting(db, "google_redirect_uri") or f"{settings.BACKEND_PUBLIC_URL}{settings.API_V1_STR}/auth/google/callback"
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=400,
            detail="Google OAuth Client ID and Client Secret are not configured yet. Configure them in Settings -> Integrations.",
        )

    scopes = ["openid", "email", "profile"]
    if purpose == "gmail":
        scopes.append("https://www.googleapis.com/auth/gmail.send")

    state = _state_serializer.dumps({"purpose": purpose})
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return {"authorization_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}


@router.get("/google/callback")
async def google_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
):
    if error or not code or not state:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_error={error or 'missing_code'}")

    try:
        state_data = _state_serializer.loads(state, max_age=600)
        purpose = state_data.get("purpose", "login")
    except Exception:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_error=invalid_state")

    client_id = _get_setting(db, "google_client_id")
    client_secret = _get_setting(db, "google_client_secret")
    redirect_uri = _get_setting(db, "google_redirect_uri") or f"{settings.BACKEND_PUBLIC_URL}{settings.API_V1_STR}/auth/google/callback"
    if not client_id or not client_secret:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_error=not_configured")

    async with httpx.AsyncClient(timeout=20.0) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_error=token_exchange_failed")
        tokens = token_resp.json()

        userinfo_resp = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        if userinfo_resp.status_code != 200:
            return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_error=userinfo_failed")
        profile = userinfo_resp.json()

    email = profile.get("email")
    google_id = profile.get("id")
    account = db.query(SocialAccount).filter(SocialAccount.platform == "google").first()
    if not account:
        account = SocialAccount(platform="google")
        db.add(account)

    account.account_name = profile.get("name") or email
    account.account_identifier = email
    account.encrypted_access_token = encrypt_secret(tokens.get("access_token"))
    if tokens.get("refresh_token"):
        account.encrypted_refresh_token = encrypt_secret(tokens.get("refresh_token"))
    account.scopes = tokens.get("scope", "")
    account.is_connected = True
    account.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    account.last_error = None

    if purpose == "login":
        user = db.query(User).filter((User.google_id == google_id) | (User.email == email)).first()
        if not user:
            db.commit()
            return RedirectResponse(url=f"{settings.FRONTEND_URL}/login?error=google_user_not_registered")
        user.google_id = google_id
        user.google_email = email
        user.avatar_url = profile.get("picture")
        user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        jwt_token = create_access_token(subject=user.id, role=user.role)
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/login?oauth_token={jwt_token}")

    db.commit()
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?google_connected=true")
