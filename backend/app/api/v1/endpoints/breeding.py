from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    BreedingRecord,
    Cage,
    CageAssignment,
    Goat,
    Season,
    User,
    WeightRecord,
)
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.operations import (
    BreedingDeliveryUpdate,
    BreedingRecordCreate,
    BreedingRecordOut,
)
from app.utils.codes import generate_goat_qr_code, generate_next_code, safe_round

router = APIRouter(prefix="/breeding", tags=["Breeding & Monitoring"])

GESTATION_DAYS = 150
RECOVERY_DAYS = 30
OVERDUE_BREEDING_DAYS = 60


def _enrich_breeding(b: BreedingRecord, goats_map: dict[int, Goat]) -> BreedingRecordOut:
    dam = goats_map.get(b.dam_id)
    sire = goats_map.get(b.sire_id) if b.sire_id else None
    return BreedingRecordOut(
        id=b.id,
        breeding_code=b.breeding_code,
        dam_id=b.dam_id,
        dam_code=dam.goat_code if dam else "",
        dam_name=dam.name if dam else None,
        sire_id=b.sire_id,
        sire_code=sire.goat_code if sire else None,
        sire_name=sire.name if sire else None,
        species=b.species,
        mating_date=b.mating_date,
        expected_due_date=b.expected_due_date,
        actual_delivery_date=b.actual_delivery_date,
        status=b.status,
        kids_born_count=b.kids_born_count,
        male_kids_count=b.male_kids_count,
        female_kids_count=b.female_kids_count,
        stillborn_count=b.stillborn_count,
        notes=b.notes,
        is_sample=b.is_sample,
        created_at=b.created_at,
    )


def _register_offspring(
    db: Session,
    dam: Goat,
    sire_id: Optional[int],
    delivery_date: date,
    male_count: int,
    female_count: int,
    initial_weight_kg: float,
    target_weight_kg: float,
    user: User,
) -> list[str]:
    created_codes: list[str] = []
    genders = ["Male"] * male_count + ["Female"] * female_count
    for gender in genders:
        goat_code = generate_next_code(db, Goat, Goat.goat_code, "G", 4)
        qr_val = f"GOATFARM:{goat_code}"
        qr_path = generate_goat_qr_code(goat_code, qr_val)
        is_female = gender == "Female"
        purpose = "Breeding" if is_female else "Sale"
        is_for_sale = not is_female
        sale_status = "Not for Sale" if not is_for_sale else "Available"

        kid = Goat(
            farm_id=user.farm_id,
            goat_code=goat_code,
            qr_code_value=qr_val,
            qr_image_path=qr_path,
            name=f"{dam.breed} {goat_code}",
            species=dam.species,
            breed=dam.breed,
            gender=gender,
            purpose=purpose,
            is_for_sale=is_for_sale,
            age_group="Kid",
            date_of_birth=delivery_date,
            purchase_date=delivery_date,
            parent_dam_id=dam.id,
            parent_sire_id=sire_id,
            initial_weight_kg=initial_weight_kg,
            current_weight_kg=initial_weight_kg,
            target_weight_kg=target_weight_kg,
            purchase_price=0.0,
            estimated_value=0.0,
            current_cage_id=dam.current_cage_id,
            season_id=dam.season_id,
            batch_id=dam.batch_id,
            health_status="Healthy",
            sale_status=sale_status,
            notes=f"Born to {dam.goat_code} on {delivery_date.isoformat()}",
        )
        db.add(kid)
        db.flush()

        db.add(
            WeightRecord(
                goat_id=kid.id,
                season_id=kid.season_id,
                cage_id=kid.current_cage_id,
                measurement_date=delivery_date,
                current_weight_kg=initial_weight_kg,
                previous_weight_kg=initial_weight_kg,
                weight_gained_kg=0.0,
                days_since_previous=0,
                average_daily_gain_kg=0.0,
                target_weight_kg=target_weight_kg,
                remaining_weight_kg=max(0.0, round(target_weight_kg - initial_weight_kg, 2)),
                recorded_by=user.id,
                notes=f"Birth weight (Dam: {dam.goat_code})",
            )
        )
        if kid.current_cage_id:
            db.add(
                CageAssignment(
                    goat_id=kid.id,
                    cage_id=kid.current_cage_id,
                    assigned_date=delivery_date,
                    is_current=True,
                    assigned_by=user.id,
                    override_capacity=True,
                )
            )
        created_codes.append(goat_code)
    return created_codes


