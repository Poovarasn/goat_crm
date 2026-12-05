from datetime import date
from typing import Any, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import (
    Cage,
    Expense,
    Goat,
    MedicalRecord,
    Purchase,
    Sale,
    SaleItem,
    Season,
    WeightRecord,
)
from app.utils.codes import safe_round

MEDICAL_EXPENSE_CATEGORIES = {
    "Vaccination expenses",
    "Deworming expenses",
    "Liver tonic expenses",
    "Veterinary expenses",
}


def compute_financial_summary(
    db: Session,
    season_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict[str, Any]:
    """
    Centralized accounting service.
    Guarantees zero double-counting:
    - Goat purchases come exclusively from `purchases.total_amount`.
    - Operational & medical expenses come exclusively from `expenses` (excluding any source_type='purchase').
    - Sales revenue comes exclusively from `sales.final_amount`.
    """
    purchase_q = db.query(Purchase)
    expense_q = db.query(Expense).filter(Expense.source_type != "purchase")
    sale_q = db.query(Sale)

    if season_id is not None:
        purchase_q = purchase_q.filter(Purchase.season_id == season_id)
        expense_q = expense_q.filter(Expense.season_id == season_id)
        sale_q = sale_q.filter(Sale.season_id == season_id)
    if start_date is not None:
        purchase_q = purchase_q.filter(Purchase.purchase_date >= start_date)
        expense_q = expense_q.filter(Expense.expense_date >= start_date)
        sale_q = sale_q.filter(Sale.sale_date >= start_date)
    if end_date is not None:
        purchase_q = purchase_q.filter(Purchase.purchase_date <= end_date)
        expense_q = expense_q.filter(Expense.expense_date <= end_date)
        sale_q = sale_q.filter(Sale.sale_date <= end_date)

    purchases = purchase_q.all()
    expenses = expense_q.all()
    sales = sale_q.all()

    total_purchase_investment = sum(p.total_amount for p in purchases)
    total_supplier_payments_pending = sum(max(0.0, p.total_amount - p.amount_paid) for p in purchases)
    total_purchased_goats = sum(p.goat_quantity for p in purchases)
    avg_purchase_price = (
        sum(p.goat_purchase_amount for p in purchases) / total_purchased_goats
        if total_purchased_goats > 0
        else 0.0
    )

    vaccination_expenses = sum(e.amount for e in expenses if e.category == "Vaccination expenses")
    deworming_expenses = sum(e.amount for e in expenses if e.category == "Deworming expenses")
    liver_tonic_expenses = sum(e.amount for e in expenses if e.category == "Liver tonic expenses")
    veterinary_expenses = sum(e.amount for e in expenses if e.category == "Veterinary expenses")
    medical_expenses = vaccination_expenses + deworming_expenses + liver_tonic_expenses + veterinary_expenses
    feed_expenses = sum(e.amount for e in expenses if e.category == "Feed expenses")
    other_farm_expenses = sum(
        e.amount
        for e in expenses
        if e.category not in MEDICAL_EXPENSE_CATEGORIES and e.category != "Feed expenses"
    )
    total_operational_expenses = medical_expenses + feed_expenses + other_farm_expenses

    total_sales_revenue = sum(s.final_amount for s in sales)
    total_outstanding_customer_payments = sum(max(0.0, s.balance_amount) for s in sales)
    total_sold_goats_in_sales = sum(s.quantity for s in sales)
    avg_selling_price = (
        total_sales_revenue / total_sold_goats_in_sales if total_sold_goats_in_sales > 0 else 0.0
    )

    gross_profit = total_sales_revenue - total_purchase_investment
    net_profit_raw = total_sales_revenue - (total_purchase_investment + total_operational_expenses)
    total_profit = max(0.0, net_profit_raw)
    total_loss = max(0.0, -net_profit_raw)
    profit_per_goat = (
        net_profit_raw / total_sold_goats_in_sales if total_sold_goats_in_sales > 0 else 0.0
    )

    return {
        "total_purchase_investment": safe_round(total_purchase_investment),
        "total_vaccination_expenses": safe_round(vaccination_expenses),
        "total_deworming_expenses": safe_round(deworming_expenses),
        "total_liver_tonic_expenses": safe_round(liver_tonic_expenses),
        "total_veterinary_expenses": safe_round(veterinary_expenses),
        "total_medical_expenses": safe_round(medical_expenses),
        "total_feed_expenses": safe_round(feed_expenses),
        "other_farm_expenses": safe_round(other_farm_expenses),
        "total_operational_expenses": safe_round(total_operational_expenses),
        "total_sales_revenue": safe_round(total_sales_revenue),
        "total_outstanding_customer_payments": safe_round(total_outstanding_customer_payments),
        "total_supplier_payments_pending": safe_round(total_supplier_payments_pending),
        "gross_profit": safe_round(gross_profit),
        "net_profit": safe_round(net_profit_raw),
        "total_profit": safe_round(total_profit),
        "total_loss": safe_round(total_loss),
        "avg_purchase_price_per_goat": safe_round(avg_purchase_price),
        "avg_selling_price_per_goat": safe_round(avg_selling_price),
        "profit_per_goat": safe_round(profit_per_goat),
    }


def sync_medical_expense(db: Session, record: MedicalRecord, user_id: Optional[int] = None) -> None:
    """Create, update, or remove the single linked Expense entry for a MedicalRecord."""
    existing = (
        db.query(Expense)
        .filter(Expense.source_type == "medical", Expense.source_id == record.id)
        .first()
    )
    if record.cost <= 0 or record.status == "Cancelled":
        if existing:
            db.delete(existing)
        return

    cat_map = {
        "Deworming": "Deworming expenses",
        "Liver tonic": "Liver tonic expenses",
        "Medical treatments": "Veterinary expenses",
        "Veterinary consultations": "Veterinary expenses",
    }
    expense_cat = cat_map.get(record.medical_category_name, "Vaccination expenses")
    exp_date = record.administered_date or record.next_due_date or date.today()
    desc = f"{record.medical_category_name}: {record.medicine_name}"

    if existing:
        existing.expense_date = exp_date
        existing.category = expense_cat
        existing.description = desc
        existing.amount = record.cost
        existing.season_id = record.season_id
        existing.batch_id = record.batch_id
        existing.cage_id = record.cage_id
        existing.goat_id = record.goat_id
    else:
        from app.utils.codes import generate_next_code

        exp_code = generate_next_code(db, Expense, Expense.expense_code, "EXP-", 5)
        db.add(
            Expense(
                expense_code=exp_code,
                farm_id=record.farm_id,
                expense_date=exp_date,
                category=expense_cat,
                description=desc,
                amount=record.cost,
                payment_method="Cash",
                recipient_name=record.administered_by or "Veterinary Supplier",
                season_id=record.season_id,
                batch_id=record.batch_id,
                cage_id=record.cage_id,
                goat_id=record.goat_id,
                source_type="medical",
                source_id=record.id,
                created_by=user_id,
                is_sample=record.is_sample,
            )
        )
