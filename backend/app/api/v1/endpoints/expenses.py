import shutil
from datetime import date
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Attachment, Cage, Expense, Goat, Season, User
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.operations import ExpenseCreate, ExpenseUpdate
from app.utils.codes import generate_next_code, paginate_query, safe_round

router = APIRouter(prefix="/expenses", tags=["Expenses"])

EXPENSE_CATEGORIES = [
    "Goat purchase",
    "Feed expenses",
    "Vaccination expenses",
    "Deworming expenses",
    "Liver tonic expenses",
    "Veterinary expenses",
    "Labour expenses",
    "Transportation",
    "Cage maintenance",
    "Electricity",
    "Water",
    "Equipment",
    "Other expenses",
]


@router.get("/categories")
def list_expense_categories():
    return EXPENSE_CATEGORIES


@router.get("")
def list_expenses(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    category: Optional[str] = Query(default=None),
    season_id: Optional[int] = Query(default=None),
    cage_id: Optional[int] = Query(default=None),
    goat_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Expense)
    if category:
        q = q.filter(Expense.category == category)
    if season_id:
        q = q.filter(Expense.season_id == season_id)
    if cage_id:
        q = q.filter(Expense.cage_id == cage_id)
    if goat_id:
        q = q.filter(Expense.goat_id == goat_id)
    if start_date:
        q = q.filter(Expense.expense_date >= start_date)
    if end_date:
        q = q.filter(Expense.expense_date <= end_date)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Expense.description.ilike(like)) | (Expense.expense_code.ilike(like)) | (Expense.recipient_name.ilike(like)))

    q = q.order_by(Expense.expense_date.desc(), Expense.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)

    seasons = {s.id: s.name for s in db.query(Season).all()}
    cages = {c.id: c.cage_number for c in db.query(Cage).all()}
    goats = {g.id: g.goat_code for g in db.query(Goat).all()}

    paged["items"] = [
        {
            "id": e.id,
            "expense_code": e.expense_code,
            "expense_date": e.expense_date,
            "category": e.category,
            "description": e.description,
            "amount": safe_round(e.amount),
            "payment_method": e.payment_method,
            "recipient_name": e.recipient_name,
            "season_id": e.season_id,
            "season_name": seasons.get(e.season_id),
            "batch_id": e.batch_id,
            "cage_id": e.cage_id,
            "cage_number": cages.get(e.cage_id),
            "goat_id": e.goat_id,
            "goat_code": goats.get(e.goat_id),
            "attachment_id": e.attachment_id,
            "source_type": e.source_type,
            "notes": e.notes,
            "is_sample": e.is_sample,
        }
        for e in paged["items"]
    ]
    return paged


@router.get("/summary")
def expense_summary(
    season_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Expense).filter(Expense.source_type != "purchase")
    if season_id:
        q = q.filter(Expense.season_id == season_id)
    if start_date:
        q = q.filter(Expense.expense_date >= start_date)
    if end_date:
        q = q.filter(Expense.expense_date <= end_date)
    items = q.all()

    by_category: dict[str, float] = {}
    by_month: dict[str, float] = {}
    by_year: dict[str, float] = {}
    by_season: dict[str, float] = {}
    by_cage: dict[str, float] = {}

    seasons = {s.id: s.name for s in db.query(Season).all()}
    cages = {c.id: c.cage_number for c in db.query(Cage).all()}

    for e in items:
        by_category[e.category] = round(by_category.get(e.category, 0.0) + e.amount, 2)
        m_key = e.expense_date.strftime("%Y-%m")
        y_key = str(e.expense_date.year)
        by_month[m_key] = round(by_month.get(m_key, 0.0) + e.amount, 2)
        by_year[y_key] = round(by_year.get(y_key, 0.0) + e.amount, 2)
        if e.season_id:
            s_name = seasons.get(e.season_id, f"Season {e.season_id}")
            by_season[s_name] = round(by_season.get(s_name, 0.0) + e.amount, 2)
        if e.cage_id:
            c_name = cages.get(e.cage_id, f"Cage {e.cage_id}")
            by_cage[c_name] = round(by_cage.get(c_name, 0.0) + e.amount, 2)

    return {
        "total_amount": safe_round(sum(e.amount for e in items)),
        "count": len(items),
        "by_category": [{"category": k, "amount": v} for k, v in sorted(by_category.items(), key=lambda x: -x[1])],
        "by_month": [{"month": k, "amount": v} for k, v in sorted(by_month.items())],
        "by_year": [{"year": k, "amount": v} for k, v in sorted(by_year.items())],
        "by_season": [{"season": k, "amount": v} for k, v in by_season.items()],
        "by_cage": [{"cage": k, "amount": v} for k, v in by_cage.items()],
    }


@router.post("", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.category == "Goat purchase":
        raise HTTPException(
            status_code=400,
            detail="Record Goat purchases in the Purchases module to avoid double-counting in financial reports.",
        )
    code = generate_next_code(db, Expense, Expense.expense_code, "EXP-", 5)
    exp = Expense(
        expense_code=code,
        farm_id=user.farm_id,
        expense_date=payload.expense_date,
        category=payload.category,
        description=payload.description.strip(),
        amount=round(payload.amount, 2),
        payment_method=payload.payment_method,
        recipient_name=payload.recipient_name,
        supplier_id=payload.supplier_id,
        season_id=payload.season_id,
        batch_id=payload.batch_id,
        cage_id=payload.cage_id,
        goat_id=payload.goat_id,
        source_type="manual",
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(exp)
    db.flush()
    log_audit(db, action="CREATE", entity_type="expense", entity_id=exp.id, user=user)
    db.commit()
    db.refresh(exp)
    return exp


@router.put("/{expense_id}")
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    exp = db.query(Expense).filter(Expense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if exp.source_type == "medical":
        raise HTTPException(status_code=400, detail="This expense is linked to a medical record. Edit it in Vaccination & Health.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(exp, k, v)
    log_audit(db, action="UPDATE", entity_type="expense", entity_id=exp.id, user=user)
    db.commit()
    db.refresh(exp)
    return exp


@router.post("/{expense_id}/attachment")
def upload_expense_attachment(
    expense_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    exp = db.query(Expense).filter(Expense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    ext = Path(file.filename or "file").suffix
    saved_name = f"expense_{expense_id}_{uuid4().hex[:8]}{ext}"
    dest = settings.UPLOAD_DIR / "attachments" / saved_name
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    attachment = Attachment(
        farm_id=user.farm_id,
        file_name=saved_name,
        original_name=file.filename or saved_name,
        file_path=f"/uploads/attachments/{saved_name}",
        content_type=file.content_type,
        file_size=dest.stat().st_size,
        entity_type="expense",
        entity_id=expense_id,
        uploaded_by=user.id,
    )
    db.add(attachment)
    db.flush()
    exp.attachment_id = attachment.id
    db.commit()
    return {"attachment_id": attachment.id, "file_path": attachment.file_path}


@router.delete("/{expense_id}", response_model=MessageResponse)
def delete_expense(expense_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    exp = db.query(Expense).filter(Expense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if exp.source_type == "medical":
        raise HTTPException(status_code=400, detail="This expense is linked to a medical record. Delete it from Vaccination & Health.")
    db.delete(exp)
    log_audit(db, action="DELETE", entity_type="expense", entity_id=expense_id, user=user)
    db.commit()
    return MessageResponse(message="Expense deleted.")
