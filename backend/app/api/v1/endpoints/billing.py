import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    Customer,
    Expense,
    Farm,
    Invoice,
    Payment,
    Purchase,
    Sale,
    SaleItem,
    Supplier,
    User,
)
from app.repositories.audit import log_audit
from app.reports.pdf_generator import generate_invoice_pdf
from app.schemas.operations import PaymentCreate
from app.utils.codes import generate_next_code, get_financial_year, paginate_query, safe_round

router = APIRouter(tags=["Billing, Invoices & Payments"])


@router.get("/invoices")
def list_invoices(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    invoice_type: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Invoice)
    if invoice_type:
        q = q.filter(Invoice.invoice_type == invoice_type)
    if payment_status:
        q = q.filter(Invoice.payment_status == payment_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(Invoice.invoice_number.ilike(like))
    q = q.order_by(Invoice.invoice_date.desc(), Invoice.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    customers = {c.id: c.name for c in db.query(Customer).all()}
    suppliers = {s.id: s.name for s in db.query(Supplier).all()}

    paged["items"] = [
        {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "financial_year": inv.financial_year,
            "invoice_type": inv.invoice_type,
            "sale_id": inv.sale_id,
            "purchase_id": inv.purchase_id,
            "customer_id": inv.customer_id,
            "supplier_id": inv.supplier_id,
            "party_name": customers.get(inv.customer_id) or suppliers.get(inv.supplier_id) or "Farm Party",
            "invoice_date": inv.invoice_date,
            "due_date": inv.due_date,
            "subtotal": safe_round(inv.subtotal),
            "discount": safe_round(inv.discount),
            "additional_charges": safe_round(inv.additional_charges),
            "gst_rate": safe_round(inv.gst_rate),
            "gst_amount": safe_round(inv.gst_amount),
            "grand_total": safe_round(inv.grand_total),
            "amount_paid": safe_round(inv.amount_paid),
            "balance_due": safe_round(inv.balance_due),
            "payment_status": inv.payment_status,
            "is_sample": inv.is_sample,
        }
        for inv in paged["items"]
    ]
    return paged


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    farm = db.query(Farm).filter(Farm.id == inv.farm_id).first()

    party_name = ""
    party_phone = ""
    party_address = ""
    items = []

    if inv.customer_id:
        c = db.query(Customer).filter(Customer.id == inv.customer_id).first()
        if c:
            party_name, party_phone, party_address = c.name, c.phone or "", c.address or ""
    elif inv.supplier_id:
        s = db.query(Supplier).filter(Supplier.id == inv.supplier_id).first()
        if s:
            party_name, party_phone, party_address = s.name, s.phone or "", s.address or ""

    if inv.sale_id:
        sale_items = db.query(SaleItem).filter(SaleItem.sale_id == inv.sale_id).all()
        items = [
            {
                "description": it.description,
                "weight_kg": it.weight_kg,
                "unit_price": it.unit_price,
                "line_total": it.line_total,
            }
            for it in sale_items
        ]
    elif inv.purchase_id:
        pur = db.query(Purchase).filter(Purchase.id == inv.purchase_id).first()
        if pur:
            items = [
                {
                    "description": f"{pur.goat_quantity} {pur.breed} goat(s) ({pur.male_quantity}M / {pur.female_quantity}F)",
                    "weight_kg": pur.total_weight_kg,
                    "unit_price": pur.unit_price,
                    "line_total": pur.goat_purchase_amount,
                }
            ]

    if not items:
        items = [{"description": inv.notes or inv.invoice_type, "weight_kg": 0.0, "unit_price": inv.subtotal, "line_total": inv.subtotal}]

    pdf_bytes = generate_invoice_pdf(farm, inv, party_name, party_phone, party_address, items)
    safe_filename = inv.invoice_number.replace("/", "_")
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename={safe_filename}.pdf"},
    )


@router.get("/expenses/{expense_id}/receipt-pdf")
def download_expense_receipt_pdf(
    expense_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    exp = db.query(Expense).filter(Expense.id == expense_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    farm = db.query(Farm).filter(Farm.id == exp.farm_id).first()
    fy = get_financial_year(exp.expense_date, farm.financial_year_start_month if farm else 4)

    class _PseudoInvoice:
        invoice_number = f"EXP-RCPT/{exp.expense_code}"
        financial_year = fy
        invoice_type = "expense_receipt"
        invoice_date = exp.expense_date
        subtotal = exp.amount
        discount = 0.0
        additional_charges = 0.0
        gst_rate = 0.0
        gst_amount = 0.0
        grand_total = exp.amount
        amount_paid = exp.amount
        balance_due = 0.0
        payment_status = "Paid"
        notes = exp.notes

    pdf_bytes = generate_invoice_pdf(
        farm,
        _PseudoInvoice(),
        exp.recipient_name or "Farm Vendor",
        "",
        "",
        [{"description": f"{exp.category}: {exp.description}", "weight_kg": 0.0, "unit_price": exp.amount, "line_total": exp.amount}],
    )
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename={exp.expense_code}_receipt.pdf"},
    )


@router.get("/payments")
def list_payments(
    payment_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Payment)
    if payment_type:
        q = q.filter(Payment.payment_type == payment_type)
    payments = q.order_by(Payment.payment_date.desc(), Payment.id.desc()).limit(200).all()
    customers = {c.id: c.name for c in db.query(Customer).all()}
    suppliers = {s.id: s.name for s in db.query(Supplier).all()}
    return [
        {
            "id": p.id,
            "payment_code": p.payment_code,
            "payment_type": p.payment_type,
            "payment_date": p.payment_date,
            "amount": safe_round(p.amount),
            "payment_method": p.payment_method,
            "reference_number": p.reference_number,
            "party_name": customers.get(p.customer_id) or suppliers.get(p.supplier_id) or "-",
            "sale_id": p.sale_id,
            "purchase_id": p.purchase_id,
            "invoice_id": p.invoice_id,
            "notes": p.notes,
        }
        for p in payments
    ]


@router.post("/payments", status_code=201)
def record_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    prefix = "REC-" if payload.payment_type == "customer_receipt" else "PAY-"
    pay_code = generate_next_code(db, Payment, Payment.payment_code, prefix, 5)
    payment = Payment(
        payment_code=pay_code,
        farm_id=user.farm_id,
        payment_type=payload.payment_type,
        payment_date=payload.payment_date,
        amount=round(payload.amount, 2),
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        customer_id=payload.customer_id,
        supplier_id=payload.supplier_id,
        sale_id=payload.sale_id,
        purchase_id=payload.purchase_id,
        invoice_id=payload.invoice_id,
        notes=payload.notes,
        recorded_by=user.id,
    )
    db.add(payment)

    if payload.sale_id:
        sale = db.query(Sale).filter(Sale.id == payload.sale_id).first()
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found.")
        sale.advance_received = round(min(sale.final_amount, sale.advance_received + payload.amount), 2)
        sale.balance_amount = round(max(0.0, sale.final_amount - sale.advance_received), 2)
        sale.payment_status = "Paid" if sale.balance_amount <= 0 else "Partial"

        inv = db.query(Invoice).filter(Invoice.sale_id == sale.id).first()
        if inv:
            inv.amount_paid = sale.advance_received
            inv.balance_due = sale.balance_amount
            inv.payment_status = sale.payment_status

    if payload.purchase_id:
        pur = db.query(Purchase).filter(Purchase.id == payload.purchase_id).first()
        if not pur:
            raise HTTPException(status_code=404, detail="Purchase not found.")
        pur.amount_paid = round(min(pur.total_amount, pur.amount_paid + payload.amount), 2)
        pur.payment_status = "Paid" if pur.amount_paid >= pur.total_amount else "Partial"

        inv = db.query(Invoice).filter(Invoice.purchase_id == pur.id).first()
        if inv:
            inv.amount_paid = pur.amount_paid
            inv.balance_due = round(max(0.0, pur.total_amount - pur.amount_paid), 2)
            inv.payment_status = pur.payment_status

    log_audit(db, action="CREATE", entity_type="payment", user=user, details={"payment_code": pay_code, "amount": payload.amount})
    db.commit()
    db.refresh(payment)
    return {"id": payment.id, "payment_code": payment.payment_code, "message": "Payment recorded."}
