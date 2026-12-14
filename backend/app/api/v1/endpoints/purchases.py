import shutil
from datetime import date
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v1.endpoints.cages import validate_cage_capacity
from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    Attachment,
    CageAssignment,
    Farm,
    Goat,
    Invoice,
    Payment,
    Purchase,
    PurchaseItem,
    Season,
    Supplier,
    User,
    WeightRecord,
)
from app.repositories.audit import log_audit
from app.schemas.common import PaginatedResponse
from app.schemas.operations import PurchaseCreate, PurchaseOut
from app.utils.codes import generate_goat_qr_code, generate_next_code, get_financial_year, paginate_query, safe_round

router = APIRouter(prefix="/purchases", tags=["Purchases"])


def _enrich_purchase(db: Session, p: Purchase) -> PurchaseOut:
    sup = db.query(Supplier).filter(Supplier.id == p.supplier_id).first()
    sea = db.query(Season).filter(Season.id == p.season_id).first() if p.season_id else None
    gen_cnt = db.query(func.count(Goat.id)).filter(Goat.purchase_id == p.id).scalar() or 0
    return PurchaseOut(
        id=p.id,
        purchase_code=p.purchase_code,
        purchase_date=p.purchase_date,
        supplier_id=p.supplier_id,
        supplier_name=sup.name if sup else "",
        supplier_phone=sup.phone if sup else None,
        season_id=p.season_id,
        season_name=sea.name if sea else None,
        batch_id=p.batch_id,
        goat_quantity=p.goat_quantity,
        species=p.species,
        breed=p.breed,
        male_quantity=p.male_quantity,
        female_quantity=p.female_quantity,
        avg_weight_kg=safe_round(p.avg_weight_kg),
        total_weight_kg=safe_round(p.total_weight_kg),
        unit_price=safe_round(p.unit_price),
        goat_purchase_amount=safe_round(p.goat_purchase_amount),
        discount_percent=safe_round(getattr(p, "discount_percent", 0.0) or 0.0),
        discount=safe_round(getattr(p, "discount", 0.0) or 0.0),
        transport_expense=safe_round(p.transport_expense),
        other_expense=safe_round(p.other_expense),
        total_amount=safe_round(p.total_amount),
        amount_paid=safe_round(p.amount_paid),
        pending_amount=safe_round(max(0.0, p.total_amount - p.amount_paid)),
        payment_method=p.payment_method,
        payment_status=p.payment_status,
        invoice_attachment_id=p.invoice_attachment_id,
        notes=p.notes,
        is_sample=p.is_sample,
        generated_goat_count=gen_cnt,
        created_at=p.created_at,
    )


