import io
import shutil
from datetime import date
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v1.endpoints.cages import validate_cage_capacity
from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    BreedingRecord,
    Cage,
    CageAssignment,
    CageTransfer,
    Expense,
    Goat,
    GoatPhoto,
    MedicalRecord,
    Purchase,
    Sale,
    SaleItem,
    Season,
    Supplier,
    User,
    WeightRecord,
)
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.operations import GoatBulkCreateRequest, GoatCreate, GoatOut, GoatUpdate
from app.utils.codes import generate_goat_qr_code, generate_next_code, paginate_query, safe_round

router = APIRouter(prefix="/goats", tags=["Goats"])


def _resolve_purpose_and_sale(
    gender: str,
    purpose: Optional[str],
    is_for_sale: Optional[bool],
    ready: bool,
) -> tuple[str, bool, str]:
    resolved_purpose = purpose or ("Breeding" if gender == "Female" else "Sale")
    resolved_for_sale = (resolved_purpose != "Breeding") if is_for_sale is None else is_for_sale
    if not resolved_for_sale:
        sale_status = "Not for Sale"
    else:
        sale_status = "Ready for Sale" if ready else "Available"
    return resolved_purpose, resolved_for_sale, sale_status


def _enrich_goat(db: Session, g: Goat, cages_map: dict, seasons_map: dict, suppliers_map: dict) -> GoatOut:
    cage = cages_map.get(g.current_cage_id)
    season = seasons_map.get(g.season_id)
    supplier = suppliers_map.get(g.supplier_id)
    return GoatOut(
        id=g.id,
        goat_code=g.goat_code,
        qr_code_value=g.qr_code_value,
        qr_image_path=g.qr_image_path,
        name=g.name,
        species=g.species,
        breed=g.breed,
        gender=g.gender,
        purpose=g.purpose,
        is_for_sale=g.is_for_sale,
        age_group=g.age_group,
        date_of_birth=g.date_of_birth,
        parent_sire_id=g.parent_sire_id,
        parent_dam_id=g.parent_dam_id,
        purchase_id=g.purchase_id,
        supplier_id=g.supplier_id,
        supplier_name=supplier.name if supplier else None,
        purchase_date=g.purchase_date,
        initial_weight_kg=safe_round(g.initial_weight_kg),
        current_weight_kg=safe_round(g.current_weight_kg),
        target_weight_kg=safe_round(g.target_weight_kg),
        purchase_price=safe_round(g.purchase_price),
        estimated_value=safe_round(g.estimated_value),
        current_cage_id=g.current_cage_id,
        cage_number=cage.cage_number if cage else None,
        cage_name=cage.name if cage else None,
        season_id=g.season_id,
        season_name=season.name if season else None,
        batch_id=g.batch_id,
        health_status=g.health_status,
        vaccination_status=g.vaccination_status,
        deworming_status=g.deworming_status,
        sale_status=g.sale_status,
        death_status=g.death_status,
        death_date=g.death_date,
        death_reason=g.death_reason,
        primary_photo_path=g.primary_photo_path,
        notes=g.notes,
        is_sample=g.is_sample,
        created_at=g.created_at,
    )


