from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    Cage,
    CageAssignment,
    CageTransfer,
    Expense,
    Goat,
    Sale,
    User,
)
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.farm import CageCreate, CageOut, CageTransferRequest, CageUpdate
from app.utils.codes import safe_round

router = APIRouter(prefix="/cages", tags=["Cages"])


def _active_goat_count(db: Session, cage_id: int) -> int:
    return (
        db.query(func.count(Goat.id))
        .filter(
            Goat.current_cage_id == cage_id,
            Goat.death_status.is_(False),
            Goat.sale_status != "Sold",
        )
        .scalar()
        or 0
    )


def _enrich_cage(db: Session, cage: Cage) -> CageOut:
    live_goats = (
        db.query(Goat)
        .filter(
            Goat.current_cage_id == cage.id,
            Goat.death_status.is_(False),
            Goat.sale_status != "Sold",
        )
        .all()
    )
    cnt = len(live_goats)
    avail = max(0, cage.max_capacity - cnt)
    occ = (cnt / cage.max_capacity * 100.0) if cage.max_capacity > 0 else 0.0
    avg_w = sum(g.current_weight_kg for g in live_goats) / cnt if cnt else 0.0
    expenses = (
        db.query(func.coalesce(func.sum(Expense.amount), 0.0))
        .filter(Expense.cage_id == cage.id, Expense.source_type != "purchase")
        .scalar()
        or 0.0
    )
    sales_rev = (
        db.query(func.coalesce(func.sum(Sale.final_amount), 0.0))
        .filter(Sale.cage_id == cage.id)
        .scalar()
        or 0.0
    )
    return CageOut(
        id=cage.id,
        cage_number=cage.cage_number,
        name=cage.name,
        shed_name=cage.shed_name,
        max_capacity=cage.max_capacity,
        status=cage.status,
        purchase_cost=cage.purchase_cost,
        maintenance_notes=cage.maintenance_notes,
        is_sample=cage.is_sample,
        current_goat_count=cnt,
        available_capacity=avail,
        occupancy_pct=safe_round(occ, 1),
        avg_weight_kg=safe_round(avg_w),
        total_expenses=safe_round(expenses),
        total_sales_revenue=safe_round(sales_rev),
    )


def validate_cage_capacity(
    db: Session,
    cage_id: int,
    adding_count: int,
    override_capacity: bool,
    user: User,
) -> Cage:
    cage = db.query(Cage).filter(Cage.id == cage_id).first()
    if not cage:
        raise HTTPException(status_code=404, detail=f"Cage {cage_id} not found.")
    current = _active_goat_count(db, cage_id)
    if current + adding_count > cage.max_capacity:
        if not override_capacity:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cage {cage.cage_number} capacity exceeded ({current} occupied + {adding_count} adding "
                    f"> {cage.max_capacity} max). Administrator override required."
                ),
            )
        if user.role != "admin":
            raise HTTPException(
                status_code=403,
                detail="Only an Administrator can override cage maximum capacity.",
            )
    return cage


