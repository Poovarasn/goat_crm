from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import (
    BreedingRecord,
    Cage,
    Customer,
    Expense,
    Farm,
    Goat,
    MedicalCategory,
    MedicalRecord,
    Purchase,
    Reminder,
    Sale,
    Season,
    Supplier,
    User,
    WeightRecord,
)
from app.services.finance import compute_financial_summary
from app.utils.codes import safe_round


def _fmt_inr(amount: float) -> str:
    return f"₹{amount:,.0f}"


def _greeting_for_hour(hour: int) -> str:
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


SUGGESTION_POOL: list[dict[str, str]] = [
    {"icon": "sparkles", "tint": "#4F46E5", "text": "Give me a full farm health & risk brief"},
    {"icon": "trending_up", "tint": "#0D9488", "text": "Show profit, revenue, and expense summary"},
    {"icon": "shopping_cart", "tint": "#16A34A", "text": "Which goats are ready for sale?"},
    {"icon": "stethoscope", "tint": "#DC2626", "text": "What vaccinations or treatments are overdue?"},
    {"icon": "users", "tint": "#2563EB", "text": "Which customers have pending dues?"},
    {"icon": "home", "tint": "#7C3AED", "text": "How are the cages & capacity looking?"},
    {"icon": "heart", "tint": "#E11D48", "text": "Show pregnant females and breeding status"},
    {"icon": "scale", "tint": "#0891B2", "text": "What are the top weight gainers?"},
    {"icon": "bar_chart", "tint": "#059669", "text": "Forecast next month revenue and sales"},
    {"icon": "truck", "tint": "#EA580C", "text": "Show pending supplier payments"},
    {"icon": "calendar", "tint": "#6366F1", "text": "Compare active seasons and batches"},
    {"icon": "activity", "tint": "#9333EA", "text": "How many live goats & sheep do we have?"},
]


def build_lucy_home(db: Session, user: User) -> dict[str, Any]:
    today = date.today()
    now_local = datetime.now()
    farm = db.query(Farm).filter(Farm.id == 1).first()

    live_goats = (
        db.query(Goat)
        .filter(Goat.death_status.is_(False), Goat.sale_status != "Sold")
        .all()
    )
    under_treatment = [g for g in live_goats if g.health_status == "Under Treatment"]
    ready_for_sale = [g for g in live_goats if g.sale_status == "Ready for Sale"]

    overdue_meds = (
        db.query(MedicalRecord)
        .filter(
            MedicalRecord.next_due_date.isnot(None),
            MedicalRecord.next_due_date <= today + timedelta(days=3),
            MedicalRecord.status != "Completed",
        )
        .order_by(MedicalRecord.next_due_date.asc())
        .all()
    )

    due_sales = (
        db.query(Sale)
        .filter(Sale.balance_amount > 0)
        .order_by(Sale.balance_amount.desc())
        .all()
    )

    pregnant_count = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.status == "Bred / Pregnant")
        .count()
    )

    needs_today: list[dict[str, Any]] = []

    if overdue_meds:
        overdue_only = sum(1 for m in overdue_meds if m.next_due_date and m.next_due_date < today)
        needs_today.append(
            {
                "key": "meds_due",
                "kind": "overdue_task",
                "title": f"{len(overdue_meds)} medical / vaccine due" + (f" ({overdue_only} overdue)" if overdue_only else ""),
                "meta": f"Next: {overdue_meds[0].medicine_name}",
                "route": "/health",
                "prompt": "What vaccinations or treatments are overdue?",
            }
        )

    if under_treatment:
        needs_today.append(
            {
                "key": "under_treatment",
                "kind": "treatment",
                "title": f"{len(under_treatment)} animals under treatment",
                "meta": "Needs daily health monitoring",
                "route": "/health",
                "prompt": "Which animals are currently under treatment?",
            }
        )

    if due_sales:
        total_due = sum(s.balance_amount for s in due_sales)
        needs_today.append(
            {
                "key": "customer_dues",
                "kind": "invoice_overdue",
                "title": f"{_fmt_inr(total_due)} pending from {len(due_sales)} sales",
                "meta": "Follow up on customer balances",
                "route": "/billing",
                "prompt": "Which customers have pending dues?",
            }
        )

    if ready_for_sale:
        needs_today.append(
            {
                "key": "ready_sale",
                "kind": "ready_sale",
                "title": f"{len(ready_for_sale)} animals ready for sale",
                "meta": "Target weight reached",
                "route": "/goats",
                "prompt": "Which goats are ready for sale?",
            }
        )

    if pregnant_count and len(needs_today) < 4:
        needs_today.append(
            {
                "key": "pregnant",
                "kind": "breeding",
                "title": f"{pregnant_count} pregnant does tracked",
                "meta": "Monitor upcoming kidding dates",
                "route": "/goats",
                "prompt": "Show pregnant females and breeding status",
            }
        )

    first_name = (user.full_name or user.username or "Farmer").split()[0]
    return {
        "greeting": f"{_greeting_for_hour(now_local.hour)}, {first_name}",
        "subtitle": f"Lucy AI · Free Farm Intelligence for {farm.name if farm else 'Goat Farm CRM'}",
        "mode": "free-local",
        "needs_today": needs_today[:4],
        "suggestions": SUGGESTION_POOL,
        "quick_stats": {
            "live_count": len(live_goats),
            "ready_for_sale": len(ready_for_sale),
            "under_treatment": len(under_treatment),
            "overdue_meds": len(overdue_meds),
        },
    }


