from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Cage, Goat, Season, User, WeightRecord
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.operations import BulkWeightCreate, WeightRecordCreate, WeightRecordOut
from app.utils.codes import paginate_query, safe_round

router = APIRouter(prefix="/weights", tags=["Weights"])


def _record_single_weight(
    db: Session,
    goat: Goat,
    measurement_date: date,
    current_weight_kg: float,
    user: User,
    target_weight_kg: Optional[float] = None,
    notes: Optional[str] = None,
) -> WeightRecord:
    if goat.death_status or goat.sale_status == "Sold":
        raise HTTPException(status_code=400, detail=f"Goat {goat.goat_code} is sold or deceased.")

    prev_rec = (
        db.query(WeightRecord)
        .filter(WeightRecord.goat_id == goat.id)
        .order_by(WeightRecord.measurement_date.desc(), WeightRecord.id.desc())
        .first()
    )

    prev_weight = prev_rec.current_weight_kg if prev_rec else goat.initial_weight_kg
    prev_date = prev_rec.measurement_date if prev_rec else (goat.purchase_date or measurement_date)
    days = max(0, (measurement_date - prev_date).days)
    gained_since_prev = round(current_weight_kg - prev_weight, 2)
    adg = round(gained_since_prev / days, 4) if days > 0 else 0.0

    # Overall ADG from initial weight for reliable maturity ETA
    start_date = goat.purchase_date or prev_date
    total_days = max(0, (measurement_date - start_date).days)
    total_gain = current_weight_kg - goat.initial_weight_kg
    overall_adg = (total_gain / total_days) if total_days > 0 else adg

    effective_target = target_weight_kg or goat.target_weight_kg
    remaining = max(0.0, round(effective_target - current_weight_kg, 2))
    eta: Optional[date] = None
    if remaining == 0:
        eta = measurement_date
    elif overall_adg > 0.005:
        est_days = int(round(remaining / overall_adg))
        eta = measurement_date + timedelta(days=min(est_days, 1825))

    rec = WeightRecord(
        goat_id=goat.id,
        season_id=goat.season_id,
        cage_id=goat.current_cage_id,
        measurement_date=measurement_date,
        current_weight_kg=current_weight_kg,
        previous_weight_kg=prev_weight,
        weight_gained_kg=gained_since_prev,
        days_since_previous=days,
        average_daily_gain_kg=adg,
        target_weight_kg=effective_target,
        remaining_weight_kg=remaining,
        estimated_maturity_date=eta,
        recorded_by=user.id,
        notes=notes,
    )
    db.add(rec)

    goat.current_weight_kg = current_weight_kg
    goat.target_weight_kg = effective_target
    # Ready for Sale when target weight reached — NEVER auto-mark as Sold
    if goat.sale_status in ("Available", "Ready for Sale"):
        goat.sale_status = "Ready for Sale" if current_weight_kg >= effective_target else "Available"

    return rec


def _to_out(rec: WeightRecord, goats_map: dict) -> WeightRecordOut:
    g = goats_map.get(rec.goat_id)
    return WeightRecordOut(
        id=rec.id,
        goat_id=rec.goat_id,
        goat_code=g.goat_code if g else "",
        goat_name=g.name if g else None,
        season_id=rec.season_id,
        cage_id=rec.cage_id,
        measurement_date=rec.measurement_date,
        current_weight_kg=safe_round(rec.current_weight_kg),
        previous_weight_kg=safe_round(rec.previous_weight_kg),
        weight_gained_kg=safe_round(rec.weight_gained_kg),
        days_since_previous=rec.days_since_previous,
        average_daily_gain_kg=safe_round(rec.average_daily_gain_kg, 3),
        monthly_weight_gain_kg=safe_round(rec.average_daily_gain_kg * 30.0, 2),
        target_weight_kg=safe_round(rec.target_weight_kg),
        remaining_weight_kg=safe_round(rec.remaining_weight_kg),
        estimated_maturity_date=rec.estimated_maturity_date,
        notes=rec.notes,
        is_sample=rec.is_sample,
        created_at=rec.created_at,
    )


