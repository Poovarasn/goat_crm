import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import LucyConversation, LucyMessage, User
from app.services.lucy_ai import (
    answer_lucy_question,
    build_lucy_form_options,
    build_lucy_home,
    build_lucy_insights,
)

router = APIRouter(prefix="/lucy", tags=["Lucy AI"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None


class ConversationPatch(BaseModel):
    title: Optional[str] = None
    pinned: Optional[bool] = None


@router.get("/home")
def get_lucy_home(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_lucy_home(db, current_user)


@router.get("/insights")
def get_lucy_insights(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return build_lucy_insights(db)


@router.get("/form-options")
def get_lucy_form_options(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return build_lucy_form_options(db)


@router.get("/conversations")
def list_conversations(
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(LucyConversation).filter(LucyConversation.user_id == current_user.id)
    if q:
        query = query.filter(LucyConversation.title.ilike(f"%{q.strip()}%"))
    rows = (
        query.order_by(
            LucyConversation.pinned_at.is_(None),
            LucyConversation.pinned_at.desc(),
            LucyConversation.last_message_at.desc(),
            LucyConversation.id.desc(),
        )
        .limit(limit)
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "chat_type": c.chat_type,
            "pinned_at": c.pinned_at.isoformat() if c.pinned_at else None,
            "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
            "created_at": c.created_at.isoformat(),
        }
        for c in rows
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = (
        db.query(LucyConversation)
        .filter(LucyConversation.id == conversation_id, LucyConversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs = (
        db.query(LucyMessage)
        .filter(LucyMessage.conversation_id == conv.id)
        .order_by(LucyMessage.id.asc())
        .all()
    )
    result_msgs = []
    for m in msgs:
        meta = {}
        if m.meta_json:
            try:
                meta = json.loads(m.meta_json)
            except Exception:
                meta = {}
        result_msgs.append(
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "metrics": meta.get("metrics", []),
                "rows": meta.get("rows", []),
                "followups": meta.get("followups", []),
                "links": meta.get("links", []),
                "draft_action": meta.get("draft_action"),
                "created_at": m.created_at.isoformat(),
            }
        )

    return {
        "id": conv.id,
        "title": conv.title,
        "chat_type": conv.chat_type,
        "pinned_at": conv.pinned_at.isoformat() if conv.pinned_at else None,
        "messages": result_msgs,
    }


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: int,
    payload: ConversationPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = (
        db.query(LucyConversation)
        .filter(LucyConversation.id == conversation_id, LucyConversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if payload.title is not None:
        conv.title = payload.title.strip()[:191] or "Untitled chat"
    if payload.pinned is not None:
        conv.pinned_at = _utcnow() if payload.pinned else None
    db.commit()
    db.refresh(conv)
    return {
        "id": conv.id,
        "title": conv.title,
        "pinned_at": conv.pinned_at.isoformat() if conv.pinned_at else None,
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = (
        db.query(LucyConversation)
        .filter(LucyConversation.id == conversation_id, LucyConversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    return {"deleted": True}


@router.post("/chat")
def chat_with_lucy(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    text = payload.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    now = _utcnow()
    conv: Optional[LucyConversation] = None
    if payload.conversation_id:
        conv = (
            db.query(LucyConversation)
            .filter(LucyConversation.id == payload.conversation_id, LucyConversation.user_id == current_user.id)
            .first()
        )

    reply = answer_lucy_question(db, current_user, text)

    if not conv:
        title = text[:70] + ("…" if len(text) > 70 else "")
        conv = LucyConversation(
            user_id=current_user.id,
            title=title,
            chat_type=reply.get("chat_type", "question"),
            last_message_at=now,
        )
        db.add(conv)
        db.flush()
    else:
        conv.last_message_at = now

    user_msg = LucyMessage(conversation_id=conv.id, role="user", content=text)
    db.add(user_msg)

    meta = {
        "metrics": reply.get("metrics", []),
        "rows": reply.get("rows", []),
        "followups": reply.get("followups", []),
        "links": reply.get("links", []),
        "draft_action": reply.get("draft_action"),
    }
    lucy_msg = LucyMessage(
        conversation_id=conv.id,
        role="lucy",
        content=reply["answer"],
        meta_json=json.dumps(meta),
    )
    db.add(lucy_msg)
    db.commit()
    db.refresh(lucy_msg)

    return {
        "conversation_id": conv.id,
        "title": conv.title,
        "message": {
            "id": lucy_msg.id,
            "role": "lucy",
            "content": lucy_msg.content,
            "metrics": meta["metrics"],
            "rows": meta["rows"],
            "followups": meta["followups"],
            "links": meta["links"],
            "draft_action": meta["draft_action"],
            "created_at": lucy_msg.created_at.isoformat(),
        },
    }