def build_lucy_insights(db: Session) -> dict[str, Any]:
    today = date.today()
    goats = db.query(Goat).all()
    live_goats = [g for g in goats if not g.death_status and g.sale_status != "Sold"]
    deceased = [g for g in goats if g.death_status]
    under_treatment = [g for g in live_goats if g.health_status == "Under Treatment"]
    ready_for_sale = [g for g in live_goats if g.sale_status == "Ready for Sale"]

    cages = db.query(Cage).filter(Cage.status == "Active").all()
    total_capacity = sum(c.max_capacity for c in cages)
    cage_occupancy_pct = safe_round((len(live_goats) / total_capacity) * 100) if total_capacity > 0 else 0.0
    overcrowded_cages = []
    counts_by_cage: dict[int, int] = {}
    for g in live_goats:
        if g.current_cage_id:
            counts_by_cage[g.current_cage_id] = counts_by_cage.get(g.current_cage_id, 0) + 1
    for c in cages:
        occ = counts_by_cage.get(c.id, 0)
        if occ > c.max_capacity:
            overcrowded_cages.append({"name": f"{c.cage_number} ({c.name})", "count": occ, "capacity": c.max_capacity})

    overdue_meds = (
        db.query(MedicalRecord)
        .filter(
            MedicalRecord.next_due_date.isnot(None),
            MedicalRecord.next_due_date < today,
            MedicalRecord.status != "Completed",
        )
        .count()
    )
    upcoming_meds = (
        db.query(MedicalRecord)
        .filter(
            MedicalRecord.next_due_date.isnot(None),
            MedicalRecord.next_due_date >= today,
            MedicalRecord.next_due_date <= today + timedelta(days=7),
            MedicalRecord.status != "Completed",
        )
        .count()
    )

    # Farm Health Score (0-100)
    mortality_rate = (len(deceased) / len(goats) * 100) if goats else 0.0
    treatment_rate = (len(under_treatment) / len(live_goats) * 100) if live_goats else 0.0
    score = 100.0
    score -= min(25.0, mortality_rate * 2.0)
    score -= min(25.0, treatment_rate * 1.5)
    score -= min(20.0, overdue_meds * 3.0)
    score -= min(15.0, len(overcrowded_cages) * 5.0)
    health_score = max(10, min(100, round(score)))

    # Signals / Attention Feed
    signals: list[dict[str, Any]] = []
    if overdue_meds > 0:
        signals.append(
            {
                "kind": "risk",
                "title": f"{overdue_meds} overdue medical / vaccination records",
                "detail": "Immediate attention recommended to protect herd immunity.",
                "route": "/health",
            }
        )
    if upcoming_meds > 0:
        signals.append(
            {
                "kind": "upcoming",
                "title": f"{upcoming_meds} vaccinations due within 7 days",
                "detail": "Schedule vet or stock vaccines ahead of due date.",
                "route": "/health",
            }
        )
    if overcrowded_cages:
        signals.append(
            {
                "kind": "warning",
                "title": f"{len(overcrowded_cages)} cage(s) above max capacity",
                "detail": ", ".join(f"{x['name']} ({x['count']}/{x['capacity']})" for x in overcrowded_cages[:2]),
                "route": "/cages",
            }
        )
    if ready_for_sale:
        signals.append(
            {
                "kind": "opportunity",
                "title": f"{len(ready_for_sale)} animals ready for sale",
                "detail": "Target weight achieved — prime time to convert stock to revenue.",
                "route": "/sales",
            }
        )

    fin = compute_financial_summary(db)
    if fin["total_outstanding_customer_payments"] > 0:
        signals.append(
            {
                "kind": "finance",
                "title": f"{_fmt_inr(fin['total_outstanding_customer_payments'])} receivable from customers",
                "detail": "Collect pending invoice balances to boost cash flow.",
                "route": "/billing",
            }
        )

    # Simple free statistical forecast from last 6 months of sales
    sales = db.query(Sale).order_by(Sale.sale_date.asc()).all()
    monthly_rev: dict[str, float] = {}
    for s in sales:
        m = s.sale_date.strftime("%Y-%m")
        monthly_rev[m] = monthly_rev.get(m, 0.0) + s.final_amount

    sorted_months = sorted(monthly_rev.keys())[-6:]
    recent_vals = [monthly_rev[m] for m in sorted_months]
    avg_monthly_rev = safe_round(sum(recent_vals) / len(recent_vals)) if recent_vals else 0.0
    trend_pct = 0.0
    if len(recent_vals) >= 2 and recent_vals[0] > 0:
        trend_pct = safe_round(((recent_vals[-1] - recent_vals[0]) / recent_vals[0]) * 100)

    projected_next_month = safe_round(avg_monthly_rev * (1 + max(-0.25, min(0.35, trend_pct / 200))))
    avg_sell = fin["avg_selling_price_per_goat"] or 12000.0
    potential_ready_rev = safe_round(len(ready_for_sale) * avg_sell)

    return {
        "health_score": health_score,
        "health_label": "Excellent" if health_score >= 85 else "Good" if health_score >= 65 else "Needs Attention",
        "metrics": {
            "live_count": len(live_goats),
            "ready_for_sale": len(ready_for_sale),
            "under_treatment": len(under_treatment),
            "mortality_rate_pct": safe_round(mortality_rate),
            "cage_occupancy_pct": cage_occupancy_pct,
            "total_capacity": total_capacity,
            "overdue_meds": overdue_meds,
        },
        "signals": signals[:5],
        "forecast": {
            "avg_monthly_revenue": avg_monthly_rev,
            "projected_next_month_revenue": projected_next_month,
            "potential_ready_stock_value": potential_ready_rev,
            "net_profit": fin["total_profit"],
            "net_loss": fin["total_loss"],
            "outstanding_dues": fin["total_outstanding_customer_payments"],
        },
    }


