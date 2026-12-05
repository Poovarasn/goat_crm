import json
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, User


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[int] = None,
    user: Optional[User] = None,
    details: Optional[dict[str, Any] | str] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    serialized = (
        json.dumps(details, default=str)
        if isinstance(details, dict)
        else (str(details) if details is not None else None)
    )
    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=serialized,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