def _create_single_goat(db: Session, payload: GoatCreate, user: User) -> Goat:
    if payload.current_cage_id:
        validate_cage_capacity(db, payload.current_cage_id, 1, payload.override_capacity, user)

    goat_code = payload.goat_code.strip().upper() if payload.goat_code else generate_next_code(db, Goat, Goat.goat_code, "G", 4)
    if db.query(Goat).filter(Goat.goat_code == goat_code).first():
        raise HTTPException(status_code=400, detail=f"Goat ID {goat_code} already exists.")

    qr_val = f"GOATFARM:{goat_code}"
    qr_path = generate_goat_qr_code(goat_code, qr_val)
    cur_w = payload.current_weight_kg if payload.current_weight_kg is not None else payload.initial_weight_kg
    est_val = payload.estimated_value if payload.estimated_value is not None else payload.purchase_price
    ready = cur_w >= payload.target_weight_kg
    purpose, is_for_sale, sale_status = _resolve_purpose_and_sale(
        payload.gender, payload.purpose, payload.is_for_sale, ready
    )

    goat = Goat(
        farm_id=user.farm_id,
        goat_code=goat_code,
        qr_code_value=qr_val,
        qr_image_path=qr_path,
        name=payload.name or f"{payload.breed} {goat_code}",
        species=payload.species,
        breed=payload.breed.strip(),
        gender=payload.gender,
        purpose=purpose,
        is_for_sale=is_for_sale,
        age_group=payload.age_group,
        date_of_birth=payload.date_of_birth,
        purchase_date=payload.purchase_date or date.today(),
        supplier_id=payload.supplier_id,
        parent_sire_id=payload.parent_sire_id,
        parent_dam_id=payload.parent_dam_id,
        initial_weight_kg=payload.initial_weight_kg,
        current_weight_kg=cur_w,
        target_weight_kg=payload.target_weight_kg,
        purchase_price=payload.purchase_price,
        estimated_value=est_val,
        current_cage_id=payload.current_cage_id,
        season_id=payload.season_id,
        batch_id=payload.batch_id,
        health_status=payload.health_status,
        sale_status=sale_status,
        notes=payload.notes,
    )
    db.add(goat)
    db.flush()

    db.add(
        WeightRecord(
            goat_id=goat.id,
            season_id=goat.season_id,
            cage_id=goat.current_cage_id,
            measurement_date=goat.purchase_date or date.today(),
            current_weight_kg=cur_w,
            previous_weight_kg=payload.initial_weight_kg,
            weight_gained_kg=round(cur_w - payload.initial_weight_kg, 2),
            days_since_previous=0,
            average_daily_gain_kg=0.0,
            target_weight_kg=goat.target_weight_kg,
            remaining_weight_kg=max(0.0, round(goat.target_weight_kg - cur_w, 2)),
            recorded_by=user.id,
            notes="Initial weight at registration",
        )
    )
    if goat.current_cage_id:
        db.add(
            CageAssignment(
                goat_id=goat.id,
                cage_id=goat.current_cage_id,
                assigned_date=goat.purchase_date or date.today(),
                is_current=True,
                assigned_by=user.id,
                override_capacity=payload.override_capacity,
            )
        )
    return goat