def build_lucy_form_options(db: Session) -> dict[str, Any]:
    seasons = db.query(Season).order_by(Season.id.desc()).all()
    cages = db.query(Cage).order_by(Cage.cage_number.asc()).all()
    suppliers = db.query(Supplier).order_by(Supplier.name.asc()).all()
    customers = db.query(Customer).order_by(Customer.name.asc()).all()
    med_cats = db.query(MedicalCategory).order_by(MedicalCategory.id.asc()).all()
    live_goats = (
        db.query(Goat)
        .filter(Goat.death_status.is_(False), Goat.sale_status != "Sold")
        .order_by(Goat.goat_code.asc())
        .all()
    )
    return {
        "seasons": [{"id": s.id, "name": s.name} for s in seasons],
        "cages": [{"id": c.id, "label": f"{c.cage_number} ({c.name})"} for c in cages],
        "suppliers": [{"id": s.id, "name": s.name} for s in suppliers],
        "customers": [{"id": c.id, "name": c.name, "phone": c.phone} for c in customers],
        "medical_categories": [{"id": m.id, "name": m.name} for m in med_cats],
        "goats": [
            {
                "id": g.id,
                "goat_code": g.goat_code,
                "breed": g.breed,
                "species": g.species,
                "current_weight_kg": g.current_weight_kg,
                "sale_status": g.sale_status,
            }
            for g in live_goats
        ],
    }


