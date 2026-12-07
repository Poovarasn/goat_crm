from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    BreedingRecord,
    Cage,
    Expense,
    Goat,
    MedicalRecord,
    Purchase,
    Sale,
    Season,
    User,
    WeightRecord,
)
from app.services.finance import compute_financial_summary
from app.utils.codes import safe_round

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(
    season_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    goat_q = db.query(Goat)
    if season_id:
        goat_q = goat_q.filter(Goat.season_id == season_id)
    if start_date:
        goat_q = goat_q.filter((Goat.purchase_date.is_(None)) | (Goat.purchase_date >= start_date))
    if end_date:
        goat_q = goat_q.filter((Goat.purchase_date.is_(None)) | (Goat.purchase_date <= end_date))

    goats = goat_q.all()
    live_goats = [g for g in goats if not g.death_status and g.sale_status != "Sold"]
    sold_goats = [g for g in goats if g.sale_status == "Sold"]
    deceased_goats = [g for g in goats if g.death_status]
    under_treatment = [g for g in live_goats if g.health_status == "Under Treatment"]
    male_goats = [g for g in live_goats if g.gender == "Male"]
    female_goats = [g for g in live_goats if g.gender == "Female"]
    kids = [g for g in live_goats if g.age_group == "Kid"]
    mature = [g for g in live_goats if g.age_group == "Mature"]
    ready_for_sale = [g for g in live_goats if g.sale_status == "Ready for Sale"]
    goat_species_count = sum(1 for g in live_goats if g.species == "Goat")
    sheep_species_count = sum(1 for g in live_goats if g.species == "Sheep")
    for_sale_count = sum(1 for g in live_goats if g.is_for_sale and g.sale_status != "Not for Sale")
    breeding_females_count = sum(1 for g in live_goats if g.gender == "Female" and not g.is_for_sale)
    pregnant_females_count = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.status == "Bred / Pregnant")
        .count()
    )

    seasons = {s.id: s.name for s in db.query(Season).all()}
    cages = {c.id: f"{c.cage_number} ({c.name})" for c in db.query(Cage).all()}

    by_season: dict[str, int] = {}
    for g in live_goats:
        key = seasons.get(g.season_id, "Unassigned")
        by_season[key] = by_season.get(key, 0) + 1

    by_cage: dict[str, int] = {}
    for g in live_goats:
        key = cages.get(g.current_cage_id, "Unassigned")
        by_cage[key] = by_cage.get(key, 0) + 1

    # Financial statistics via centralized service (no double-counting)
    financial = compute_financial_summary(db, season_id=season_id, start_date=start_date, end_date=end_date)

    # Chart data
    purchase_q = db.query(Purchase)
    sale_q = db.query(Sale)
    expense_q = db.query(Expense).filter(Expense.source_type != "purchase")
    weight_q = db.query(WeightRecord)
    med_q = db.query(MedicalRecord)

    if season_id:
        purchase_q = purchase_q.filter(Purchase.season_id == season_id)
        sale_q = sale_q.filter(Sale.season_id == season_id)
        expense_q = expense_q.filter(Expense.season_id == season_id)
        weight_q = weight_q.filter(WeightRecord.season_id == season_id)
        med_q = med_q.filter(MedicalRecord.season_id == season_id)
    if start_date:
        purchase_q = purchase_q.filter(Purchase.purchase_date >= start_date)
        sale_q = sale_q.filter(Sale.sale_date >= start_date)
        expense_q = expense_q.filter(Expense.expense_date >= start_date)
        weight_q = weight_q.filter(WeightRecord.measurement_date >= start_date)
    if end_date:
        purchase_q = purchase_q.filter(Purchase.purchase_date <= end_date)
        sale_q = sale_q.filter(Sale.sale_date <= end_date)
        expense_q = expense_q.filter(Expense.expense_date <= end_date)
        weight_q = weight_q.filter(WeightRecord.measurement_date <= end_date)

    purchases = purchase_q.all()
    sales = sale_q.all()
    expenses = expense_q.all()
    weights = weight_q.order_by(WeightRecord.measurement_date.asc()).all()
    meds = med_q.all()

    months_set: set[str] = set()
    pur_by_m: dict[str, dict] = {}
    for p in purchases:
        m = p.purchase_date.strftime("%Y-%m")
        months_set.add(m)
        bucket = pur_by_m.setdefault(m, {"count": 0, "amount": 0.0})
        bucket["count"] += p.goat_quantity
        bucket["amount"] += p.total_amount

    sal_by_m: dict[str, dict] = {}
    for s in sales:
        m = s.sale_date.strftime("%Y-%m")
        months_set.add(m)
        bucket = sal_by_m.setdefault(m, {"count": 0, "revenue": 0.0})
        bucket["count"] += s.quantity
        bucket["revenue"] += s.final_amount

    exp_by_m: dict[str, float] = {}
    for e in expenses:
        m = e.expense_date.strftime("%Y-%m")
        months_set.add(m)
        exp_by_m[m] = exp_by_m.get(m, 0.0) + e.amount

    sorted_months = sorted(months_set)
    running_pop = 0
    population_growth = []
    purchases_by_month = []
    sales_by_month = []
    monthly_financials = []

    for m in sorted_months:
        bought = pur_by_m.get(m, {}).get("count", 0)
        bought_amt = pur_by_m.get(m, {}).get("amount", 0.0)
        sold_cnt = sal_by_m.get(m, {}).get("count", 0)
        rev = sal_by_m.get(m, {}).get("revenue", 0.0)
        exp_amt = exp_by_m.get(m, 0.0)
        running_pop = max(0, running_pop + bought - sold_cnt)
        pnl = rev - (bought_amt + exp_amt)

        population_growth.append({"month": m, "population": running_pop, "purchased": bought, "sold": sold_cnt})
        purchases_by_month.append({"month": m, "goats": bought, "amount": safe_round(bought_amt)})
        sales_by_month.append({"month": m, "goats": sold_cnt, "revenue": safe_round(rev)})
        monthly_financials.append({
            "month": m,
            "expenses": safe_round(exp_amt),
            "purchases": safe_round(bought_amt),
            "revenue": safe_round(rev),
            "profit_loss": safe_round(pnl),
        })

    # Weight growth chart
    w_by_date: dict[str, list[float]] = {}
    for w in weights:
        d = w.measurement_date.strftime("%Y-%m-%d")
        w_by_date.setdefault(d, []).append(w.current_weight_kg)
    weight_growth = [
        {"date": d, "avg_weight_kg": safe_round(sum(vals) / len(vals))}
        for d, vals in sorted(w_by_date.items())
    ]

    # Vaccination completion %
    vax_recs = [m for m in meds if "vaccin" in m.medical_category_name.lower() or "ppr" in m.medical_category_name.lower()]
    vax_completed = sum(1 for m in vax_recs if m.status == "Completed")
    vax_overdue = sum(1 for m in vax_recs if m.status == "Overdue" or (m.status == "Scheduled" and m.next_due_date and m.next_due_date < date.today()))
    vax_pending = max(0, len(vax_recs) - vax_completed - vax_overdue)
    vax_pct = safe_round((vax_completed / len(vax_recs) * 100.0) if vax_recs else 0.0, 1)

    return {
        "goat_stats": {
            "total_purchased": sum(p.goat_quantity for p in purchases) or len(goats),
            "current_live_count": len(live_goats),
            "sold_count": len(sold_goats),
            "deceased_count": len(deceased_goats),
            "under_treatment_count": len(under_treatment),
            "male_count": len(male_goats),
            "female_count": len(female_goats),
            "kids_count": len(kids),
            "mature_count": len(mature),
            "ready_for_sale_count": len(ready_for_sale),
            "goat_species_count": goat_species_count,
            "sheep_species_count": sheep_species_count,
            "for_sale_count": for_sale_count,
            "breeding_females_count": breeding_females_count,
            "pregnant_females_count": pregnant_females_count,
            "by_season": [{"name": k, "count": v} for k, v in by_season.items()],
            "by_cage": [{"name": k, "count": v} for k, v in by_cage.items()],
        },
        "financial_stats": financial,
        "charts": {
            "population_growth": population_growth,
            "purchases_by_month": purchases_by_month,
            "sales_by_month": sales_by_month,
            "weight_growth": weight_growth,
            "monthly_financials": monthly_financials,
            "vaccination_completion": {
                "completion_pct": vax_pct,
                "completed": vax_completed,
                "pending": vax_pending,
                "overdue": vax_overdue,
                "total": len(vax_recs),
                "breakdown": [
                    {"name": "Completed", "value": vax_completed},
                    {"name": "Pending", "value": vax_pending},
                    {"name": "Overdue", "value": vax_overdue},
                ],
            },
        },
    }
