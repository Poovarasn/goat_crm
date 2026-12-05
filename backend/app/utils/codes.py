from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import qrcode
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings


def get_financial_year(target_date: Optional[date] = None, start_month: int = 4) -> str:
    d = target_date or date.today()
    if d.month >= start_month:
        start_year = d.year
        end_year = (d.year + 1) % 100
    else:
        start_year = d.year - 1
        end_year = d.year % 100
    return f"{start_year}-{end_year:02d}"


def generate_next_code(
    db: Session,
    model: Any,
    column: Any,
    prefix: str,
    pad: int = 4,
) -> str:
    """Generate sequential human-readable unique codes like G0001, PUR-0001, INV/2026-27/0001."""
    count = db.query(func.count(model.id)).scalar() or 0
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:0{pad}d}"
        exists = db.query(model.id).filter(column == candidate).first()
        if not exists:
            return candidate
        seq += 1


def generate_goat_qr_code(goat_code: str, qr_value: str) -> str:
    """Create a PNG QR code file for the goat and return its relative media path."""
    qr_dir = settings.UPLOAD_DIR / "qrcodes"
    qr_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"{goat_code}.png"
    target_path = qr_dir / file_name

    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(qr_value)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#14532d", back_color="white")
    img.save(target_path)
    return f"/uploads/qrcodes/{file_name}"


def paginate_query(query: Any, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    total_pages = max(1, (total + page_size - 1) // page_size)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def safe_round(val: Optional[float], digits: int = 2) -> float:
    if val is None:
        return 0.0
    return round(float(val), digits)
