from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    Cage,
    CageAssignment,
    Customer,
    Farm,
    Goat,
    Invoice,
    Payment,
    Sale,
    SaleItem,
    Season,
    User,
)
from app.repositories.audit import log_audit
from app.schemas.common import MessageResponse
from app.schemas.operations import SaleCreate
from app.utils.codes import generate_next_code, get_financial_year, paginate_query, safe_round

router = APIRouter(prefix="/sales", tags=["Sales"])


def _enrich_sale(db: Session, s: Sale, customers_map: dict, seasons_map: dict, cages_map: dict) -> dict:
    cust = customers_map.get(s.customer_id)
    sea = seasons_map.get(s.season_id)
    cage = cages_map.get(s.cage_id)
    items = db.query(SaleItem).filter(SaleItem.sale_id == s.id).all()
    invoice = db.query(Invoice).filter(Invoice.sale_id == s.id).first()
    return {
        "id": s.id,
        "sale_code": s.sale_code,
        "customer_id": s.customer_id,
        "customer_name": cust.name if cust else "",
        "customer_phone": cust.phone if cust else None,
        "sale_date": s.sale_date,
        "season_id": s.season_id,
        "season_name": sea.name if sea else None,
        "cage_id": s.cage_id,
        "cage_number": cage.cage_number if cage else None,
        "pricing_method": s.pricing_method,
        "quantity": s.quantity,
        "cage_count": s.cage_count,
        "total_weight_kg": safe_round(s.total_weight_kg),
        "unit_price": safe_round(s.unit_price),
        "subtotal": safe_round(s.subtotal),
        "discount": safe_round(s.discount),
        "transport_charges": safe_round(s.transport_charges),
        "gst_amount": safe_round(s.gst_amount),
        "final_amount": safe_round(s.final_amount),
        "advance_received": safe_round(s.advance_received),
        "balance_amount": safe_round(s.balance_amount),
        "payment_status": s.payment_status,
        "payment_method": s.payment_method,
        "invoice_id": invoice.id if invoice else None,
        "invoice_number": invoice.invoice_number if invoice else None,
        "goat_ids": [it.goat_id for it in items if it.goat_id],
        "items": [
            {
                "id": it.id,
                "goat_id": it.goat_id,
                "description": it.description,
                "weight_kg": safe_round(it.weight_kg),
                "unit_price": safe_round(it.unit_price),
                "line_total": safe_round(it.line_total),
            }
            for it in items
        ],
        "notes": s.notes,
        "is_sample": s.is_sample,
        "created_at": s.created_at,
    }


