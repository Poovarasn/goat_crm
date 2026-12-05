from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Payment, Purchase, Supplier, User
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.operations import SupplierCreate, SupplierOut, SupplierUpdate
from app.utils.codes import generate_next_code, safe_round

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


def _enrich_supplier(db: Session, supplier: Supplier) -> SupplierOut:
    purchases = db.query(Purchase).filter(Purchase.supplier_id == supplier.id).all()
    total_val = sum(p.total_amount for p in purchases)
    total_paid = sum(p.amount_paid for p in purchases)
    pending = max(0.0, total_val - total_paid)
    return SupplierOut(
        id=supplier.id,
        supplier_code=supplier.supplier_code,
        name=supplier.name,
        phone=supplier.phone,
        email=supplier.email,
        address=supplier.address,
        notes=supplier.notes,
        is_sample=supplier.is_sample,
        total_purchases=len(purchases),
        total_purchase_value=safe_round(total_val),
        total_paid=safe_round(total_paid),
        pending_payments=safe_round(pending),
        created_at=supplier.created_at,
    )


@router.get("", response_model=List[SupplierOut])
def list_suppliers(
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Supplier)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Supplier.name.ilike(like)) | (Supplier.phone.ilike(like)) | (Supplier.supplier_code.ilike(like)))
    suppliers = q.order_by(Supplier.name.asc()).all()
    return [_enrich_supplier(db, s) for s in suppliers]


@router.post("", response_model=SupplierOut, status_code=201)
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    code = generate_next_code(db, Supplier, Supplier.supplier_code, "SUP-", 4)
    supplier = Supplier(
        farm_id=user.farm_id,
        supplier_code=code,
        name=payload.name.strip(),
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(supplier)
    db.flush()
    log_audit(db, action="CREATE", entity_type="supplier", entity_id=supplier.id, user=user)
    db.commit()
    db.refresh(supplier)
    return _enrich_supplier(db, supplier)


@router.get("/{supplier_id}/history")
def supplier_history(supplier_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")
    purchases = db.query(Purchase).filter(Purchase.supplier_id == supplier_id).order_by(Purchase.purchase_date.desc()).all()
    payments = db.query(Payment).filter(Payment.supplier_id == supplier_id).order_by(Payment.payment_date.desc()).all()
    return {
        "supplier": _enrich_supplier(db, supplier),
        "purchases": [
            {
                "id": p.id,
                "purchase_code": p.purchase_code,
                "purchase_date": p.purchase_date,
                "goat_quantity": p.goat_quantity,
                "breed": p.breed,
                "total_amount": p.total_amount,
                "amount_paid": p.amount_paid,
                "payment_status": p.payment_status,
            }
            for p in purchases
        ],
        "payments": [
            {
                "id": pay.id,
                "payment_code": pay.payment_code,
                "payment_date": pay.payment_date,
                "amount": pay.amount,
                "payment_method": pay.payment_method,
                "reference_number": pay.reference_number,
            }
            for pay in payments
        ],
    }


@router.put("/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    log_audit(db, action="UPDATE", entity_type="supplier", entity_id=supplier.id, user=user)
    db.commit()
    db.refresh(supplier)
    return _enrich_supplier(db, supplier)


@router.delete("/{supplier_id}", response_model=MessageResponse)
def delete_supplier(supplier_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")
    if db.query(Purchase).filter(Purchase.supplier_id == supplier_id).count() > 0:
        raise HTTPException(status_code=400, detail="Cannot delete supplier linked to existing purchases.")
    db.delete(supplier)
    log_audit(db, action="DELETE", entity_type="supplier", entity_id=supplier_id, user=user)
    db.commit()
    return MessageResponse(message="Supplier deleted.")