def compute_female_monitoring(
    female: Goat,
    records: list[BreedingRecord],
    today: date,
    cages_map: dict[int, Cage],
    seasons_map: dict[int, Season],
) -> dict:
    delivered = [r for r in records if r.status == "Delivered" and r.actual_delivery_date is not None]
    delivered.sort(key=lambda r: r.actual_delivery_date or date.min, reverse=True)
    deliveries_this_year = sum(1 for r in delivered if r.actual_delivery_date and r.actual_delivery_date.year == today.year)
    last_delivery = delivered[0] if delivered else None
    last_delivery_date = last_delivery.actual_delivery_date if last_delivery else None

    active_preg = next((r for r in records if r.status == "Bred / Pregnant"), None)
    days_until_due: Optional[int] = None
    next_recommended_breeding_date: Optional[date] = None

    if active_preg:
        if active_preg.expected_due_date:
            days_until_due = (active_preg.expected_due_date - today).days
            if days_until_due < 0:
                monitoring_status = "Overdue Delivery"
            elif days_until_due <= 15:
                monitoring_status = "Due Soon"
            else:
                monitoring_status = "Pregnant"
        else:
            monitoring_status = "Pregnant"
    else:
        if last_delivery_date:
            next_recommended_breeding_date = last_delivery_date + timedelta(days=RECOVERY_DAYS)
            days_since_delivery = (today - last_delivery_date).days
        else:
            next_recommended_breeding_date = today
            days_since_delivery = None

        if deliveries_this_year >= 2:
            monitoring_status = "Target Met (2/2)"
        elif female.age_group == "Kid":
            monitoring_status = "Young (Kid)"
        elif last_delivery_date and days_since_delivery is not None and days_since_delivery < RECOVERY_DAYS:
            monitoring_status = "Recovery / Lactating"
        elif last_delivery_date is None or (days_since_delivery is not None and days_since_delivery > OVERDUE_BREEDING_DAYS):
            monitoring_status = "Overdue for Breeding"
        else:
            monitoring_status = "Ready for Breeding"

    cage = cages_map.get(female.current_cage_id) if female.current_cage_id else None
    season = seasons_map.get(female.season_id) if female.season_id else None

    return {
        "goat_id": female.id,
        "goat_code": female.goat_code,
        "name": female.name,
        "species": female.species,
        "breed": female.breed,
        "age_group": female.age_group,
        "purpose": female.purpose,
        "is_for_sale": female.is_for_sale,
        "sale_status": female.sale_status,
        "health_status": female.health_status,
        "current_weight_kg": safe_round(female.current_weight_kg),
        "cage_number": cage.cage_number if cage else None,
        "season_name": season.name if season else None,
        "deliveries_this_year": deliveries_this_year,
        "yearly_target": 2,
        "total_deliveries": len(delivered),
        "total_kids_born": sum(r.kids_born_count for r in delivered),
        "total_male_kids": sum(r.male_kids_count for r in delivered),
        "total_female_kids": sum(r.female_kids_count for r in delivered),
        "last_delivery_date": last_delivery_date,
        "active_breeding_id": active_preg.id if active_preg else None,
        "active_breeding_code": active_preg.breeding_code if active_preg else None,
        "active_mating_date": active_preg.mating_date if active_preg else None,
        "expected_due_date": active_preg.expected_due_date if active_preg else None,
        "days_until_due": days_until_due,
        "next_recommended_breeding_date": next_recommended_breeding_date,
        "monitoring_status": monitoring_status,
    }


