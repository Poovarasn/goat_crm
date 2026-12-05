import csv
import io
from datetime import date
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    Cage,
    Customer,
    Expense,
    Goat,
    MedicalRecord,
    Purchase,
    Sale,
    Season,
    Supplier,
    User,
)
from app.reports.pdf_generator import generate_report_pdf
from app.services.finance import compute_financial_summary
from app.utils.codes import safe_round

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/overview")
def get_all_reports(
    season_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    suppliers = {s.id: s.name for s in db.query(Supplier).all()}
    customers = {c.id: c.name for c in db.query(Customer).all()}
    seasons = {s.id: s for s in db.query(Season).all()}
    cages = {c.id: c for c in db.query(Cage).all()}

    # 1. Purchase Report
    pq = db.query(Purchase)
    if season_id:
        pq = pq.filter(Purchase.season_id == season_id)
    if start_date:
        pq = pq.filter(Purchase.purchase_date >= start_date)
    if end_date:
        pq = pq.filter(Purchase.purchase_date <= end_date)
    purchases = pq.all()

    by_supplier: dict[str, dict] = {}
    by_season_pur: dict[str, dict] = {}
    for p in purchases:
        sn = suppliers.get(p.supplier_id, "Unknown")
        sb = by_supplier.setdefault(sn, {"supplier": sn, "purchases": 0, "goats": 0, "total_amount": 0.0})
        sb["purchases"] += 1
        sb["goats"] += p.goat_quantity
        sb["total_amount"] = safe_round(sb["total_amount"] + p.total_amount)

        s_name = seasons[p.season_id].name if p.season_id in seasons else "Unassigned"
        ssb = by_season_pur.setdefault(s_name, {"season": s_name, "purchases": 0, "goats": 0, "total_amount": 0.0})
        ssb["purchases"] += 1
        ssb["goats"] += p.goat_quantity
        ssb["total_amount"] = safe_round(ssb["total_amount"] + p.total_amount)

    # 2. Medical Report
    mq = db.query(MedicalRecord)
    if season_id:
        mq = mq.filter(MedicalRecord.season_id == season_id)
    meds = mq.all()
    today = date.today()
    goat_med_exp: dict[int, float] = {}
    for m in meds:
        if m.goat_id and m.cost > 0:
            goat_med_exp[m.goat_id] = round(goat_med_exp.get(m.goat_id, 0.0) + m.cost, 2)

    goats_map = {g.id: g for g in db.query(Goat).all()}
    top_med_goats = [
        {"goat_code": goats_map[gid].goat_code if gid in goats_map else str(gid), "medical_expense": amt}
        for gid, amt in sorted(goat_med_exp.items(), key=lambda x: -x[1])[:25]
    ]

    # 3. Weight Report
    gq = db.query(Goat).filter(Goat.death_status.is_(False), Goat.sale_status != "Sold")
    if season_id:
        gq = gq.filter(Goat.season_id == season_id)
    live_goats = gq.all()
    ready_goats = [g for g in live_goats if g.current_weight_kg >= g.target_weight_kg]
    below_target = [g for g in live_goats if g.current_weight_kg < g.target_weight_kg]

    cage_avg = []
    for cid, c in cages.items():
        cg = [g for g in live_goats if g.current_cage_id == cid]
        if cg:
            cage_avg.append({
                "cage_number": c.cage_number,
                "name": c.name,
                "goat_count": len(cg),
                "avg_weight_kg": safe_round(sum(g.current_weight_kg for g in cg) / len(cg)),
            })

    season_gain = []
    for sid, s in seasons.items():
        sg = [g for g in live_goats if g.season_id == sid]
        if sg:
            season_gain.append({
                "season": s.name,
                "goat_count": len(sg),
                "avg_initial_kg": safe_round(sum(g.initial_weight_kg for g in sg) / len(sg)),
                "avg_current_kg": safe_round(sum(g.current_weight_kg for g in sg) / len(sg)),
                "avg_gain_kg": safe_round(sum(g.current_weight_kg - g.initial_weight_kg for g in sg) / len(sg)),
            })

    # 4. Sales Report
    sq = db.query(Sale)
    if season_id:
        sq = sq.filter(Sale.season_id == season_id)
    if start_date:
        sq = sq.filter(Sale.sale_date >= start_date)
    if end_date:
        sq = sq.filter(Sale.sale_date <= end_date)
    sales = sq.all()

    by_customer: dict[str, dict] = {}
    by_cage_sales: dict[str, dict] = {}
    by_season_sales: dict[str, dict] = {}
    for s in sales:
        cn = customers.get(s.customer_id, "Unknown")
        cb = by_customer.setdefault(cn, {"customer": cn, "orders": 0, "goats": 0, "revenue": 0.0, "pending": 0.0})
        cb["orders"] += 1
        cb["goats"] += s.quantity
        cb["revenue"] = safe_round(cb["revenue"] + s.final_amount)
        cb["pending"] = safe_round(cb["pending"] + s.balance_amount)

        cg_name = cages[s.cage_id].cage_number if s.cage_id in cages else "Mixed/Unassigned"
        cgb = by_cage_sales.setdefault(cg_name, {"cage": cg_name, "orders": 0, "revenue": 0.0})
        cgb["orders"] += 1
        cgb["revenue"] = safe_round(cgb["revenue"] + s.final_amount)

        s_name = seasons[s.season_id].name if s.season_id in seasons else "Unassigned"
        ssb = by_season_sales.setdefault(s_name, {"season": s_name, "orders": 0, "goats": 0, "revenue": 0.0})
        ssb["orders"] += 1
        ssb["goats"] += s.quantity
        ssb["revenue"] = safe_round(ssb["revenue"] + s.final_amount)

    # 5. Financial Report & Season P&L
    financial = compute_financial_summary(db, season_id=season_id, start_date=start_date, end_date=end_date)
    profit_per_season = []
    for sid, s in seasons.items():
        if season_id and sid != season_id:
            continue
        sf = compute_financial_summary(db, season_id=sid, start_date=start_date, end_date=end_date)
        profit_per_season.append({
            "season": s.name,
            "purchase_investment": sf["total_purchase_investment"],
            "operational_expenses": sf["total_operational_expenses"],
            "sales_revenue": sf["total_sales_revenue"],
            "net_profit": sf["net_profit"],
        })

    return {
        "purchase_report": {
            "total_goats_purchased": sum(p.goat_quantity for p in purchases),
            "total_purchase_amount": safe_round(sum(p.total_amount for p in purchases)),
            "by_supplier": list(by_supplier.values()),
            "by_season": list(by_season_pur.values()),
        },
        "medical_report": {
            "total_vaccination_expenses": financial["total_vaccination_expenses"],
            "total_deworming_expenses": financial["total_deworming_expenses"],
            "total_liver_tonic_expenses": financial["total_liver_tonic_expenses"],
            "total_veterinary_expenses": financial["total_veterinary_expenses"],
            "pending_vaccinations": sum(1 for m in meds if m.status == "Scheduled" and (not m.next_due_date or m.next_due_date >= today)),
            "overdue_treatments": sum(1 for m in meds if m.status == "Overdue" or (m.status == "Scheduled" and m.next_due_date and m.next_due_date < today)),
            "goat_wise_expenses": top_med_goats,
        },
        "weight_report": {
            "ready_for_sale_count": len(ready_goats),
            "below_target_count": len(below_target),
            "cage_wise_average_weight": cage_avg,
            "season_wise_weight_gain": season_gain,
            "ready_for_sale_goats": [
                {"goat_code": g.goat_code, "breed": g.breed, "current_weight_kg": g.current_weight_kg, "target_weight_kg": g.target_weight_kg}
                for g in ready_goats[:50]
            ],
        },
        "sales_report": {
            "total_goats_sold": sum(s.quantity for s in sales),
            "total_sales_revenue": safe_round(sum(s.final_amount for s in sales)),
            "pending_payments": safe_round(sum(max(0.0, s.balance_amount) for s in sales)),
            "by_customer": list(by_customer.values()),
            "by_cage": list(by_cage_sales.values()),
            "by_season": list(by_season_sales.values()),
        },
        "financial_report": {
            **financial,
            "profit_per_season": profit_per_season,
        },
    }


@router.get("/export")
def export_report(
    report_type: str = Query(..., pattern="^(financial|purchase|medical|weight|sales)$"),
    file_format: str = Query(default="xlsx", pattern="^(xlsx|csv|pdf)$"),
    season_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    data = get_all_reports(season_id=season_id, start_date=start_date, end_date=end_date, db=db, _user=user)

    if report_type == "financial":
        fin = data["financial_report"]
        title = "Financial & P&L Report"
        columns = ["Metric", "Amount / Value (INR)"]
        rows: List[List[Any]] = [
            ["Total Purchase Investment", fin["total_purchase_investment"]],
            ["Total Vaccination Expenses", fin["total_vaccination_expenses"]],
            ["Total Deworming Expenses", fin["total_deworming_expenses"]],
            ["Total Liver Tonic Expenses", fin["total_liver_tonic_expenses"]],
            ["Total Veterinary Expenses", fin["total_veterinary_expenses"]],
            ["Total Feed Expenses", fin["total_feed_expenses"]],
            ["Other Farm Expenses", fin["other_farm_expenses"]],
            ["Total Operational Expenses", fin["total_operational_expenses"]],
            ["Total Sales Revenue", fin["total_sales_revenue"]],
            ["Outstanding Customer Payments", fin["total_outstanding_customer_payments"]],
            ["Pending Supplier Payments", fin["total_supplier_payments_pending"]],
            ["Gross Profit", fin["gross_profit"]],
            ["Net Profit / (Loss)", fin["net_profit"]],
            ["Profit per Goat", fin["profit_per_goat"]],
        ]
    elif report_type == "purchase":
        title = "Supplier-wise Purchase Report"
        columns = ["Supplier", "Purchases", "Goats", "Total Amount (INR)"]
        rows = [[r["supplier"], r["purchases"], r["goats"], r["total_amount"]] for r in data["purchase_report"]["by_supplier"]]
    elif report_type == "medical":
        title = "Goat-wise Medical Expense Report"
        columns = ["Goat ID", "Total Medical Expense (INR)"]
        rows = [[r["goat_code"], r["medical_expense"]] for r in data["medical_report"]["goat_wise_expenses"]]
    elif report_type == "weight":
        title = "Cage-wise Average Weight Report"
        columns = ["Cage No", "Cage Name", "Goat Count", "Avg Weight (kg)"]
        rows = [[r["cage_number"], r["name"], r["goat_count"], r["avg_weight_kg"]] for r in data["weight_report"]["cage_wise_average_weight"]]
    else:
        title = "Customer-wise Sales Report"
        columns = ["Customer", "Orders", "Goats", "Revenue (INR)", "Pending (INR)"]
        rows = [[r["customer"], r["orders"], r["goats"], r["revenue"], r["pending"]] for r in data["sales_report"]["by_customer"]]

    if file_format == "csv":
        s_buf = io.StringIO()
        writer = csv.writer(s_buf)
        writer.writerow(columns)
        writer.writerows(rows)
        return StreamingResponse(
            io.BytesIO(s_buf.getvalue().encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={report_type}_report.csv"},
        )
    if file_format == "pdf":
        pdf_bytes = generate_report_pdf(title, f"Generated on {date.today().isoformat()}", columns, rows)
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={report_type}_report.pdf"},
        )

    wb = Workbook()
    ws = wb.active
    ws.title = report_type.capitalize()
    ws.append(columns)
    for row in rows:
        ws.append(row)
    b_buf = io.BytesIO()
    wb.save(b_buf)
    b_buf.seek(0)
    return StreamingResponse(
        b_buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={report_type}_report.xlsx"},
    )