def _try_extract_create_action(db: Session, q: str) -> Optional[dict[str, Any]]:
    ql = q.lower()
    is_create = any(
        re.search(rf"\b{v}\b", ql)
        for v in ["add", "create", "new", "record", "log", "register", "schedule", "remind"]
    )
    if not is_create:
        return None

    today_str = date.today().isoformat()

    # 0a. Purchase
    if any(k in ql for k in ["purchase", "bought", "buy"]):
        qty_match = re.search(r"\b(\d{1,4})\s*(?:goats?|sheep|kids?|animals?|nos?)\b", ql)
        qty = int(qty_match.group(1)) if qty_match else 1
        wt_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*(?:kg|kilo|kilograms?)\b", ql)
        price_match = re.search(r"(?:₹|rs\.?|inr|rupees?)\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:₹|rs\.?|inr|rupees?)", ql)
        unit_price = float(price_match.group(1) or price_match.group(2)) if price_match else 8000
        species = "Sheep" if "sheep" in ql else "Goat"
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Purchase** form. You can save a single purchase or use **Add to List** to queue multiple purchases one by one.",
            "metrics": [],
            "rows": [],
            "followups": ["Show pending supplier payments"],
            "links": [{"label": "Open Purchases Page", "route": "/purchases"}],
            "draft_action": {
                "entity": "purchase",
                "title": "Add Purchase",
                "prefill": {
                    "purchase_date": today_str,
                    "species": species,
                    "breed": "Boer",
                    "goat_quantity": qty,
                    "avg_weight_kg": float(wt_match.group(1)) if wt_match else 15.0,
                    "unit_price": unit_price,
                },
            },
        }

    # 0b. Sale
    if any(k in ql for k in ["sale", "sell", "sold", "invoice"]):
        price_match = re.search(r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)", ql)
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Sale** form. Select the customer and animals, or queue multiple sales one by one.",
            "metrics": [],
            "rows": [],
            "followups": ["Which goats are ready for sale?"],
            "links": [{"label": "Open Sales Page", "route": "/sales"}],
            "draft_action": {
                "entity": "sale",
                "title": "Add New Sale",
                "prefill": {
                    "sale_date": today_str,
                    "pricing_method": "per_goat",
                    "unit_price": float(price_match.group(1)) if price_match else 12000,
                },
            },
        }

    # 0c. Cage
    if "cage" in ql or "shed" in ql:
        cap_match = re.search(r"\b(\d{1,4})\b", ql)
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Cage** form. Enter the cage number, name, and capacity.",
            "metrics": [],
            "rows": [],
            "followups": ["How are the cages & capacity looking?"],
            "links": [{"label": "Open Cages Page", "route": "/cages"}],
            "draft_action": {
                "entity": "cage",
                "title": "Add New Cage",
                "prefill": {
                    "max_capacity": int(cap_match.group(1)) if cap_match else 25,
                    "shed_name": "Main Shed",
                    "status": "Active",
                },
            },
        }

    # 0d. Season
    if "season" in ql or "batch" in ql:
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Season** form. Enter the season name, dates, and target weight.",
            "metrics": [],
            "rows": [],
            "followups": ["Compare active seasons and batches"],
            "links": [{"label": "Open Seasons Page", "route": "/seasons"}],
            "draft_action": {
                "entity": "season",
                "title": "Add New Season",
                "prefill": {
                    "start_date": today_str,
                    "starting_avg_weight_kg": 12.0,
                    "target_weight_kg": 25.0,
                    "status": "Growing",
                },
            },
        }

    # 0e. Supplier
    if "supplier" in ql or "vendor" in ql:
        phone_match = re.search(r"(\+?\d[\d\-\s]{8,14}\d)", q)
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Supplier** form.",
            "metrics": [],
            "rows": [],
            "followups": ["Show pending supplier payments"],
            "links": [{"label": "Open Suppliers Page", "route": "/suppliers"}],
            "draft_action": {
                "entity": "supplier",
                "title": "Add New Supplier",
                "prefill": {
                    "phone": phone_match.group(1).strip() if phone_match else "",
                },
            },
        }

    # 1. Expense
    if any(k in ql for k in ["expense", "spent", "cost", "feed", "bill", "paid"]):
        amt_match = re.search(r"(?:₹|rs\.?|inr|rupees?)\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:₹|rs\.?|inr|rupees?|\b)", ql)
        amount = float(amt_match.group(1) or amt_match.group(2)) if amt_match else ""
        payment_method = (
            "UPI"
            if any(w in ql for w in ["upi", "gpay", "phonepe", "paytm"])
            else "Bank Transfer"
            if any(w in ql for w in ["bank", "transfer", "neft", "imps"])
            else "Card"
            if "card" in ql
            else "Cash"
        )
        category = "Other"
        if "feed" in ql:
            category = "Feed expenses"
        elif "vaccin" in ql:
            category = "Vaccination expenses"
        elif "deworm" in ql:
            category = "Deworming expenses"
        elif "liver" in ql:
            category = "Liver tonic expenses"
        elif any(w in ql for w in ["vet", "doctor", "medical", "medicine"]):
            category = "Veterinary expenses"
        elif "transport" in ql:
            category = "Transport"
        elif "labor" in ql or "salary" in ql:
            category = "Labor"
        return {
            "chat_type": "task",
            "answer": "I've prepared the **Add Expense** form with the details I found. Review or fill in any remaining fields and click **Save**.",
            "metrics": [],
            "rows": [],
            "followups": ["Show profit, revenue, and expense summary"],
            "links": [{"label": "Open Expenses Page", "route": "/expenses"}],
            "draft_action": {
                "entity": "expense",
                "title": "Add New Expense",
                "prefill": {
                    "expense_date": today_str,
                    "category": category,
                    "amount": amount,
                    "description": q[:120],
                    "payment_method": payment_method,
                },
            },
        }

    # 2. Weight record
    if "weight" in ql or "kg" in ql and any(k in ql for k in ["log", "record", "add", "update"]):
        wt_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*kg", ql)
        code_match = re.search(r"\b([A-Za-z]{1,4}-\d{1,5})\b", q)
        goat_id = ""
        if code_match:
            g = db.query(Goat).filter(func.upper(Goat.goat_code) == code_match.group(1).upper()).first()
            if g:
                goat_id = g.id
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Weight Record** form. Select the animal if needed and confirm the weight.",
            "metrics": [],
            "rows": [],
            "followups": ["What are the top weight gainers?"],
            "links": [{"label": "Open Weight Management", "route": "/weights"}],
            "draft_action": {
                "entity": "weight",
                "title": "Log Weight Record",
                "prefill": {
                    "goat_id": goat_id,
                    "measurement_date": today_str,
                    "current_weight_kg": float(wt_match.group(1)) if wt_match else "",
                },
            },
        }

    # 3. Medical / Vaccination
    if any(k in ql for k in ["vaccin", "medical", "deworm", "treatment", "medicine", "ppr", "fmd"]):
        cats = db.query(MedicalCategory).all()
        cat_id = cats[0].id if cats else ""
        for c in cats:
            if c.name.lower().split()[0] in ql:
                cat_id = c.id
                break
        med_name = "PPR Vaccine" if "ppr" in ql else "Deworming Dose" if "deworm" in ql else ""
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Health / Vaccination** form. Fill in the medicine details and click **Save**.",
            "metrics": [],
            "rows": [],
            "followups": ["What vaccinations or treatments are overdue?"],
            "links": [{"label": "Open Health Page", "route": "/health"}],
            "draft_action": {
                "entity": "medical",
                "title": "Add Health / Vaccination Record",
                "prefill": {
                    "category_id": cat_id,
                    "medicine_name": med_name,
                    "administered_date": today_str,
                    "status": "Scheduled",
                },
            },
        }

    # 4. Customer
    if "customer" in ql or "buyer" in ql or "client" in ql:
        phone_match = re.search(r"(\+?\d[\d\-\s]{8,14}\d)", q)
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Customer** form. Complete the contact details and click **Save**.",
            "metrics": [],
            "rows": [],
            "followups": ["Which customers have pending dues?"],
            "links": [{"label": "Open Customers Page", "route": "/customers"}],
            "draft_action": {
                "entity": "customer",
                "title": "Add New Customer",
                "prefill": {
                    "phone": phone_match.group(1).strip() if phone_match else "",
                },
            },
        }

    # 5. Reminder
    if "remind" in ql:
        return {
            "chat_type": "task",
            "answer": "I've opened the **Add Reminder** form. Set the title and due date, then click **Save**.",
            "metrics": [],
            "rows": [],
            "followups": ["What vaccinations or treatments are overdue?"],
            "links": [{"label": "Open Notifications", "route": "/notifications"}],
            "draft_action": {
                "entity": "reminder",
                "title": "Create Farm Reminder",
                "prefill": {
                    "title": q[:120],
                    "reminder_type": "general",
                    "due_date": today_str,
                    "remind_on_date": today_str,
                    "send_email": True,
                },
            },
        }

    # 6. Goat / Sheep
    if any(k in ql for k in ["goat", "sheep", "kid", "animal", "doe", "buck"]):
        species = "Sheep" if "sheep" in ql else "Goat"
        gender = "Female" if any(w in ql for w in ["female", "doe"]) else "Male"
        wt_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*kg", ql)
        return {
            "chat_type": "task",
            "answer": f"I've opened the **Add {species}** form with your details pre-filled. Review all fields and click **Save**.",
            "metrics": [],
            "rows": [],
            "followups": ["How many live goats & sheep do we have?"],
            "links": [{"label": "Open Goat Management", "route": "/goats"}],
            "draft_action": {
                "entity": "goat",
                "title": f"Add New {species}",
                "prefill": {
                    "species": species,
                    "gender": gender,
                    "purpose": "Breeding" if gender == "Female" and "breed" in ql else "Sale",
                    "age_group": "Mature" if "mature" in ql else "Kid",
                    "initial_weight_kg": float(wt_match.group(1)) if wt_match else 12.0,
                    "target_weight_kg": 25.0,
                    "purchase_date": today_str,
                    "health_status": "Healthy",
                },
            },
        }

    return None