@router.get("/monitor")
def get_breeding_monitor(
    species: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    today = date.today()
    q = db.query(Goat).filter(
        Goat.gender == "Female",
        Goat.death_status.is_(False),
        Goat.sale_status != "Sold",
    )
    if species:
        q = q.filter(Goat.species == species)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Goat.goat_code.ilike(like)) | (Goat.name.ilike(like)) | (Goat.breed.ilike(like)))

    females = q.order_by(Goat.id.desc()).all()
    female_ids = [f.id for f in females]
    all_records = (
        db.query(BreedingRecord).filter(BreedingRecord.dam_id.in_(female_ids)).all()
        if female_ids
        else []
    )
    records_by_dam: dict[int, list[BreedingRecord]] = {}
    for r in all_records:
        records_by_dam.setdefault(r.dam_id, []).append(r)

    cages_map = {c.id: c for c in db.query(Cage).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}

    monitored = [
        compute_female_monitoring(f, records_by_dam.get(f.id, []), today, cages_map, seasons_map)
        for f in females
    ]

    summary = {
        "total_breeding_females": len(monitored),
        "goat_females": sum(1 for m in monitored if m["species"] == "Goat"),
        "sheep_females": sum(1 for m in monitored if m["species"] == "Sheep"),
        "pregnant_count": sum(1 for m in monitored if m["monitoring_status"] in {"Pregnant", "Due Soon", "Overdue Delivery"}),
        "due_soon_count": sum(1 for m in monitored if m["monitoring_status"] in {"Due Soon", "Overdue Delivery"}),
        "overdue_breeding_count": sum(1 for m in monitored if m["monitoring_status"] == "Overdue for Breeding"),
        "target_met_count": sum(1 for m in monitored if m["deliveries_this_year"] >= 2),
        "deliveries_this_year": sum(m["deliveries_this_year"] for m in monitored),
        "kids_born_this_year": sum(
            r.kids_born_count
            for r in all_records
            if r.status == "Delivered" and r.actual_delivery_date and r.actual_delivery_date.year == today.year
        ),
        "male_kids_this_year": sum(
            r.male_kids_count
            for r in all_records
            if r.status == "Delivered" and r.actual_delivery_date and r.actual_delivery_date.year == today.year
        ),
        "female_kids_this_year": sum(
            r.female_kids_count
            for r in all_records
            if r.status == "Delivered" and r.actual_delivery_date and r.actual_delivery_date.year == today.year
        ),
    }

    if status_filter:
        monitored = [m for m in monitored if m["monitoring_status"] == status_filter]

    return {"summary": summary, "females": monitored}