@router.get("", response_model=PaginatedResponse[PurchaseOut])
def list_purchases(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    season_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Purchase)
    if season_id:
        q = q.filter(Purchase.season_id == season_id)
    if supplier_id:
        q = q.filter(Purchase.supplier_id == supplier_id)
    if payment_status:
        q = q.filter(Purchase.payment_status == payment_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(Supplier, Purchase.supplier_id == Supplier.id).filter(
            (Purchase.purchase_code.ilike(like))
            | (Purchase.breed.ilike(like))
            | (Supplier.name.ilike(like))
        )
    q = q.order_by(Purchase.purchase_date.desc(), Purchase.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    paged["items"] = [_enrich_purchase(db, p) for p in paged["items"]]
    return paged


@router.post("", response_model=PurchaseOut, status_code=201)
def create_purchase(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Resolve or create supplier
    supplier: Optional[Supplier] = None
    if payload.supplier_id:
        supplier = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Selected supplier not found.")
    elif payload.supplier_name:
        sup_code = generate_next_code(db, Supplier, Supplier.supplier_code, "SUP-", 4)
        supplier = Supplier(
            farm_id=user.farm_id,
            supplier_code=sup_code,
            name=payload.supplier_name.strip(),
            phone=payload.supplier_phone,
            address=payload.supplier_address,
        )
        db.add(supplier)
        db.flush()
    else:
        raise HTTPException(status_code=400, detail="Select an existing supplier or provide supplier_name.")

    male_qty = payload.male_quantity
    female_qty = payload.female_quantity
    if male_qty + female_qty == 0:
        male_qty = payload.goat_quantity // 2
        female_qty = payload.goat_quantity - male_qty
    elif male_qty + female_qty != payload.goat_quantity:
        raise HTTPException(
            status_code=400,
            detail="Male quantity + Female quantity must equal total goat_quantity.",
        )

    if payload.cage_id and payload.auto_generate_goats:
        validate_cage_capacity(
            db,
            cage_id=payload.cage_id,
            adding_count=payload.goat_quantity,
            override_capacity=payload.override_capacity,
            user=user,
        )

    # All calculations performed in Python backend
    goat_purchase_amount = round(payload.goat_quantity * payload.unit_price, 2)
    total_weight_kg = round(payload.goat_quantity * payload.avg_weight_kg, 2)
    if payload.discount_percent > 0 and payload.discount == 0:
        discount_amount = round(goat_purchase_amount * (payload.discount_percent / 100.0), 2)
        discount_pct = round(payload.discount_percent, 2)
    else:
        discount_amount = min(round(payload.discount, 2), goat_purchase_amount)
        discount_pct = (
            round((discount_amount / goat_purchase_amount) * 100.0, 2)
            if goat_purchase_amount > 0 and discount_amount > 0
            else round(payload.discount_percent, 2)
        )
    total_amount = round(
        max(0.0, goat_purchase_amount - discount_amount + payload.transport_expense + payload.other_expense),
        2,
    )
    amount_paid = min(round(payload.amount_paid, 2), total_amount)

    if payload.payment_status in {"Paid", "Partial", "Pending"}:
        pay_status = payload.payment_status
        if pay_status == "Paid" and amount_paid == 0:
            amount_paid = total_amount
    else:
        if amount_paid >= total_amount:
            pay_status = "Paid"
        elif amount_paid > 0:
            pay_status = "Partial"
        else:
            pay_status = "Pending"

    purchase_code = generate_next_code(db, Purchase, Purchase.purchase_code, "PUR-", 4)
    purchase = Purchase(
        farm_id=user.farm_id,
        purchase_code=purchase_code,
        purchase_date=payload.purchase_date,
        supplier_id=supplier.id,
        season_id=payload.season_id,
        batch_id=payload.batch_id,
        goat_quantity=payload.goat_quantity,
        species=payload.species,
        breed=payload.breed.strip(),
        male_quantity=male_qty,
        female_quantity=female_qty,
        avg_weight_kg=payload.avg_weight_kg,
        total_weight_kg=total_weight_kg,
        unit_price=payload.unit_price,
        goat_purchase_amount=goat_purchase_amount,
        discount_percent=discount_pct,
        discount=discount_amount,
        transport_expense=payload.transport_expense,
        other_expense=payload.other_expense,
        total_amount=total_amount,
        amount_paid=amount_paid,
        payment_method=payload.payment_method,
        payment_status=pay_status,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(purchase)
    db.flush()

    if amount_paid > 0:
        pay_code = generate_next_code(db, Payment, Payment.payment_code, "PAY-", 5)
        db.add(
            Payment(
                payment_code=pay_code,
                farm_id=user.farm_id,
                payment_type="supplier_payment",
                payment_date=payload.purchase_date,
                amount=amount_paid,
                payment_method=payload.payment_method,
                supplier_id=supplier.id,
                purchase_id=purchase.id,
                notes=f"Initial payment for {purchase_code}",
                recorded_by=user.id,
            )
        )

    # Create Purchase Bill entry in invoices
    farm = db.query(Farm).filter(Farm.id == user.farm_id).first()
    fy = get_financial_year(payload.purchase_date, farm.financial_year_start_month if farm else 4)
    bill_no = generate_next_code(db, Invoice, Invoice.invoice_number, f"BILL/{fy}/", 4)
    db.add(
        Invoice(
            invoice_number=bill_no,
            financial_year=fy,
            invoice_type="purchase_bill",
            farm_id=user.farm_id,
            purchase_id=purchase.id,
            supplier_id=supplier.id,
            invoice_date=payload.purchase_date,
            subtotal=goat_purchase_amount,
            discount=discount_amount,
            additional_charges=round(payload.transport_expense + payload.other_expense, 2),
            gst_rate=0.0,
            gst_amount=0.0,
            grand_total=total_amount,
            amount_paid=amount_paid,
            balance_due=round(max(0.0, total_amount - amount_paid), 2),
            payment_status=pay_status,
            created_by=user.id,
        )
    )

    # Auto-generate individual goat records if enabled
    if payload.auto_generate_goats:
        prefix = (payload.goat_id_prefix or "G").strip().upper()
        existing_cnt = db.query(func.count(Goat.id)).scalar() or 0
        seq = existing_cnt + 1
        genders = ["Male"] * male_qty + ["Female"] * female_qty

        for idx in range(payload.goat_quantity):
            while True:
                goat_code = f"{prefix}{seq:04d}"
                if not db.query(Goat.id).filter(Goat.goat_code == goat_code).first():
                    break
                seq += 1
            seq += 1

            qr_value = f"GOATFARM:{goat_code}"
            qr_path = generate_goat_qr_code(goat_code, qr_value)
            gender = genders[idx]
            ready = payload.avg_weight_kg >= payload.target_weight_kg
            is_female = gender == "Female"
            purpose = "Breeding" if is_female else "Sale"
            is_for_sale = not is_female
            sale_status = "Not for Sale" if not is_for_sale else ("Ready for Sale" if ready else "Available")

            goat = Goat(
                farm_id=user.farm_id,
                goat_code=goat_code,
                qr_code_value=qr_value,
                qr_image_path=qr_path,
                name=f"{payload.breed.strip()} {goat_code}",
                species=payload.species,
                breed=payload.breed.strip(),
                gender=gender,
                purpose=purpose,
                is_for_sale=is_for_sale,
                age_group=payload.age_group,
                purchase_id=purchase.id,
                supplier_id=supplier.id,
                purchase_date=payload.purchase_date,
                initial_weight_kg=payload.avg_weight_kg,
                current_weight_kg=payload.avg_weight_kg,
                target_weight_kg=payload.target_weight_kg,
                purchase_price=payload.unit_price,
                estimated_value=payload.unit_price,
                current_cage_id=payload.cage_id,
                season_id=payload.season_id,
                batch_id=payload.batch_id,
                sale_status=sale_status,
            )
            db.add(goat)
            db.flush()

            db.add(
                PurchaseItem(
                    purchase_id=purchase.id,
                    goat_id=goat.id,
                    goat_code=goat_code,
                    species=goat.species,
                    breed=goat.breed,
                    gender=gender,
                    weight_kg=payload.avg_weight_kg,
                    unit_price=payload.unit_price,
                )
            )
            db.add(
                WeightRecord(
                    goat_id=goat.id,
                    season_id=payload.season_id,
                    cage_id=payload.cage_id,
                    measurement_date=payload.purchase_date,
                    current_weight_kg=payload.avg_weight_kg,
                    previous_weight_kg=payload.avg_weight_kg,
                    weight_gained_kg=0.0,
                    days_since_previous=0,
                    average_daily_gain_kg=0.0,
                    target_weight_kg=payload.target_weight_kg,
                    remaining_weight_kg=max(0.0, round(payload.target_weight_kg - payload.avg_weight_kg, 2)),
                    recorded_by=user.id,
                    notes=f"Initial purchase weight ({purchase_code})",
                )
            )
            if payload.cage_id:
                db.add(
                    CageAssignment(
                        goat_id=goat.id,
                        cage_id=payload.cage_id,
                        assigned_date=payload.purchase_date,
                        is_current=True,
                        assigned_by=user.id,
                        override_capacity=payload.override_capacity,
                    )
                )

    log_audit(
        db,
        action="CREATE",
        entity_type="purchase",
        entity_id=purchase.id,
        user=user,
        details={"purchase_code": purchase_code, "qty": payload.goat_quantity, "total": total_amount},
    )
    db.commit()
    db.refresh(purchase)
    return _enrich_purchase(db, purchase)


@router.post("/{purchase_id}/attachment")
def upload_purchase_attachment(
    purchase_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase not found.")

    ext = Path(file.filename or "file").suffix
    saved_name = f"purchase_{purchase_id}_{uuid4().hex[:8]}{ext}"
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
        entity_type="purchase",
        entity_id=purchase_id,
        uploaded_by=user.id,
    )
    db.add(attachment)
    db.flush()
    purchase.invoice_attachment_id = attachment.id
    db.commit()
    return {"attachment_id": attachment.id, "file_path": attachment.file_path, "original_name": attachment.original_name}
