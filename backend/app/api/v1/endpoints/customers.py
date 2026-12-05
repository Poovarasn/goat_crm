from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Customer, Invoice, Payment, Sale, User
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.operations import CustomerCreate, CustomerUpdate
from app.utils.codes import generate_next_code, safe_round

router = APIRouter(prefix="/customers", tags=["Customers"])


def _enrich_customer(db: Session, c: Customer) -> dict:
    sales = db.query(Sale).filter(Sale.customer_id == c.id).order_by(Sale.sale_date.desc()).all()
    total_amt = sum(s.final_amount for s in sales)
    outstanding = sum(max(0.0, s.balance_amount) for s in sales)
    last_date = sales[0].sale_date if sales else None
    wa_digits = "".join(ch for ch in (c.whatsapp_number or c.phone or "") if ch.isdigit())
    wa_link = f"https://wa.me/{wa_digits}?text={quote(f'Hello {c.name}, greetings from our Goat Farm!')}" if wa_digits else None
    return {
        "id": c.id,
        "customer_code": c.customer_code,
        "name": c.name,
        "phone": c.phone,
        "whatsapp_number": c.whatsapp_number,
        "email": c.email,
        "address": c.address,
        "notes": c.notes,
        "is_sample": c.is_sample,
        "total_orders": len(sales),
        "total_purchase_amount": safe_round(total_amt),
        "outstanding_amount": safe_round(outstanding),
        "last_purchase_date": last_date,
        "whatsapp_link": wa_link,
        "created_at": c.created_at,
    }


@router.get("")
def list_customers(
    search: Optional[str] = Query(default=None),
    outstanding_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Customer)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Customer.name.ilike(like))
            | (Customer.phone.ilike(like))
            | (Customer.customer_code.ilike(like))
        )
    customers = [_enrich_customer(db, c) for c in q.order_by(Customer.name.asc()).all()]
    if outstanding_only:
        customers = [c for c in customers if c["outstanding_amount"] > 0]
    return customers


@router.post("", status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    code = generate_next_code(db, Customer, Customer.customer_code, "CUST-", 4)
    customer = Customer(
        farm_id=user.farm_id,
        customer_code=code,
        name=payload.name.strip(),
        phone=payload.phone,
        whatsapp_number=payload.whatsapp_number or payload.phone,
        email=payload.email,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(customer)
    db.flush()
    log_audit(db, action="CREATE", entity_type="customer", entity_id=customer.id, user=user)
    db.commit()
    db.refresh(customer)
    return _enrich_customer(db, customer)


@router.get("/{customer_id}/history")
def customer_history(customer_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    sales = db.query(Sale).filter(Sale.customer_id == customer_id).order_by(Sale.sale_date.desc()).all()
    invoices = db.query(Invoice).filter(Invoice.customer_id == customer_id).order_by(Invoice.invoice_date.desc()).all()
    payments = db.query(Payment).filter(Payment.customer_id == customer_id).order_by(Payment.payment_date.desc()).all()
    return {
        "customer": _enrich_customer(db, customer),
        "sales": [
            {
                "id": s.id,
                "sale_code": s.sale_code,
                "sale_date": s.sale_date,
                "pricing_method": s.pricing_method,
                "quantity": s.quantity,
                "final_amount": s.final_amount,
                "advance_received": s.advance_received,
                "balance_amount": s.balance_amount,
                "payment_status": s.payment_status,
            }
            for s in sales
        ],
        "invoices": [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date,
                "grand_total": inv.grand_total,
                "balance_due": inv.balance_due,
                "payment_status": inv.payment_status,
            }
            for inv in invoices
        ],
        "payments": [
            {
                "id": p.id,
                "payment_code": p.payment_code,
                "payment_date": p.payment_date,
                "amount": p.amount,
                "payment_method": p.payment_method,
            }
            for p in payments
        ],
    }


@router.put("/{customer_id}")
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(customer, k, v)
    log_audit(db, action="UPDATE", entity_type="customer", entity_id=customer.id, user=user)
    db.commit()
    db.refresh(customer)
    return _enrich_customer(db, customer)


@router.delete("/{customer_id}", response_model=MessageResponse)
def delete_customer(customer_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if db.query(Sale).filter(Sale.customer_id == customer_id).count() > 0:
        raise HTTPException(status_code=400, detail="Cannot delete customer with existing sales.")
    db.delete(customer)
    log_audit(db, action="DELETE", entity_type="customer", entity_id=customer_id, user=user)
    db.commit()
    return MessageResponse(message="Customer deleted.")