@router.get("", response_model=List[CageOut])
def list_cages(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cages = db.query(Cage).order_by(Cage.cage_number.asc()).all()
    return [_enrich_cage(db, c) for c in cages]


@router.post("", response_model=CageOut, status_code=201)
def create_cage(payload: CageCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.query(Cage).filter(Cage.cage_number == payload.cage_number).first():
        raise HTTPException(status_code=400, detail="Cage number already exists.")
    cage = Cage(
        farm_id=user.farm_id,
        cage_number=payload.cage_number.strip(),
        name=payload.name.strip(),
        shed_name=payload.shed_name,
        max_capacity=payload.max_capacity,
        status=payload.status,
        purchase_cost=payload.purchase_cost,
        maintenance_notes=payload.maintenance_notes,
    )
    db.add(cage)
    db.flush()
    log_audit(db, action="CREATE", entity_type="cage", entity_id=cage.id, user=user)
    db.commit()
    db.refresh(cage)
    return _enrich_cage(db, cage)


@router.get("/transfers")
def list_transfers(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    transfers = db.query(CageTransfer).order_by(CageTransfer.transfer_date.desc(), CageTransfer.id.desc()).limit(200).all()
    cages = {c.id: f"{c.cage_number} - {c.name}" for c in db.query(Cage).all()}
    goats = {g.id: g.goat_code for g in db.query(Goat).all()}
    return [
        {
            "id": t.id,
            "goat_id": t.goat_id,
            "goat_code": goats.get(t.goat_id, ""),
            "from_cage_id": t.from_cage_id,
            "from_cage_label": cages.get(t.from_cage_id) if t.from_cage_id else "Unassigned",
            "to_cage_id": t.to_cage_id,
            "to_cage_label": cages.get(t.to_cage_id, ""),
            "transfer_date": t.transfer_date,
            "reason": t.reason,
            "override_capacity": t.override_capacity,
            "notes": t.notes,
        }
        for t in transfers
    ]


@router.get("/{cage_id}", response_model=CageOut)
def get_cage(cage_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cage = db.query(Cage).filter(Cage.id == cage_id).first()
    if not cage:
        raise HTTPException(status_code=404, detail="Cage not found.")
    return _enrich_cage(db, cage)


@router.get("/{cage_id}/details")
def get_cage_details(cage_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    cage = db.query(Cage).filter(Cage.id == cage_id).first()
    if not cage:
        raise HTTPException(status_code=404, detail="Cage not found.")
    goats = (
        db.query(Goat)
        .filter(Goat.current_cage_id == cage_id, Goat.death_status.is_(False), Goat.sale_status != "Sold")
        .order_by(Goat.goat_code.asc())
        .all()
    )
    expenses = (
        db.query(Expense)
        .filter(Expense.cage_id == cage_id, Expense.source_type != "purchase")
        .order_by(Expense.expense_date.desc())
        .all()
    )
    sales = db.query(Sale).filter(Sale.cage_id == cage_id).order_by(Sale.sale_date.desc()).all()
    transfers = (
        db.query(CageTransfer)
        .filter((CageTransfer.from_cage_id == cage_id) | (CageTransfer.to_cage_id == cage_id))
        .order_by(CageTransfer.transfer_date.desc())
        .limit(50)
        .all()
    )
    return {
        "cage": _enrich_cage(db, cage),
        "goats": [
            {
                "id": g.id,
                "goat_code": g.goat_code,
                "name": g.name,
                "breed": g.breed,
                "gender": g.gender,
                "current_weight_kg": g.current_weight_kg,
                "target_weight_kg": g.target_weight_kg,
                "health_status": g.health_status,
                "sale_status": g.sale_status,
            }
            for g in goats
        ],
        "expenses": [
            {
                "id": e.id,
                "expense_code": e.expense_code,
                "expense_date": e.expense_date,
                "category": e.category,
                "description": e.description,
                "amount": e.amount,
            }
            for e in expenses
        ],
        "sales": [
            {
                "id": s.id,
                "sale_code": s.sale_code,
                "sale_date": s.sale_date,
                "quantity": s.quantity,
                "final_amount": s.final_amount,
                "payment_status": s.payment_status,
            }
            for s in sales
        ],
        "transfer_count": len(transfers),
    }


@router.put("/{cage_id}", response_model=CageOut)
def update_cage(
    cage_id: int,
    payload: CageUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cage = db.query(Cage).filter(Cage.id == cage_id).first()
    if not cage:
        raise HTTPException(status_code=404, detail="Cage not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(cage, field, value)
    log_audit(db, action="UPDATE", entity_type="cage", entity_id=cage.id, user=user)
    db.commit()
    db.refresh(cage)
    return _enrich_cage(db, cage)


@router.post("/transfer", response_model=MessageResponse)
def transfer_goats(
    payload: CageTransferRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goats = db.query(Goat).filter(Goat.id.in_(payload.goat_ids)).all()
    if len(goats) != len(set(payload.goat_ids)):
        raise HTTPException(status_code=404, detail="One or more selected goats were not found.")

    goats_to_move = [g for g in goats if g.current_cage_id != payload.to_cage_id]
    if not goats_to_move:
        return MessageResponse(message="All selected goats are already in the target cage.")

    for g in goats_to_move:
        if g.sale_status == "Sold" or g.death_status:
            raise HTTPException(status_code=400, detail=f"Goat {g.goat_code} is sold or deceased and cannot be transferred.")

    target_cage = validate_cage_capacity(
        db,
        cage_id=payload.to_cage_id,
        adding_count=len(goats_to_move),
        override_capacity=payload.override_capacity,
        user=user,
    )

    for g in goats_to_move:
        old_cage_id = g.current_cage_id
        active_assigns = (
            db.query(CageAssignment)
            .filter(CageAssignment.goat_id == g.id, CageAssignment.is_current.is_(True))
            .all()
        )
        for ca in active_assigns:
            ca.is_current = False
            ca.released_date = payload.transfer_date

        db.add(
            CageAssignment(
                goat_id=g.id,
                cage_id=target_cage.id,
                assigned_date=payload.transfer_date,
                is_current=True,
                assigned_by=user.id,
                override_capacity=payload.override_capacity,
                notes=payload.notes,
            )
        )
        db.add(
            CageTransfer(
                goat_id=g.id,
                from_cage_id=old_cage_id,
                to_cage_id=target_cage.id,
                transfer_date=payload.transfer_date,
                reason=payload.reason or "Cage transfer",
                transferred_by=user.id,
                override_capacity=payload.override_capacity,
                notes=payload.notes,
            )
        )
        g.current_cage_id = target_cage.id

    log_audit(
        db,
        action="CAGE_TRANSFER",
        entity_type="cage",
        entity_id=target_cage.id,
        user=user,
        details={"goat_ids": [g.id for g in goats_to_move], "override": payload.override_capacity},
    )
    db.commit()
    return MessageResponse(message=f"Transferred {len(goats_to_move)} goat(s) to {target_cage.cage_number}.")


@router.delete("/{cage_id}", response_model=MessageResponse)
def delete_cage(cage_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cage = db.query(Cage).filter(Cage.id == cage_id).first()
    if not cage:
        raise HTTPException(status_code=404, detail="Cage not found.")
    if _active_goat_count(db, cage_id) > 0:
        raise HTTPException(status_code=400, detail="Cannot delete a cage that still contains live goats.")
    db.delete(cage)
    log_audit(db, action="DELETE", entity_type="cage", entity_id=cage_id, user=user)
    db.commit()
    return MessageResponse(message="Cage deleted.")