@router.get("")
def list_sales(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    season_id: Optional[int] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Sale)
    if season_id:
        q = q.filter(Sale.season_id == season_id)
    if customer_id:
        q = q.filter(Sale.customer_id == customer_id)
    if payment_status:
        q = q.filter(Sale.payment_status == payment_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(Customer, Sale.customer_id == Customer.id).filter(
            (Sale.sale_code.ilike(like)) | (Customer.name.ilike(like)) | (Customer.phone.ilike(like))
        )
    q = q.order_by(Sale.sale_date.desc(), Sale.id.desc())
    paged = paginate_query(q, page=page, page_size=page_size)
    customers_map = {c.id: c for c in db.query(Customer).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    cages_map = {c.id: c for c in db.query(Cage).all()}
    paged["items"] = [_enrich_sale(db, s, customers_map, seasons_map, cages_map) for s in paged["items"]]
    return paged


@router.post("", status_code=201)
def create_sale(payload: SaleCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Resolve or create customer
    customer: Optional[Customer] = None
    if payload.customer_id:
        customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found.")
    elif payload.customer_name:
        cust_code = generate_next_code(db, Customer, Customer.customer_code, "CUST-", 4)
        customer = Customer(
            farm_id=user.farm_id,
            customer_code=cust_code,
            name=payload.customer_name.strip(),
            phone=payload.customer_phone,
            whatsapp_number=payload.customer_phone,
            address=payload.customer_address,
        )
        db.add(customer)
        db.flush()
    else:
        raise HTTPException(status_code=400, detail="Select a customer or provide customer_name.")

    unique_goat_ids = list(dict.fromkeys(payload.goat_ids))
    goats = db.query(Goat).filter(Goat.id.in_(unique_goat_ids)).all() if unique_goat_ids else []
    if len(goats) != len(unique_goat_ids):
        raise HTTPException(status_code=404, detail="One or more selected goats were not found.")

    # Prevent selling the same goat twice, deceased goats, or breeding females (not for sale)
    for g in goats:
        if g.sale_status == "Sold" or db.query(SaleItem).filter(SaleItem.goat_id == g.id).first():
            raise HTTPException(status_code=400, detail=f"{g.species} {g.goat_code} has already been sold and cannot be sold twice.")
        if g.death_status:
            raise HTTPException(status_code=400, detail=f"{g.species} {g.goat_code} is marked deceased and cannot be sold.")
        if not g.is_for_sale or g.sale_status == "Not for Sale" or (g.gender == "Female" and g.purpose == "Breeding"):
            raise HTTPException(
                status_code=400,
                detail=f"{g.species} {g.goat_code} is a breeding female (Not for Sale) and cannot be sold.",
            )

    total_weight_kg = round(sum(g.current_weight_kg for g in goats), 2)
    quantity = len(goats)

    # Backend calculation by pricing method (never calculated in frontend)
    if payload.pricing_method == "per_goat":
        if quantity == 0:
            raise HTTPException(status_code=400, detail="Select at least one goat for per-goat billing.")
        subtotal = round(quantity * payload.unit_price, 2)
    elif payload.pricing_method == "per_kg":
        if quantity == 0 or total_weight_kg <= 0:
            raise HTTPException(status_code=400, detail="Select goats with weight > 0 for per-kg billing.")
        subtotal = round(total_weight_kg * payload.unit_price, 2)
    elif payload.pricing_method == "per_cage":
        if payload.cage_count <= 0:
            raise HTTPException(status_code=400, detail="Provide cage_count > 0 for per-cage billing.")
        subtotal = round(payload.cage_count * payload.unit_price, 2)
    elif payload.pricing_method == "custom":
        if payload.custom_subtotal is None or payload.custom_subtotal <= 0:
            raise HTTPException(status_code=400, detail="Provide custom_subtotal > 0 for custom negotiated amount.")
        subtotal = round(payload.custom_subtotal, 2)
    else:
        raise HTTPException(status_code=400, detail="Unsupported pricing_method.")

    farm = db.query(Farm).filter(Farm.id == user.farm_id).first()
    taxable_amount = max(0.0, subtotal - payload.discount + payload.transport_charges)
    gst_rate = farm.gst_rate if (farm and farm.gst_enabled) else 0.0
    gst_amount = round(taxable_amount * gst_rate / 100.0, 2) if gst_rate > 0 else 0.0
    final_amount = round(taxable_amount + gst_amount, 2)
    advance = min(round(payload.advance_received, 2), final_amount)
    balance = round(max(0.0, final_amount - advance), 2)

    if balance <= 0:
        pay_status = "Paid"
    elif advance > 0:
        pay_status = "Partial"
    else:
        pay_status = "Pending"

    sale_code = generate_next_code(db, Sale, Sale.sale_code, "SAL-", 4)
    inferred_season_id = payload.season_id or (goats[0].season_id if goats else None)
    inferred_cage_id = payload.cage_id or (goats[0].current_cage_id if goats else None)

    sale = Sale(
        sale_code=sale_code,
        farm_id=user.farm_id,
        customer_id=customer.id,
        sale_date=payload.sale_date,
        season_id=inferred_season_id,
        cage_id=inferred_cage_id,
        pricing_method=payload.pricing_method,
        quantity=quantity,
        cage_count=payload.cage_count,
        total_weight_kg=total_weight_kg,
        unit_price=payload.unit_price,
        subtotal=subtotal,
        discount=payload.discount,
        transport_charges=payload.transport_charges,
        gst_amount=gst_amount,
        final_amount=final_amount,
        advance_received=advance,
        balance_amount=balance,
        payment_status=pay_status,
        payment_method=payload.payment_method,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(sale)
    db.flush()

    if goats:
        for g in goats:
            if payload.pricing_method == "per_goat":
                line_total = round(payload.unit_price, 2)
            elif payload.pricing_method == "per_kg":
                line_total = round(g.current_weight_kg * payload.unit_price, 2)
            else:
                line_total = round(subtotal / len(goats), 2)

            db.add(
                SaleItem(
                    sale_id=sale.id,
                    goat_id=g.id,
                    cage_id=g.current_cage_id,
                    description=f"{g.goat_code} ({g.breed}, {g.gender}, {g.current_weight_kg} kg)",
                    weight_kg=g.current_weight_kg,
                    unit_price=payload.unit_price,
                    line_total=line_total,
                )
            )
            # Update inventory automatically on confirmed sale
            g.sale_status = "Sold"
            for ca in db.query(CageAssignment).filter(CageAssignment.goat_id == g.id, CageAssignment.is_current.is_(True)).all():
                ca.is_current = False
                ca.released_date = payload.sale_date
    else:
        db.add(
            SaleItem(
                sale_id=sale.id,
                cage_id=payload.cage_id,
                description=f"Cage-based billing ({payload.cage_count} cage(s) x {payload.unit_price})",
                weight_kg=total_weight_kg,
                unit_price=payload.unit_price,
                line_total=subtotal,
            )
        )

    invoice = None
    if payload.generate_invoice:
        prefix = farm.invoice_prefix if farm else "INV"
        fy = get_financial_year(payload.sale_date, farm.financial_year_start_month if farm else 4)
        inv_num = generate_next_code(db, Invoice, Invoice.invoice_number, f"{prefix}/{fy}/", 4)
        invoice = Invoice(
            invoice_number=inv_num,
            financial_year=fy,
            invoice_type="sale_invoice",
            farm_id=user.farm_id,
            sale_id=sale.id,
            customer_id=customer.id,
            invoice_date=payload.sale_date,
            subtotal=subtotal,
            discount=payload.discount,
            additional_charges=payload.transport_charges,
            gst_rate=gst_rate,
            gst_amount=gst_amount,
            grand_total=final_amount,
            amount_paid=advance,
            balance_due=balance,
            payment_status=pay_status,
            notes=payload.notes,
            created_by=user.id,
        )
        db.add(invoice)
        db.flush()

    if advance > 0:
        pay_code = generate_next_code(db, Payment, Payment.payment_code, "REC-", 5)
        db.add(
            Payment(
                payment_code=pay_code,
                farm_id=user.farm_id,
                payment_type="customer_receipt",
                payment_date=payload.sale_date,
                amount=advance,
                payment_method=payload.payment_method,
                customer_id=customer.id,
                sale_id=sale.id,
                invoice_id=invoice.id if invoice else None,
                notes=f"Advance received on {sale_code}",
                recorded_by=user.id,
            )
        )

    log_audit(
        db,
        action="CREATE",
        entity_type="sale",
        entity_id=sale.id,
        user=user,
        details={"sale_code": sale_code, "final_amount": final_amount, "goats_sold": quantity},
    )
    db.commit()
    db.refresh(sale)
    customers_map = {c.id: c for c in db.query(Customer).all()}
    seasons_map = {s.id: s for s in db.query(Season).all()}
    cages_map = {c.id: c for c in db.query(Cage).all()}
    return _enrich_sale(db, sale, customers_map, seasons_map, cages_map)