@router.get("/records", response_model=list[BreedingRecordOut])
def list_breeding_records(
    dam_id: Optional[int] = Query(default=None),
    species: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(BreedingRecord)
    if dam_id:
        q = q.filter(BreedingRecord.dam_id == dam_id)
    if species:
        q = q.filter(BreedingRecord.species == species)
    if status:
        q = q.filter(BreedingRecord.status == status)
    rows = q.order_by(BreedingRecord.id.desc()).limit(200).all()
    goats_map = {g.id: g for g in db.query(Goat).all()}
    return [_enrich_breeding(b, goats_map) for b in rows]


@router.post("/records", status_code=201)
def create_breeding_record(
    payload: BreedingRecordCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    dam = db.query(Goat).filter(Goat.id == payload.dam_id).first()
    if not dam:
        raise HTTPException(status_code=404, detail="Female animal not found.")
    if dam.gender != "Female":
        raise HTTPException(status_code=400, detail=f"{dam.goat_code} is Male. Only Female animals can be recorded as Dam.")
    if dam.death_status or dam.sale_status == "Sold":
        raise HTTPException(status_code=400, detail=f"{dam.goat_code} is deceased or sold.")

    if payload.sire_id:
        sire = db.query(Goat).filter(Goat.id == payload.sire_id).first()
        if not sire:
            raise HTTPException(status_code=404, detail="Sire (Male) not found.")
        if sire.gender != "Male":
            raise HTTPException(status_code=400, detail=f"{sire.goat_code} is Female. Select a Male sire.")

    if payload.status == "Bred / Pregnant":
        existing_active = (
            db.query(BreedingRecord)
            .filter(BreedingRecord.dam_id == dam.id, BreedingRecord.status == "Bred / Pregnant")
            .first()
        )
        if existing_active:
            raise HTTPException(
                status_code=400,
                detail=f"{dam.goat_code} already has an active pregnancy ({existing_active.breeding_code}). Record delivery first.",
            )

    expected_due = payload.expected_due_date
    if not expected_due and payload.mating_date and payload.status in {"Planned", "Bred / Pregnant"}:
        expected_due = payload.mating_date + timedelta(days=GESTATION_DAYS)

    delivery_date = payload.actual_delivery_date
    if payload.status == "Delivered" and not delivery_date:
        delivery_date = date.today()

    total_born = payload.male_kids_count + payload.female_kids_count + payload.stillborn_count
    code = generate_next_code(db, BreedingRecord, BreedingRecord.breeding_code, "BRD-", 4)

    record = BreedingRecord(
        farm_id=user.farm_id,
        breeding_code=code,
        dam_id=dam.id,
        sire_id=payload.sire_id,
        species=dam.species,
        mating_date=payload.mating_date or (delivery_date if payload.status == "Delivered" else date.today()),
        expected_due_date=expected_due,
        actual_delivery_date=delivery_date,
        status=payload.status,
        kids_born_count=total_born,
        male_kids_count=payload.male_kids_count,
        female_kids_count=payload.female_kids_count,
        stillborn_count=payload.stillborn_count,
        notes=payload.notes,
        recorded_by=user.id,
    )
    db.add(record)
    db.flush()

    created_kids: list[str] = []
    if payload.status == "Delivered" and payload.auto_register_kids and delivery_date:
        created_kids = _register_offspring(
            db=db,
            dam=dam,
            sire_id=payload.sire_id,
            delivery_date=delivery_date,
            male_count=payload.male_kids_count,
            female_count=payload.female_kids_count,
            initial_weight_kg=payload.kid_initial_weight_kg,
            target_weight_kg=payload.kid_target_weight_kg,
            user=user,
        )

    log_audit(
        db,
        action="CREATE",
        entity_type="breeding_record",
        entity_id=record.id,
        user=user,
        details={"breeding_code": code, "dam_code": dam.goat_code, "status": payload.status, "kids": created_kids},
    )
    db.commit()
    db.refresh(record)
    goats_map = {g.id: g for g in db.query(Goat).all()}
    return {
        "record": _enrich_breeding(record, goats_map),
        "created_kid_codes": created_kids,
    }


@router.put("/records/{record_id}/deliver")
def record_delivery(
    record_id: int,
    payload: BreedingDeliveryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")
    if record.status == "Delivered":
        raise HTTPException(status_code=400, detail="Delivery has already been recorded for this breeding cycle.")

    dam = db.query(Goat).filter(Goat.id == record.dam_id).first()
    if not dam:
        raise HTTPException(status_code=404, detail="Dam not found.")

    record.actual_delivery_date = payload.actual_delivery_date
    record.status = payload.status
    record.male_kids_count = payload.male_kids_count
    record.female_kids_count = payload.female_kids_count
    record.stillborn_count = payload.stillborn_count
    record.kids_born_count = payload.male_kids_count + payload.female_kids_count + payload.stillborn_count
    if payload.notes:
        record.notes = payload.notes

    created_kids: list[str] = []
    if payload.status == "Delivered" and payload.auto_register_kids:
        created_kids = _register_offspring(
            db=db,
            dam=dam,
            sire_id=record.sire_id,
            delivery_date=payload.actual_delivery_date,
            male_count=payload.male_kids_count,
            female_count=payload.female_kids_count,
            initial_weight_kg=payload.kid_initial_weight_kg,
            target_weight_kg=payload.kid_target_weight_kg,
            user=user,
        )

    log_audit(
        db,
        action="UPDATE",
        entity_type="breeding_record",
        entity_id=record.id,
        user=user,
        details={"status": payload.status, "kids": created_kids},
    )
    db.commit()
    db.refresh(record)
    goats_map = {g.id: g for g in db.query(Goat).all()}
    return {
        "record": _enrich_breeding(record, goats_map),
        "created_kid_codes": created_kids,
    }


@router.delete("/records/{record_id}", response_model=MessageResponse)
def delete_breeding_record(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")
    db.delete(record)
    log_audit(db, action="DELETE", entity_type="breeding_record", entity_id=record_id, user=user)
    db.commit()
    return MessageResponse(message=f"Breeding record {record.breeding_code} deleted.")
