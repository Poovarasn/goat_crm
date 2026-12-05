from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Batch, Goat, Season, User
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.farm import BatchCreate, BatchOut, BatchUpdate, SeasonCreate, SeasonOut, SeasonUpdate
from app.services.finance import compute_financial_summary
from app.utils.codes import generate_next_code, safe_round

router = APIRouter(tags=["Seasons & Batches"])


def _enrich_season(db: Session, season: Season) -> SeasonOut:
    goats = db.query(Goat).filter(Goat.season_id == season.id).all()
    live_goats = [g for g in goats if not g.death_status and g.sale_status != "Sold"]
    sold_goats = [g for g in goats if g.sale_status == "Sold"]
    ready_goats = [g for g in live_goats if g.sale_status == "Ready for Sale"]
    avg_w = sum(g.current_weight_kg for g in live_goats) / len(live_goats) if live_goats else 0.0
    fin = compute_financial_summary(db, season_id=season.id)
    return SeasonOut(
        id=season.id,
        farm_id=season.farm_id,
        name=season.name,
        code=season.code,
        start_date=season.start_date,
        expected_sale_date=season.expected_sale_date,
        starting_avg_weight_kg=season.starting_avg_weight_kg,
        target_weight_kg=season.target_weight_kg,
        status=season.status,
        notes=season.notes,
        is_sample=season.is_sample,
        goat_count=len(goats),
        live_count=len(live_goats),
        sold_count=len(sold_goats),
        ready_count=len(ready_goats),
        avg_current_weight_kg=safe_round(avg_w),
        total_purchase_investment=fin["total_purchase_investment"],
        total_expenses=fin["total_operational_expenses"],
        total_sales_revenue=fin["total_sales_revenue"],
        net_profit=fin["net_profit"],
        created_at=season.created_at,
    )


@router.get("/seasons", response_model=List[SeasonOut])
def list_seasons(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    seasons = db.query(Season).order_by(Season.start_date.desc(), Season.id.desc()).all()
    return [_enrich_season(db, s) for s in seasons]


@router.post("/seasons", response_model=SeasonOut, status_code=201)
def create_season(
    payload: SeasonCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    code = payload.code or generate_next_code(db, Season, Season.code, "SEA-", 3)
    if db.query(Season).filter(Season.code == code).first():
        raise HTTPException(status_code=400, detail="Season code already exists.")
    season = Season(
        farm_id=user.farm_id,
        name=payload.name,
        code=code,
        start_date=payload.start_date,
        expected_sale_date=payload.expected_sale_date,
        starting_avg_weight_kg=payload.starting_avg_weight_kg,
        target_weight_kg=payload.target_weight_kg,
        status=payload.status,
        notes=payload.notes,
        is_sample=False,
    )
    db.add(season)
    db.flush()
    log_audit(db, action="CREATE", entity_type="season", entity_id=season.id, user=user)
    db.commit()
    db.refresh(season)
    return _enrich_season(db, season)


@router.get("/seasons/{season_id}", response_model=SeasonOut)
def get_season(season_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    season = db.query(Season).filter(Season.id == season_id).first()
    if not season:
        raise HTTPException(status_code=404, detail="Season not found.")
    return _enrich_season(db, season)


@router.put("/seasons/{season_id}", response_model=SeasonOut)
def update_season(
    season_id: int,
    payload: SeasonUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    season = db.query(Season).filter(Season.id == season_id).first()
    if not season:
        raise HTTPException(status_code=404, detail="Season not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(season, field, value)
    log_audit(db, action="UPDATE", entity_type="season", entity_id=season.id, user=user)
    db.commit()
    db.refresh(season)
    return _enrich_season(db, season)


@router.delete("/seasons/{season_id}", response_model=MessageResponse)
def delete_season(season_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    season = db.query(Season).filter(Season.id == season_id).first()
    if not season:
        raise HTTPException(status_code=404, detail="Season not found.")
    if db.query(Goat).filter(Goat.season_id == season_id).count() > 0:
        raise HTTPException(status_code=400, detail="Cannot delete season that has goats assigned.")
    db.delete(season)
    log_audit(db, action="DELETE", entity_type="season", entity_id=season_id, user=user)
    db.commit()
    return MessageResponse(message="Season deleted.")


# --- Batches ---
@router.get("/batches", response_model=List[BatchOut])
def list_batches(
    season_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Batch)
    if season_id:
        q = q.filter(Batch.season_id == season_id)
    batches = q.order_by(Batch.start_date.desc(), Batch.id.desc()).all()
    seasons = {s.id: s.name for s in db.query(Season).all()}
    result = []
    for b in batches:
        cnt = db.query(func.count(Goat.id)).filter(Goat.batch_id == b.id).scalar() or 0
        result.append(
            BatchOut(
                id=b.id,
                season_id=b.season_id,
                season_name=seasons.get(b.season_id),
                name=b.name,
                code=b.code,
                start_date=b.start_date,
                target_weight_kg=b.target_weight_kg,
                expected_sale_date=b.expected_sale_date,
                status=b.status,
                notes=b.notes,
                is_sample=b.is_sample,
                goat_count=cnt,
            )
        )
    return result


@router.post("/batches", response_model=BatchOut, status_code=201)
def create_batch(
    payload: BatchCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    season = db.query(Season).filter(Season.id == payload.season_id).first()
    if not season:
        raise HTTPException(status_code=404, detail="Season not found.")
    code = payload.code or generate_next_code(db, Batch, Batch.code, "BAT-", 4)
    batch = Batch(
        farm_id=user.farm_id,
        season_id=payload.season_id,
        name=payload.name,
        code=code,
        start_date=payload.start_date,
        target_weight_kg=payload.target_weight_kg,
        expected_sale_date=payload.expected_sale_date,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(batch)
    db.flush()
    log_audit(db, action="CREATE", entity_type="batch", entity_id=batch.id, user=user)
    db.commit()
    db.refresh(batch)
    return BatchOut(
        id=batch.id,
        season_id=batch.season_id,
        season_name=season.name,
        name=batch.name,
        code=batch.code,
        start_date=batch.start_date,
        target_weight_kg=batch.target_weight_kg,
        expected_sale_date=batch.expected_sale_date,
        status=batch.status,
        notes=batch.notes,
        is_sample=batch.is_sample,
        goat_count=0,
    )


@router.put("/batches/{batch_id}", response_model=BatchOut)
def update_batch(
    batch_id: int,
    payload: BatchUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(batch, field, value)
    log_audit(db, action="UPDATE", entity_type="batch", entity_id=batch.id, user=user)
    db.commit()
    db.refresh(batch)
    season = db.query(Season).filter(Season.id == batch.season_id).first()
    cnt = db.query(func.count(Goat.id)).filter(Goat.batch_id == batch.id).scalar() or 0
    return BatchOut(
        id=batch.id,
        season_id=batch.season_id,
        season_name=season.name if season else None,
        name=batch.name,
        code=batch.code,
        start_date=batch.start_date,
        target_weight_kg=batch.target_weight_kg,
        expected_sale_date=batch.expected_sale_date,
        status=batch.status,
        notes=batch.notes,
        is_sample=batch.is_sample,
        goat_count=cnt,
    )


@router.delete("/batches/{batch_id}", response_model=MessageResponse)
def delete_batch(batch_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    if db.query(Goat).filter(Goat.batch_id == batch_id).count() > 0:
        raise HTTPException(status_code=400, detail="Cannot delete batch with assigned goats.")
    db.delete(batch)
    log_audit(db, action="DELETE", entity_type="batch", entity_id=batch_id, user=user)
    db.commit()
    return MessageResponse(message="Batch deleted.")