def answer_lucy_question(db: Session, _user: User, question: str) -> dict[str, Any]:
    q = question.strip()
    ql = q.lower()
    today = date.today()

    # 0. Check if user wants to add/create a record via Lucy
    create_reply = _try_extract_create_action(db, q)
    if create_reply:
        return create_reply

    # 1. Check specific goat/sheep code lookup (e.g., GF-001, GT-12, etc.)
    code_match = re.search(r"\b([A-Za-z]{1,4}-\d{1,5})\b", q)
    if code_match:
        code = code_match.group(1).upper()
        goat = db.query(Goat).filter(func.upper(Goat.goat_code) == code).first()
        if goat:
            cage = db.query(Cage).filter(Cage.id == goat.current_cage_id).first() if goat.current_cage_id else None
            season = db.query(Season).filter(Season.id == goat.season_id).first() if goat.season_id else None
            latest_w = (
                db.query(WeightRecord)
                .filter(WeightRecord.goat_id == goat.id)
                .order_by(WeightRecord.measurement_date.desc())
                .first()
            )
            med_count = db.query(MedicalRecord).filter(MedicalRecord.goat_id == goat.id).count()
            wt = latest_w.current_weight_kg if latest_w else goat.current_weight_kg
            return {
                "chat_type": "question",
                "answer": (
                    f"### {goat.goat_code} — {goat.species} ({goat.breed})\n"
                    f"- **Gender / Age:** {goat.gender} · {goat.age_group} · Purpose: {goat.purpose}\n"
                    f"- **Health & Sale Status:** {goat.health_status} · {goat.sale_status}\n"
                    f"- **Current Weight:** {wt:.1f} kg (Target: {goat.target_weight_kg:.1f} kg)\n"
                    f"- **Location:** {cage.cage_number + ' (' + cage.name + ')' if cage else 'Unassigned'} · Season: {season.name if season else 'N/A'}\n"
                    f"- **Medical Records:** {med_count} logged"
                ),
                "metrics": [
                    {"label": "Current Weight", "value": f"{wt:.1f} kg", "tone": "default"},
                    {"label": "Health", "value": goat.health_status, "tone": "warn" if goat.health_status == "Under Treatment" else "good"},
                    {"label": "Sale Status", "value": goat.sale_status, "tone": "good" if goat.sale_status == "Ready for Sale" else "default"},
                ],
                "rows": [],
                "followups": [
                    "Which goats are ready for sale?",
                    "What vaccinations or treatments are overdue?",
                    "Give me a full farm health & risk brief",
                ],
                "links": [{"label": "Open Goat Management", "route": f"/goats?lookup={goat.goat_code}"}],
            }

    # 2. Overdue vaccinations / health / treatment
    if any(k in ql for k in ["vaccin", "overdue", "health", "medical", "treatment", "deworm", "sick", "disease"]):
        live_goats = db.query(Goat).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold").all()
        under_tx = [g for g in live_goats if g.health_status == "Under Treatment"]
        due_meds = (
            db.query(MedicalRecord)
            .filter(MedicalRecord.next_due_date.isnot(None), MedicalRecord.next_due_date <= today + timedelta(days=7), MedicalRecord.status != "Completed")
            .order_by(MedicalRecord.next_due_date.asc())
            .all()
        )
        overdue = [m for m in due_meds if m.next_due_date and m.next_due_date < today]
        upcoming = [m for m in due_meds if m.next_due_date and m.next_due_date >= today]

        rows = [
            {
                "title": f"{m.medicine_name} ({m.medical_category_name})",
                "subtitle": f"Due {m.next_due_date.isoformat()} · Status: {m.status}",
                "badge": "Overdue" if m.next_due_date and m.next_due_date < today else "Due Soon",
                "route": "/health",
            }
            for m in due_meds[:6]
        ]
        if not rows and under_tx:
            rows = [
                {
                    "title": f"{g.goat_code} ({g.breed})",
                    "subtitle": f"{g.species} · {g.gender} · {g.current_weight_kg:.1f} kg",
                    "badge": "Under Treatment",
                    "route": f"/goats?lookup={g.goat_code}",
                }
                for g in under_tx[:6]
            ]

        return {
            "chat_type": "task",
            "answer": (
                f"### Herd Health & Vaccination Status\n"
                f"- **Overdue vaccinations/treatments:** {len(overdue)}\n"
                f"- **Due within next 7 days:** {len(upcoming)}\n"
                f"- **Animals currently under treatment:** {len(under_tx)} out of {len(live_goats)} live animals\n\n"
                + (
                    "Prioritize completing overdue doses first and isolating/monitoring animals under treatment."
                    if (overdue or under_tx)
                    else "Great news — no overdue medical schedules right now!"
                )
            ),
            "metrics": [
                {"label": "Overdue Meds", "value": str(len(overdue)), "tone": "warn" if overdue else "good"},
                {"label": "Due in 7 Days", "value": str(len(upcoming)), "tone": "default"},
                {"label": "Under Treatment", "value": str(len(under_tx)), "tone": "warn" if under_tx else "good"},
            ],
            "rows": rows,
            "followups": [
                "Give me a full farm health & risk brief",
                "How are the cages & capacity looking?",
                "Which goats are ready for sale?",
            ],
            "links": [{"label": "Open Vaccination & Health", "route": "/health"}],
        }

    # 3. Ready for sale
    if any(k in ql for k in ["ready for sale", "ready", "sellable", "for sale"]):
        ready = (
            db.query(Goat)
            .filter(Goat.death_status.is_(False), Goat.sale_status == "Ready for Sale")
            .order_by(Goat.current_weight_kg.desc())
            .all()
        )
        fin = compute_financial_summary(db)
        avg_price = fin["avg_selling_price_per_goat"] or 12000.0
        est_value = safe_round(len(ready) * avg_price)
        return {
            "chat_type": "report",
            "answer": (
                f"### Animals Ready for Sale\n"
                f"There are **{len(ready)}** live animals marked **Ready for Sale**.\n"
                f"- **Estimated Market Value:** ~{_fmt_inr(est_value)} (based on avg selling price {_fmt_inr(avg_price)}/head)\n"
                + (f"- **Heaviest ready animal:** {ready[0].goat_code} at {ready[0].current_weight_kg:.1f} kg ({ready[0].breed})" if ready else "")
            ),
            "metrics": [
                {"label": "Ready for Sale", "value": str(len(ready)), "tone": "good"},
                {"label": "Avg Sale Price", "value": _fmt_inr(avg_price), "tone": "default"},
                {"label": "Est. Stock Value", "value": _fmt_inr(est_value), "tone": "good"},
            ],
            "rows": [
                {
                    "title": f"{g.goat_code} · {g.breed} ({g.gender})",
                    "subtitle": f"Weight: {g.current_weight_kg:.1f} kg (Target {g.target_weight_kg:.1f} kg)",
                    "badge": f"{g.current_weight_kg:.1f} kg",
                    "route": f"/goats?lookup={g.goat_code}",
                }
                for g in ready[:6]
            ],
            "followups": [
                "Forecast next month revenue and sales",
                "Which customers have pending dues?",
                "Show profit, revenue, and expense summary",
            ],
            "links": [
                {"label": "View Goats", "route": "/goats"},
                {"label": "Create Sale", "route": "/sales"},
            ],
        }

    # 4. Customer dues / Supplier dues
    if any(k in ql for k in ["due", "dues", "receivable", "payable", "owe", "pending payment", "supplier", "customer"]):
        due_sales = db.query(Sale).filter(Sale.balance_amount > 0).order_by(Sale.balance_amount.desc()).all()
        customers = {c.id: c for c in db.query(Customer).all()}
        pending_purchases = db.query(Purchase).filter(Purchase.total_amount > Purchase.amount_paid).all()
        suppliers = {s.id: s for s in db.query(Supplier).all()}

        cust_total = sum(s.balance_amount for s in due_sales)
        supp_total = sum(max(0.0, p.total_amount - p.amount_paid) for p in pending_purchases)

        if "supplier" in ql:
            rows = [
                {
                    "title": suppliers.get(p.supplier_id).name if suppliers.get(p.supplier_id) else f"Supplier #{p.supplier_id}",
                    "subtitle": f"Purchase {p.purchase_code} · {p.purchase_date.isoformat()}",
                    "badge": _fmt_inr(max(0.0, p.total_amount - p.amount_paid)),
                    "route": "/purchases",
                }
                for p in pending_purchases[:6]
            ]
        else:
            rows = [
                {
                    "title": customers.get(s.customer_id).name if customers.get(s.customer_id) else f"Customer #{s.customer_id}",
                    "subtitle": f"Sale {s.sale_code} · {s.sale_date.isoformat()}",
                    "badge": _fmt_inr(s.balance_amount),
                    "route": "/billing",
                }
                for s in due_sales[:6]
            ]

        return {
            "chat_type": "report",
            "answer": (
                f"### Receivables & Payables Summary\n"
                f"- **Customer Dues (Receivable):** {_fmt_inr(cust_total)} across {len(due_sales)} sales\n"
                f"- **Supplier Dues (Payable):** {_fmt_inr(supp_total)} across {len(pending_purchases)} purchases"
            ),
            "metrics": [
                {"label": "Customer Dues", "value": _fmt_inr(cust_total), "tone": "warn" if cust_total > 0 else "good"},
                {"label": "Supplier Dues", "value": _fmt_inr(supp_total), "tone": "default"},
                {"label": "Net Cash Gap", "value": _fmt_inr(cust_total - supp_total), "tone": "good" if cust_total >= supp_total else "warn"},
            ],
            "rows": rows,
            "followups": [
                "Show profit, revenue, and expense summary",
                "Forecast next month revenue and sales",
                "Which goats are ready for sale?",
            ],
            "links": [
                {"label": "Open Billing & Invoices", "route": "/billing"},
                {"label": "Open Purchases", "route": "/purchases"},
            ],
        }

    # 5. Financial / Profit / Forecast
    if any(k in ql for k in ["profit", "loss", "revenue", "expense", "financ", "money", "income", "forecast", "predict", "next month"]):
        fin = compute_financial_summary(db)
        insights = build_lucy_insights(db)
        fc = insights["forecast"]
        total_exp = fin["total_medical_expenses"] + fin["total_feed_expenses"] + fin["other_farm_expenses"]
        return {
            "chat_type": "report",
            "answer": (
                f"### Financial Performance & Free Forecast\n"
                f"- **Total Sales Revenue:** {_fmt_inr(fin['total_sales_revenue'])}\n"
                f"- **Purchase Investment:** {_fmt_inr(fin['total_purchase_investment'])}\n"
                f"- **Operational Expenses:** {_fmt_inr(total_exp)} (Feed {_fmt_inr(fin['total_feed_expenses'])}, Medical {_fmt_inr(fin['total_medical_expenses'])}, Other {_fmt_inr(fin['other_farm_expenses'])})\n"
                f"- **Net Profit / Loss:** "
                + (f"**+{_fmt_inr(fin['total_profit'])} Profit**" if fin["total_profit"] > 0 else f"**-{_fmt_inr(fin['total_loss'])} Loss**")
                + f"\n- **Next Month Projected Revenue:** ~{_fmt_inr(fc['projected_next_month_revenue'])} (plus ~{_fmt_inr(fc['potential_ready_stock_value'])} in ready-for-sale stock)"
            ),
            "metrics": [
                {"label": "Sales Revenue", "value": _fmt_inr(fin["total_sales_revenue"]), "tone": "good"},
                {"label": "Operational Exp.", "value": _fmt_inr(total_exp), "tone": "default"},
                {"label": "Net Profit" if fin["total_profit"] > 0 else "Net Loss", "value": _fmt_inr(fin["total_profit"] or fin["total_loss"]), "tone": "good" if fin["total_profit"] > 0 else "warn"},
                {"label": "Projected Next Mo.", "value": _fmt_inr(fc["projected_next_month_revenue"]), "tone": "good"},
            ],
            "rows": [],
            "followups": [
                "Which customers have pending dues?",
                "Which goats are ready for sale?",
                "Give me a full farm health & risk brief",
            ],
            "links": [
                {"label": "Open Expenses", "route": "/expenses"},
                {"label": "Open Reports", "route": "/reports"},
            ],
        }

    # 6. Cages & Capacity
    if any(k in ql for k in ["cage", "capacity", "shed", "space", "crowd"]):
        cages = db.query(Cage).all()
        live_goats = db.query(Goat).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold").all()
        occ: dict[int, int] = {}
        for g in live_goats:
            if g.current_cage_id:
                occ[g.current_cage_id] = occ.get(g.current_cage_id, 0) + 1
        total_cap = sum(c.max_capacity for c in cages)
        pct = safe_round((len(live_goats) / total_cap) * 100) if total_cap else 0.0
        rows = [
            {
                "title": f"{c.cage_number} — {c.name}",
                "subtitle": f"Shed: {c.shed_name or 'Main'} · Status: {c.status}",
                "badge": f"{occ.get(c.id, 0)} / {c.max_capacity}",
                "route": "/cages",
            }
            for c in sorted(cages, key=lambda x: occ.get(x.id, 0) / max(1, x.max_capacity), reverse=True)[:6]
        ]
        return {
            "chat_type": "report",
            "answer": (
                f"### Cage & Capacity Utilization\n"
                f"- **Total Cages:** {len(cages)} · **Total Capacity:** {total_cap} animals\n"
                f"- **Current Live Occupancy:** {len(live_goats)} animals (**{pct}%** utilization)"
            ),
            "metrics": [
                {"label": "Active Cages", "value": str(len(cages)), "tone": "default"},
                {"label": "Occupancy", "value": f"{pct}%", "tone": "warn" if pct > 90 else "good"},
                {"label": "Free Slots", "value": str(max(0, total_cap - len(live_goats))), "tone": "good"},
            ],
            "rows": rows,
            "followups": [
                "How many live goats & sheep do we have?",
                "Which goats are ready for sale?",
                "Give me a full farm health & risk brief",
            ],
            "links": [{"label": "Open Cages", "route": "/cages"}],
        }

    # 7. Breeding & Pregnant females
    if any(k in ql for k in ["pregnan", "breed", "kid", "kidding", "doe", "female", "mating"]):
        pregnant = (
            db.query(BreedingRecord)
            .filter(BreedingRecord.status == "Bred / Pregnant")
            .order_by(BreedingRecord.expected_due_date.asc())
            .all()
        )
        delivered = db.query(BreedingRecord).filter(BreedingRecord.status == "Delivered").all()
        total_kids = sum(b.kids_born_count for b in delivered)
        goats_map = {g.id: g for g in db.query(Goat).all()}
        rows = [
            {
                "title": f"{b.breeding_code} · Dam: {goats_map[b.dam_id].goat_code if b.dam_id in goats_map else b.dam_id}",
                "subtitle": f"Mated: {b.mating_date or 'N/A'} · Due: {b.expected_due_date or 'TBD'}",
                "badge": b.status,
                "route": "/goats",
            }
            for b in pregnant[:6]
        ]
        return {
            "chat_type": "report",
            "answer": (
                f"### Breeding & Pregnancy Overview\n"
                f"- **Currently Pregnant:** {len(pregnant)} females\n"
                f"- **Completed Deliveries:** {len(delivered)} ({total_kids} kids born)"
            ),
            "metrics": [
                {"label": "Pregnant Does", "value": str(len(pregnant)), "tone": "good"},
                {"label": "Deliveries", "value": str(len(delivered)), "tone": "default"},
                {"label": "Kids Born", "value": str(total_kids), "tone": "good"},
            ],
            "rows": rows,
            "followups": [
                "How many live goats & sheep do we have?",
                "What vaccinations or treatments are overdue?",
                "How are the cages & capacity looking?",
            ],
            "links": [{"label": "Open Goat Management", "route": "/goats"}],
        }

    # 8. Weight gainers
    if any(k in ql for k in ["weight", "gain", "adg", "heaviest", "growth"]):
        top_weights = (
            db.query(WeightRecord)
            .order_by(WeightRecord.average_daily_gain_kg.desc(), WeightRecord.current_weight_kg.desc())
            .limit(6)
            .all()
        )
        goats_map = {g.id: g for g in db.query(Goat).all()}
        avg_w = db.query(func.avg(Goat.current_weight_kg)).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold").scalar() or 0.0
        rows = [
            {
                "title": f"{goats_map[w.goat_id].goat_code if w.goat_id in goats_map else w.goat_id} · {w.current_weight_kg:.1f} kg",
                "subtitle": f"ADG: {w.average_daily_gain_kg:.3f} kg/day · Measured {w.measurement_date.isoformat()}",
                "badge": f"+{w.weight_gained_kg:.1f} kg",
                "route": "/weights",
            }
            for w in top_weights
        ]
        return {
            "chat_type": "report",
            "answer": (
                f"### Herd Weight & Growth Summary\n"
                f"- **Average Live Animal Weight:** {avg_w:.1f} kg\n"
                + (f"- **Top Daily Gainer:** {rows[0]['title']} ({rows[0]['subtitle']})" if rows else "")
            ),
            "metrics": [
                {"label": "Avg Live Weight", "value": f"{avg_w:.1f} kg", "tone": "good"},
                {"label": "Top ADG", "value": f"{top_weights[0].average_daily_gain_kg:.3f} kg/d" if top_weights else "N/A", "tone": "good"},
            ],
            "rows": rows,
            "followups": [
                "Which goats are ready for sale?",
                "Compare active seasons and batches",
                "Show profit, revenue, and expense summary",
            ],
            "links": [{"label": "Open Weight Management", "route": "/weights"}],
        }

    # 9. Seasons & Batches
    if any(k in ql for k in ["season", "batch"]):
        seasons = db.query(Season).all()
        live_goats = db.query(Goat).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold").all()
        by_s: dict[int, int] = {}
        for g in live_goats:
            if g.season_id:
                by_s[g.season_id] = by_s.get(g.season_id, 0) + 1
        rows = [
            {
                "title": f"{s.name} ({s.code})",
                "subtitle": f"Status: {s.status} · Target: {s.target_weight_kg:.1f} kg",
                "badge": f"{by_s.get(s.id, 0)} live",
                "route": "/seasons",
            }
            for s in seasons[:6]
        ]
        return {
            "chat_type": "report",
            "answer": f"### Seasons & Batches\nYou have **{len(seasons)}** seasons configured across **{len(live_goats)}** live animals.",
            "metrics": [
                {"label": "Total Seasons", "value": str(len(seasons)), "tone": "default"},
                {"label": "Live Animals", "value": str(len(live_goats)), "tone": "good"},
            ],
            "rows": rows,
            "followups": [
                "How are the cages & capacity looking?",
                "Show profit, revenue, and expense summary",
                "Which goats are ready for sale?",
            ],
            "links": [{"label": "Open Seasons & Batches", "route": "/seasons"}],
        }

    # 10. Default: Full Farm Brief / Live Flock Count
    insights = build_lucy_insights(db)
    m = insights["metrics"]
    fc = insights["forecast"]
    live_goats = db.query(Goat).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold").all()
    goat_cnt = sum(1 for g in live_goats if g.species == "Goat")
    sheep_cnt = sum(1 for g in live_goats if g.species == "Sheep")
    return {
        "chat_type": "report",
        "answer": (
            f"### Farm Intelligence Brief\n"
            f"- **Farm Health Score:** **{insights['health_score']}/100** ({insights['health_label']})\n"
            f"- **Live Flock:** **{m['live_count']}** animals ({goat_cnt} Goats, {sheep_cnt} Sheep)\n"
            f"- **Ready for Sale:** {m['ready_for_sale']} (est. value {_fmt_inr(fc['potential_ready_stock_value'])})\n"
            f"- **Under Treatment:** {m['under_treatment']} · **Overdue Meds:** {m['overdue_meds']}\n"
            f"- **Cage Occupancy:** {m['cage_occupancy_pct']}% of {m['total_capacity']} capacity\n"
            f"- **Customer Dues:** {_fmt_inr(fc['outstanding_dues'])}"
        ),
        "metrics": [
            {"label": "Health Score", "value": f"{insights['health_score']}/100", "tone": "good" if insights["health_score"] >= 75 else "warn"},
            {"label": "Live Flock", "value": str(m["live_count"]), "tone": "default"},
            {"label": "Ready for Sale", "value": str(m["ready_for_sale"]), "tone": "good"},
            {"label": "Cage Occupancy", "value": f"{m['cage_occupancy_pct']}%", "tone": "warn" if m["cage_occupancy_pct"] > 90 else "default"},
        ],
        "rows": [
            {"title": s["title"], "subtitle": s["detail"], "badge": s["kind"].upper(), "route": s["route"]}
            for s in insights["signals"][:4]
        ],
        "followups": [
            "Show profit, revenue, and expense summary",
            "What vaccinations or treatments are overdue?",
            "Which goats are ready for sale?",
            "Which customers have pending dues?",
        ],
        "links": [
            {"label": "Dashboard", "route": "/"},
            {"label": "Health & Vaccines", "route": "/health"},
        ],
    }