@router.get("", response_model=PaginatedResponse[GoatOut])
def list_goats(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None),
    season_id: Optional[int] = Query(default=None),
    cage_id: Optional[int] = Query(default=None),
    species: Optional[str] = Query(default=None),
    gender: Optional[str] = Query(default=None),
    purpose: Optional[str] = Query(default=None),
    for_sale_only: Optional[bool] = Query(default=None),
    breed: Optional[str] = Query(default=None),
    health_status: Optional[str] = Query(default=None),
    sale_status: Optional[str] = Query(default=None),
    include_sold: bool = Query(default=True),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Goat)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Goat.goat_code.ilike(like)) | (Goat.name.ilike(like)) | (Goat.breed.ilike(like)) | (Goat.qr_code_value.ilike(like)))
    if season_id:
        q = q.filter(Goat.season_id == season_id)
    if cage_id:
        q = q.filter(Goat.current_cage_id == cage_id)
    if species:
        q = q.filter(Goat.species == species)
    if gender:
        q = q.filter(Goat.gender == gender)
    if purpose:
        q = q.filter(Goat.purpose == purpose)
    if for_sale_only is True:
        q = q.filter(Goat.is_for_sale.is_(True), Goat.sale_status != "Not for Sale")
    elif for_sale_only is False:
        q = q.filter(Goat.is_for_sale.is_(False))
    if breed:
        q = q.filter(Goat.breed == breed)
    if health_status:
        q = q.filter(Goat.health_status == health_status)
    if sale_status:
        q = q.filter(Goat.sale_status == sale_status)
    if not include_sold:
        q = q.filter(Goat.sale_status != "Sold", Goat.death_status.is_(False))

    q = q.order_by(Goat.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    suppliers_map = {s.id: s for s in db.query(Supplier).all()}
    paged["items"] = [_enrich_goat(db, g, cages_map, seasons_map, suppliers_map) for g in paged["items"]]
    return paged


@router.post("", response_model=GoatOut, status_code=201)
def create_goat(payload: GoatCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    goat = _create_single_goat(db, payload, user)
    log_audit(db, action="CREATE", entity_type="goat", entity_id=goat.id, user=user, details={"goat_code": goat.goat_code})
    db.commit()
    db.refresh(goat)
    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    suppliers_map = {s.id: s for s in db.query(Supplier).all()}
    return _enrich_goat(db, goat, cages_map, seasons_map, suppliers_map)


@router.post("/bulk", response_model=MessageResponse, status_code=201)
def bulk_create_goats(
    payload: GoatBulkCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    created = 0
    for item in payload.goats:
        _create_single_goat(db, item, user)
        created += 1
    log_audit(db, action="BULK_CREATE", entity_type="goat", user=user, details={"count": created})
    db.commit()
    return MessageResponse(message=f"Successfully registered {created} goat(s).")


@router.post("/import-excel", response_model=MessageResponse)
async def import_goats_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = await file.read()
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="Excel sheet is empty or missing data rows.")

    headers = [str(h or "").strip().lower() for h in rows[0]]
    cages_by_num = {c.cage_number.lower(): c.id for c in db.query(Cage).all()}
    seasons_by_code = {s.code.lower(): s.id for s in db.query(Season).all()}

    created = 0
    for idx, r in enumerate(rows[1:], start=2):
        if not any(r):
            continue
        row_map = {headers[i]: r[i] for i in range(min(len(headers), len(r)))}
        species = str(row_map.get("species") or "Goat").strip().capitalize()
        if species not in ("Goat", "Sheep"):
            species = "Goat"
        breed = str(row_map.get("breed") or "Boer").strip()
        gender = str(row_map.get("gender") or "Male").strip().capitalize()
        if gender not in ("Male", "Female"):
            gender = "Male"
        purpose_raw = str(row_map.get("purpose") or "").strip().capitalize()
        purpose = purpose_raw if purpose_raw in ("Breeding", "Sale") else None
        age_group = str(row_map.get("age_group") or "Kid").strip().capitalize()
        if age_group not in ("Kid", "Mature"):
            age_group = "Kid"

        cage_key = str(row_map.get("cage_number") or "").strip().lower()
        season_key = str(row_map.get("season_code") or "").strip().lower()
        payload = GoatCreate(
            goat_code=str(row_map.get("goat_code") or "").strip() or None,
            name=str(row_map.get("name") or "").strip() or None,
            species=species,
            breed=breed,
            gender=gender,
            purpose=purpose,
            age_group=age_group,
            initial_weight_kg=float(row_map.get("initial_weight_kg") or row_map.get("weight") or 12.0),
            current_weight_kg=float(row_map.get("current_weight_kg") or row_map.get("weight") or 12.0),
            target_weight_kg=float(row_map.get("target_weight_kg") or 25.0),
            purchase_price=float(row_map.get("purchase_price") or 5000.0),
            current_cage_id=cages_by_num.get(cage_key),
            season_id=seasons_by_code.get(season_key),
            notes=str(row_map.get("notes") or "") or None,
        )
        _create_single_goat(db, payload, user)
        created += 1

    log_audit(db, action="EXCEL_IMPORT", entity_type="goat", user=user, details={"imported": created})
    db.commit()
    return MessageResponse(message=f"Imported {created} goat record(s) from Excel.")


@router.get("/export-excel")
def export_goats_excel(
    season_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Goat)
    if season_id:
        q = q.filter(Goat.season_id == season_id)
    goats = q.order_by(Goat.goat_code.asc()).all()
    cages = {c.id: c.cage_number for c in db.query(Cage).all()}
    seasons = {s.id: s.code for s in db.query(Season).all()}

    wb = Workbook()
    ws = wb.active
    ws.title = "Goats"
    ws.append([
        "goat_code", "name", "species", "breed", "gender", "purpose", "is_for_sale", "age_group",
        "initial_weight_kg", "current_weight_kg", "target_weight_kg",
        "purchase_price", "cage_number", "season_code",
        "health_status", "vaccination_status", "sale_status", "death_status",
    ])
    for g in goats:
        ws.append([
            g.goat_code, g.name, g.species, g.breed, g.gender, g.purpose, "Yes" if g.is_for_sale else "No", g.age_group,
            g.initial_weight_kg, g.current_weight_kg, g.target_weight_kg,
            g.purchase_price, cages.get(g.current_cage_id, ""), seasons.get(g.season_id, ""),
            g.health_status, g.vaccination_status, g.sale_status, "Yes" if g.death_status else "No",
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=goats_export.xlsx"},
    )


@router.get("/lookup/{code}")
def lookup_goat_by_code(code: str, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    clean = code.strip()
    if clean.upper().startswith("GOATFARM:"):
        clean = clean.split(":", 1)[1].strip()
    goat = db.query(Goat).filter((Goat.goat_code == clean.upper()) | (Goat.qr_code_value == code.strip())).first()
    if not goat:
        raise HTTPException(status_code=404, detail=f"No goat found for code/QR '{code}'.")
    return get_goat_profile(goat.id, db, _user)


@router.get("/{goat_id}")
def get_goat_profile(goat_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    goat = db.query(Goat).filter(Goat.id == goat_id).first()
    if not goat:
        raise HTTPException(status_code=404, detail="Goat not found.")

    if not goat.qr_image_path:
        goat.qr_image_path = generate_goat_qr_code(goat.goat_code, goat.qr_code_value)
        db.commit()

    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    suppliers_map = {s.id: s for s in db.query(Supplier).all()}

    purchase = db.query(Purchase).filter(Purchase.id == goat.purchase_id).first() if goat.purchase_id else None
    weights = (
        db.query(WeightRecord)
        .filter(WeightRecord.goat_id == goat.id)
        .order_by(WeightRecord.measurement_date.asc(), WeightRecord.id.asc())
        .all()
    )
    medicals = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.goat_id == goat.id)
        .order_by(MedicalRecord.next_due_date.desc(), MedicalRecord.id.desc())
        .all()
    )
    transfers = (
        db.query(CageTransfer)
        .filter(CageTransfer.goat_id == goat.id)
        .order_by(CageTransfer.transfer_date.desc(), CageTransfer.id.desc())
        .all()
    )
    sale_item = db.query(SaleItem).filter(SaleItem.goat_id == goat.id).first()
    sale = db.query(Sale).filter(Sale.id == sale_item.sale_id).first() if sale_item else None
    photos = db.query(GoatPhoto).filter(GoatPhoto.goat_id == goat.id).order_by(GoatPhoto.uploaded_at.desc()).all()
    expenses = db.query(Expense).filter(Expense.goat_id == goat.id, Expense.source_type != "purchase").all()
    breeding_records = (
        db.query(BreedingRecord)
        .filter((BreedingRecord.dam_id == goat.id) | (BreedingRecord.sire_id == goat.id))
        .order_by(BreedingRecord.mating_date.desc(), BreedingRecord.id.desc())
        .all()
    )
    offspring = (
        db.query(Goat)
        .filter((Goat.parent_dam_id == goat.id) | (Goat.parent_sire_id == goat.id))
        .order_by(Goat.id.desc())
        .all()
    )

    return {
        "goat": _enrich_goat(db, goat, cages_map, seasons_map, suppliers_map),
        "purchase": {
            "id": purchase.id,
            "purchase_code": purchase.purchase_code,
            "purchase_date": purchase.purchase_date,
            "unit_price": purchase.unit_price,
            "supplier_name": suppliers_map[purchase.supplier_id].name if purchase.supplier_id in suppliers_map else None,
        } if purchase else None,
        "weights": [
            {
                "id": w.id,
                "measurement_date": w.measurement_date,
                "current_weight_kg": w.current_weight_kg,
                "previous_weight_kg": w.previous_weight_kg,
                "weight_gained_kg": w.weight_gained_kg,
                "average_daily_gain_kg": w.average_daily_gain_kg,
                "remaining_weight_kg": w.remaining_weight_kg,
                "estimated_maturity_date": w.estimated_maturity_date,
                "notes": w.notes,
            }
            for w in weights
        ],
        "medical_history": [
            {
                "id": m.id,
                "record_code": m.record_code,
                "medical_category_name": m.medical_category_name,
                "medicine_name": m.medicine_name,
                "administered_date": m.administered_date,
                "next_due_date": m.next_due_date,
                "dosage": m.dosage,
                "cost": m.cost,
                "status": m.status,
                "notes": m.notes,
            }
            for m in medicals
        ],
        "cage_transfers": [
            {
                "id": t.id,
                "transfer_date": t.transfer_date,
                "from_cage": cages_map[t.from_cage_id].cage_number if t.from_cage_id in cages_map else "Unassigned",
                "to_cage": cages_map[t.to_cage_id].cage_number if t.to_cage_id in cages_map else "",
                "reason": t.reason,
            }
            for t in transfers
        ],
        "sale": {
            "sale_id": sale.id,
            "sale_code": sale.sale_code,
            "sale_date": sale.sale_date,
            "final_amount": sale.final_amount,
            "line_total": sale_item.line_total if sale_item else 0.0,
        } if sale else None,
        "photos": [{"id": p.id, "file_path": p.file_path, "caption": p.caption, "is_primary": p.is_primary} for p in photos],
        "expenses": [{"id": e.id, "expense_date": e.expense_date, "category": e.category, "amount": e.amount, "description": e.description} for e in expenses],
        "breeding_records": [
            {
                "id": b.id,
                "breeding_code": b.breeding_code,
                "mating_date": b.mating_date,
                "expected_due_date": b.expected_due_date,
                "actual_delivery_date": b.actual_delivery_date,
                "status": b.status,
                "kids_born_count": b.kids_born_count,
                "male_kids_count": b.male_kids_count,
                "female_kids_count": b.female_kids_count,
                "stillborn_count": b.stillborn_count,
                "notes": b.notes,
            }
            for b in breeding_records
        ],
        "offspring": [
            {
                "id": kid.id,
                "goat_code": kid.goat_code,
                "name": kid.name,
                "species": kid.species,
                "gender": kid.gender,
                "purpose": kid.purpose,
                "is_for_sale": kid.is_for_sale,
                "sale_status": kid.sale_status,
                "date_of_birth": kid.date_of_birth,
            }
            for kid in offspring
        ],
    }


@router.put("/{goat_id}", response_model=GoatOut)
def update_goat(
    goat_id: int,
    payload: GoatUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goat = db.query(Goat).filter(Goat.id == goat_id).first()
    if not goat:
        raise HTTPException(status_code=404, detail="Goat not found.")

    data = payload.model_dump(exclude_unset=True)
    override = data.pop("override_capacity", False)

    if "current_cage_id" in data and data["current_cage_id"] != goat.current_cage_id:
        new_cage_id = data["current_cage_id"]
        if new_cage_id:
            validate_cage_capacity(db, new_cage_id, 1, override, user)
            db.add(
                CageTransfer(
                    goat_id=goat.id,
                    from_cage_id=goat.current_cage_id,
                    to_cage_id=new_cage_id,
                    transfer_date=date.today(),
                    reason="Profile update",
                    transferred_by=user.id,
                    override_capacity=override,
                )
            )
        for ca in db.query(CageAssignment).filter(CageAssignment.goat_id == goat.id, CageAssignment.is_current.is_(True)).all():
            ca.is_current = False
            ca.released_date = date.today()
        if new_cage_id:
            db.add(
                CageAssignment(
                    goat_id=goat.id,
                    cage_id=new_cage_id,
                    assigned_date=date.today(),
                    is_current=True,
                    assigned_by=user.id,
                    override_capacity=override,
                )
            )

    for k, v in data.items():
        setattr(goat, k, v)

    if goat.sale_status != "Sold":
        if "purpose" in data and "is_for_sale" not in data:
            goat.is_for_sale = goat.purpose != "Breeding"
        if not goat.is_for_sale:
            goat.sale_status = "Not for Sale"
        elif goat.sale_status == "Not for Sale":
            goat.sale_status = "Ready for Sale" if goat.current_weight_kg >= goat.target_weight_kg else "Available"

    if goat.death_status:
        goat.health_status = "Deceased"
        if not goat.death_date:
            goat.death_date = date.today()

    log_audit(db, action="UPDATE", entity_type="goat", entity_id=goat.id, user=user)
    db.commit()
    db.refresh(goat)
    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    suppliers_map = {s.id: s for s in db.query(Supplier).all()}
    return _enrich_goat(db, goat, cages_map, seasons_map, suppliers_map)


@router.post("/{goat_id}/photo")
def upload_goat_photo(
    goat_id: int,
    file: UploadFile = File(...),
    caption: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    goat = db.query(Goat).filter(Goat.id == goat_id).first()
    if not goat:
        raise HTTPException(status_code=404, detail="Goat not found.")

    ext = Path(file.filename or "photo.jpg").suffix or ".jpg"
    fname = f"{goat.goat_code}_{uuid4().hex[:8]}{ext}"
    dest = settings.UPLOAD_DIR / "goats" / fname
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    rel_path = f"/uploads/goats/{fname}"
    for existing in db.query(GoatPhoto).filter(GoatPhoto.goat_id == goat.id).all():
        existing.is_primary = False

    photo = GoatPhoto(goat_id=goat.id, file_path=rel_path, caption=caption, is_primary=True)
    goat.primary_photo_path = rel_path
    db.add(photo)
    db.commit()
    return {"id": photo.id, "file_path": rel_path}


@router.delete("/{goat_id}", response_model=MessageResponse)
def delete_goat(goat_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    goat = db.query(Goat).filter(Goat.id == goat_id).first()
    if not goat:
        raise HTTPException(status_code=404, detail="Goat not found.")
    if db.query(SaleItem).filter(SaleItem.goat_id == goat_id).first():
        raise HTTPException(status_code=400, detail="Cannot delete a goat linked to a confirmed sale.")
    db.delete(goat)
    log_audit(db, action="DELETE", entity_type="goat", entity_id=goat_id, user=user)
    db.commit()
    return MessageResponse(message=f"Goat {goat.goat_code} deleted.")