@router.get("", response_model=PaginatedResponse[WeightRecordOut])
def list_weight_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    goat_id: Optional[int] = Query(default=None),
    season_id: Optional[int] = Query(default=None),
    cage_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(WeightRecord)
    if goat_id:
        q = q.filter(WeightRecord.goat_id == goat_id)
    if season_id:
        q = q.filter(WeightRecord.season_id == season_id)
    if cage_id:
        q = q.filter(WeightRecord.cage_id == cage_id)
    q = q.order_by(WeightRecord.measurement_date.desc(), WeightRecord.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    goats_map = {g.id: g for g in db.query(Goat).all()}
    paged["items"] = [_to_out(r, goats_map) for r in paged["items"]]
    return paged


@router.post("", response_model=WeightRecordOut, status_code=201)
def create_weight_record(
    payload: WeightRecordCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goat = db.query(Goat).filter(Goat.id == payload.goat_id).first()
    if not goat:
        raise HTTPException(status_code=404, detail="Goat not found.")

    rec = _record_single_weight(
        db=db,
        goat=goat,
        measurement_date=payload.measurement_date,
        current_weight_kg=payload.current_weight_kg,
        user=user,
        target_weight_kg=payload.target_weight_kg,
        notes=payload.notes,
    )
    db.flush()
    log_audit(db, action="CREATE", entity_type="weight_record", entity_id=rec.id, user=user)
    db.commit()
    db.refresh(rec)
    return _to_out(rec, {goat.id: goat})


@router.post("/bulk", response_model=MessageResponse, status_code=201)
def bulk_create_weights(
    payload: BulkWeightCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goat_ids = [item.goat_id for item in payload.items]
    goats_map = {g.id: g for g in db.query(Goat).filter(Goat.id.in_(goat_ids)).all()}
    count = 0
    for item in payload.items:
        goat = goats_map.get(item.goat_id)
        if not goat:
            raise HTTPException(status_code=404, detail=f"Goat ID {item.goat_id} not found.")
        _record_single_weight(
            db=db,
            goat=goat,
            measurement_date=payload.measurement_date,
            current_weight_kg=item.current_weight_kg,
            user=user,
            notes=item.notes,
        )
        count += 1
    log_audit(db, action="BULK_WEIGHT", entity_type="weight_record", user=user, details={"count": count})
    db.commit()
    return MessageResponse(message=f"Recorded weight measurements for {count} goat(s).")


@router.get("/charts")
def weight_growth_charts(
    goat_id: Optional[int] = Query(default=None),
    cage_id: Optional[int] = Query(default=None),
    season_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(WeightRecord)
    if goat_id:
        q = q.filter(WeightRecord.goat_id == goat_id)
    if cage_id:
        q = q.filter(WeightRecord.cage_id == cage_id)
    if season_id:
        q = q.filter(WeightRecord.season_id == season_id)

    records = q.order_by(WeightRecord.measurement_date.asc()).all()
    by_date: dict[str, list[float]] = {}
    for r in records:
        key = r.measurement_date.isoformat()
        by_date.setdefault(key, []).append(r.current_weight_kg)

    trend = [
        {
            "date": d,
            "avg_weight_kg": safe_round(sum(vals) / len(vals)),
            "min_weight_kg": safe_round(min(vals)),
            "max_weight_kg": safe_round(max(vals)),
            "measurements": len(vals),
        }
        for d, vals in sorted(by_date.items())
    ]

    # Cage-wise average current weight
    cages = db.query(Cage).order_by(Cage.cage_number.asc()).all()
    cage_weights = []
    for c in cages:
        live = db.query(Goat).filter(Goat.current_cage_id == c.id, Goat.death_status.is_(False), Goat.sale_status != "Sold").all()
        if live:
            cage_weights.append({
                "cage_number": c.cage_number,
                "name": c.name,
                "avg_weight_kg": safe_round(sum(g.current_weight_kg for g in live) / len(live)),
                "goat_count": len(live),
            })

    # Season-wise weight gain
    seasons = db.query(Season).order_by(Season.start_date.asc()).all()
    season_weights = []
    for s in seasons:
        sg = db.query(Goat).filter(Goat.season_id == s.id, Goat.death_status.is_(False)).all()
        if sg:
            avg_init = sum(g.initial_weight_kg for g in sg) / len(sg)
            avg_cur = sum(g.current_weight_kg for g in sg) / len(sg)
            season_weights.append({
                "season_name": s.name,
                "avg_initial_kg": safe_round(avg_init),
                "avg_current_kg": safe_round(avg_cur),
                "avg_gain_kg": safe_round(avg_cur - avg_init),
                "target_weight_kg": s.target_weight_kg,
            })

    return {
        "trend": trend,
        "cage_weights": cage_weights,
        "season_weights": season_weights,
    }
