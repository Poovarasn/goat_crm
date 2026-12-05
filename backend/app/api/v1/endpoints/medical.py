import json
from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.models.entities import (
    ApplicationSetting,
    Cage,
    Goat,
    MedicalCategory,
    MedicalRecord,
    MedicalSchedule,
    Reminder,
    Season,
    User,
)
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.operations import (
    MedicalCategoryCreate,
    MedicalRecordCreate,
    MedicalRecordUpdate,
    MedicalScheduleCreate,
)
from app.services.finance import sync_medical_expense
from app.utils.codes import generate_next_code, paginate_query, safe_round

router = APIRouter(tags=["Vaccination & Medical"])


def _get_default_offsets(db: Session) -> List[int]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == "reminder_offsets_days").first()
    if row and row.value:
        try:
            vals = json.loads(row.value)
            if isinstance(vals, list):
                return [int(x) for x in vals]
        except Exception:
            pass
    return [3, 1, 0]


def _sync_medical_reminders(
    db: Session,
    record: MedicalRecord,
    offsets: List[int],
    goat_code: Optional[str] = None,
) -> None:
    db.query(Reminder).filter(
        Reminder.entity_type == "medical_record",
        Reminder.entity_id == record.id,
        Reminder.status == "Pending",
    ).delete()

    if not record.next_due_date or record.status in ("Completed", "Cancelled"):
        return

    cat_lower = record.medical_category_name.lower()
    if "deworm" in cat_lower:
        r_type = "deworming"
    elif "liver" in cat_lower:
        r_type = "liver_tonic"
    elif "vaccin" in cat_lower or "ppr" in cat_lower or "fmd" in cat_lower or "enterotox" in cat_lower:
        r_type = "vaccination"
    else:
        r_type = "medical"

    target_label = f"Goat {goat_code}" if goat_code else (f"Cage #{record.cage_id}" if record.cage_id else "Flock")
    for offset in sorted(set(offsets), reverse=True):
        remind_on = record.next_due_date - timedelta(days=offset)
        db.add(
            Reminder(
                farm_id=record.farm_id,
                title=f"{record.medical_category_name}: {record.medicine_name} ({target_label})",
                reminder_type=r_type,
                entity_type="medical_record",
                entity_id=record.id,
                due_date=record.next_due_date,
                remind_on_date=remind_on,
                offset_days=offset,
                status="Pending",
                send_email=True,
                message=(
                    f"{record.medical_category_name} ({record.medicine_name}) for {target_label} "
                    f"is due on {record.next_due_date.isoformat()}. Dosage: {record.dosage or 'As prescribed'}."
                ),
                is_sample=record.is_sample,
            )
        )


def _update_goat_health_flags(db: Session, goat: Goat) -> None:
    today = date.today()
    records = db.query(MedicalRecord).filter(MedicalRecord.goat_id == goat.id).all()
    if any(r.status == "Pending Treatment" for r in records):
        if not goat.death_status:
            goat.health_status = "Under Treatment"
    elif not goat.death_status and goat.health_status == "Under Treatment":
        goat.health_status = "Healthy"

    vax_recs = [r for r in records if "vaccin" in r.medical_category_name.lower() or "ppr" in r.medical_category_name.lower()]
    if vax_recs:
        if any(r.status == "Overdue" or (r.status == "Scheduled" and r.next_due_date and r.next_due_date < today) for r in vax_recs):
            goat.vaccination_status = "Overdue"
        elif any(r.status == "Completed" for r in vax_recs):
            goat.vaccination_status = "Up to Date"
        else:
            goat.vaccination_status = "Pending"

    dew_recs = [r for r in records if "deworm" in r.medical_category_name.lower()]
    if dew_recs:
        if any(r.status == "Overdue" or (r.status == "Scheduled" and r.next_due_date and r.next_due_date < today) for r in dew_recs):
            goat.deworming_status = "Overdue"
        elif any(r.status == "Completed" for r in dew_recs):
            goat.deworming_status = "Up to Date"
        else:
            goat.deworming_status = "Pending"


def _serialize_record(r: MedicalRecord, goats_map: dict, cages_map: dict, seasons_map: dict) -> dict:
    today = date.today()
    computed_status = r.status
    if r.status == "Scheduled" and r.next_due_date and r.next_due_date < today:
        computed_status = "Overdue"
    g = goats_map.get(r.goat_id)
    c = cages_map.get(r.cage_id)
    s = seasons_map.get(r.season_id)
    return {
        "id": r.id,
        "record_code": r.record_code,
        "goat_id": r.goat_id,
        "goat_code": g.goat_code if g else None,
        "goat_name": g.name if g else None,
        "season_id": r.season_id,
        "season_name": s.name if s else None,
        "cage_id": r.cage_id,
        "cage_number": c.cage_number if c else None,
        "batch_id": r.batch_id,
        "schedule_id": r.schedule_id,
        "category_id": r.category_id,
        "medicine_name": r.medicine_name,
        "medical_category_name": r.medical_category_name,
        "previous_date": r.previous_date,
        "administered_date": r.administered_date,
        "next_due_date": r.next_due_date,
        "dosage": r.dosage,
        "vet_instructions": r.vet_instructions,
        "batch_number": r.batch_number,
        "expiry_date": r.expiry_date,
        "cost": safe_round(r.cost),
        "administered_by": r.administered_by,
        "status": computed_status,
        "notes": r.notes,
        "is_sample": r.is_sample,
        "created_at": r.created_at,
    }


@router.get("/medical/categories")
def list_medical_categories(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(MedicalCategory).filter(MedicalCategory.is_active.is_(True)).order_by(MedicalCategory.id.asc()).all()


@router.post("/medical/categories", status_code=201)
def create_medical_category(
    payload: MedicalCategoryCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    code = (payload.code or payload.name.upper().replace(" ", "_")[:30]).strip()
    if db.query(MedicalCategory).filter((MedicalCategory.name == payload.name) | (MedicalCategory.code == code)).first():
        raise HTTPException(status_code=400, detail="Medical category already exists.")
    cat = MedicalCategory(name=payload.name.strip(), code=code, description=payload.description, is_default=False, is_active=True)
    db.add(cat)
    db.flush()
    log_audit(db, action="CREATE", entity_type="medical_category", entity_id=cat.id, user=admin)
    db.commit()
    db.refresh(cat)
    return cat


@router.get("/medical/schedules")
def list_medical_schedules(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    schedules = db.query(MedicalSchedule).order_by(MedicalSchedule.id.desc()).all()
    cats = {c.id: c.name for c in db.query(MedicalCategory).all()}
    return [
        {
            "id": sc.id,
            "category_id": sc.category_id,
            "category_name": cats.get(sc.category_id, ""),
            "season_id": sc.season_id,
            "cage_id": sc.cage_id,
            "goat_id": sc.goat_id,
            "title": sc.title,
            "medicine_name": sc.medicine_name,
            "default_dosage": sc.default_dosage,
            "interval_days": sc.interval_days,
            "instructions": sc.instructions,
            "reminder_days_before": json.loads(sc.reminder_days_before or "[3,1,0]"),
            "is_active": sc.is_active,
        }
        for sc in schedules
    ]


@router.post("/medical/schedules", status_code=201)
def create_medical_schedule(
    payload: MedicalScheduleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cat = db.query(MedicalCategory).filter(MedicalCategory.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Medical category not found.")
    sched = MedicalSchedule(
        farm_id=user.farm_id,
        category_id=cat.id,
        season_id=payload.season_id,
        cage_id=payload.cage_id,
        goat_id=payload.goat_id,
        title=payload.title,
        medicine_name=payload.medicine_name,
        default_dosage=payload.default_dosage,
        interval_days=payload.interval_days,
        instructions=payload.instructions,
        reminder_days_before=json.dumps(payload.reminder_days_before),
        created_by=user.id,
    )
    db.add(sched)
    db.flush()
    log_audit(db, action="CREATE", entity_type="medical_schedule", entity_id=sched.id, user=user)
    db.commit()
    db.refresh(sched)
    return sched


@router.get("/medical/alerts")
def medical_alerts_summary(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    today = date.today()
    upcoming_end = today + timedelta(days=7)
    records = db.query(MedicalRecord).filter(MedicalRecord.status.in_(["Scheduled", "Overdue", "Pending Treatment"])).all()
    goats_map = {g.id: g for g in db.query(Goat).all()}
    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}

    due_today = []
    overdue = []
    upcoming = []
    pending_treatments = []

    for r in records:
        item = _serialize_record(r, goats_map, cages_map, seasons_map)
        if r.status == "Pending Treatment":
            pending_treatments.append(item)
        elif r.next_due_date:
            if r.next_due_date < today or r.status == "Overdue":
                overdue.append(item)
            elif r.next_due_date == today:
                due_today.append(item)
            elif r.next_due_date <= upcoming_end:
                upcoming.append(item)

    return {
        "due_today": due_today,
        "overdue": overdue,
        "upcoming_7_days": upcoming,
        "pending_treatments": pending_treatments,
        "counts": {
            "due_today": len(due_today),
            "overdue": len(overdue),
            "upcoming_7_days": len(upcoming),
            "pending_treatments": len(pending_treatments),
        },
    }


@router.get("/medical/records")
@router.get("/vaccinations")
def list_medical_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    goat_id: Optional[int] = Query(default=None),
    season_id: Optional[int] = Query(default=None),
    cage_id: Optional[int] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(MedicalRecord)
    if goat_id:
        q = q.filter(MedicalRecord.goat_id == goat_id)
    if season_id:
        q = q.filter(MedicalRecord.season_id == season_id)
    if cage_id:
        q = q.filter(MedicalRecord.cage_id == cage_id)
    if category_id:
        q = q.filter(MedicalRecord.category_id == category_id)
    if status:
        if status == "Overdue":
            q = q.filter(
                (MedicalRecord.status == "Overdue")
                | ((MedicalRecord.status == "Scheduled") & (MedicalRecord.next_due_date < date.today()))
            )
        else:
            q = q.filter(MedicalRecord.status == status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (MedicalRecord.medicine_name.ilike(like))
            | (MedicalRecord.medical_category_name.ilike(like))
            | (MedicalRecord.record_code.ilike(like))
        )

    q = q.order_by(MedicalRecord.next_due_date.asc().nullslast(), MedicalRecord.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    goats_map = {g.id: g for g in db.query(Goat).all()}
    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    paged["items"] = [_serialize_record(r, goats_map, cages_map, seasons_map) for r in paged["items"]]
    return paged


@router.post("/medical/records", status_code=201)
@router.post("/vaccinations", status_code=201)
def create_medical_record(
    payload: MedicalRecordCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cat = db.query(MedicalCategory).filter(MedicalCategory.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Medical category not found.")

    offsets = payload.reminder_days_before if payload.reminder_days_before is not None else _get_default_offsets(db)

    # Determine target goats (single goat, explicit goat_ids, whole cage, or whole batch/season)
    target_goats: List[Goat] = []
    if payload.goat_id:
        g = db.query(Goat).filter(Goat.id == payload.goat_id).first()
        if not g:
            raise HTTPException(status_code=404, detail="Goat not found.")
        target_goats = [g]
    elif payload.goat_ids:
        target_goats = db.query(Goat).filter(Goat.id.in_(payload.goat_ids)).all()
    elif payload.cage_id:
        target_goats = (
            db.query(Goat)
            .filter(Goat.current_cage_id == payload.cage_id, Goat.death_status.is_(False), Goat.sale_status != "Sold")
            .all()
        )
    elif payload.batch_id:
        target_goats = (
            db.query(Goat)
            .filter(Goat.batch_id == payload.batch_id, Goat.death_status.is_(False), Goat.sale_status != "Sold")
            .all()
        )
    elif payload.season_id:
        target_goats = (
            db.query(Goat)
            .filter(Goat.season_id == payload.season_id, Goat.death_status.is_(False), Goat.sale_status != "Sold")
            .all()
        )

    created_records: List[MedicalRecord] = []
    if target_goats:
        per_goat_cost = round(payload.cost / len(target_goats), 2) if len(target_goats) > 1 and payload.cost > 0 else payload.cost
        for g in target_goats:
            code = generate_next_code(db, MedicalRecord, MedicalRecord.record_code, "MED-", 5)
            rec = MedicalRecord(
                record_code=code,
                farm_id=user.farm_id,
                goat_id=g.id,
                season_id=payload.season_id or g.season_id,
                cage_id=payload.cage_id or g.current_cage_id,
                batch_id=payload.batch_id or g.batch_id,
                schedule_id=payload.schedule_id,
                category_id=cat.id,
                medicine_name=payload.medicine_name.strip(),
                medical_category_name=cat.name,
                previous_date=payload.previous_date,
                administered_date=payload.administered_date,
                next_due_date=payload.next_due_date,
                dosage=payload.dosage,
                vet_instructions=payload.vet_instructions,
                batch_number=payload.batch_number,
                expiry_date=payload.expiry_date,
                cost=per_goat_cost,
                administered_by=payload.administered_by,
                status=payload.status,
                notes=payload.notes,
                created_by=user.id,
            )
            db.add(rec)
            db.flush()
            sync_medical_expense(db, rec, user.id)
            _sync_medical_reminders(db, rec, offsets, goat_code=g.goat_code)
            _update_goat_health_flags(db, g)
            created_records.append(rec)
    else:
        code = generate_next_code(db, MedicalRecord, MedicalRecord.record_code, "MED-", 5)
        rec = MedicalRecord(
            record_code=code,
            farm_id=user.farm_id,
            season_id=payload.season_id,
            cage_id=payload.cage_id,
            batch_id=payload.batch_id,
            schedule_id=payload.schedule_id,
            category_id=cat.id,
            medicine_name=payload.medicine_name.strip(),
            medical_category_name=cat.name,
            previous_date=payload.previous_date,
            administered_date=payload.administered_date,
            next_due_date=payload.next_due_date,
            dosage=payload.dosage,
            vet_instructions=payload.vet_instructions,
            batch_number=payload.batch_number,
            expiry_date=payload.expiry_date,
            cost=payload.cost,
            administered_by=payload.administered_by,
            status=payload.status,
            notes=payload.notes,
            created_by=user.id,
        )
        db.add(rec)
        db.flush()
        sync_medical_expense(db, rec, user.id)
        _sync_medical_reminders(db, rec, offsets)
        created_records.append(rec)

    log_audit(db, action="CREATE", entity_type="medical_record", user=user, details={"count": len(created_records), "category": cat.name})
    db.commit()
    return {"created_count": len(created_records), "message": f"Created {len(created_records)} medical record(s)."}


@router.put("/medical/records/{record_id}")
@router.put("/vaccinations/{record_id}")
def update_medical_record(
    record_id: int,
    payload: MedicalRecordUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rec = db.query(MedicalRecord).filter(MedicalRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Medical record not found.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)

    sync_medical_expense(db, rec, user.id)
    goat = db.query(Goat).filter(Goat.id == rec.goat_id).first() if rec.goat_id else None
    _sync_medical_reminders(db, rec, _get_default_offsets(db), goat_code=goat.goat_code if goat else None)
    if goat:
        _update_goat_health_flags(db, goat)

    log_audit(db, action="UPDATE", entity_type="medical_record", entity_id=rec.id, user=user)
    db.commit()
    db.refresh(rec)
    return {"message": "Medical record updated.", "id": rec.id, "status": rec.status}


@router.delete("/medical/records/{record_id}", response_model=MessageResponse)
def delete_medical_record(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rec = db.query(MedicalRecord).filter(MedicalRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Medical record not found.")
    goat = db.query(Goat).filter(Goat.id == rec.goat_id).first() if rec.goat_id else None
    rec.status = "Cancelled"
    sync_medical_expense(db, rec, user.id)
    db.query(Reminder).filter(Reminder.entity_type == "medical_record", Reminder.entity_id == rec.id).delete()
    db.delete(rec)
    db.flush()
    if goat:
        _update_goat_health_flags(db, goat)
    log_audit(db, action="DELETE", entity_type="medical_record", entity_id=record_id, user=user)
    db.commit()
    return MessageResponse(message="Medical record deleted.")
