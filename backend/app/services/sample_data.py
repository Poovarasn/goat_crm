from datetime import date, timedelta
import random
from sqlalchemy.orm import Session

from app.models.entities import (
    Batch,
    BreedingRecord,
    Cage,
    CageAssignment,
    CageTransfer,
    Customer,
    EmailLog,
    Expense,
    Goat,
    Invoice,
    MedicalCategory,
    MedicalRecord,
    MedicalSchedule,
    Notification,
    Payment,
    Purchase,
    PurchaseItem,
    Reminder,
    Sale,
    SaleItem,
    Season,
    SocialPost,
    Supplier,
    WeightRecord,
)
from app.utils.codes import get_financial_year


def clear_sample_data(db: Session) -> dict[str, int]:
    """Delete all records marked is_sample=True in strict foreign-key dependency order."""
    sample_goat_ids = db.query(Goat.id).filter(Goat.is_sample.is_(True))
    sample_cage_ids = db.query(Cage.id).filter(Cage.is_sample.is_(True))
    sample_season_ids = db.query(Season.id).filter(Season.is_sample.is_(True))
    sample_customer_ids = db.query(Customer.id).filter(Customer.is_sample.is_(True))

    # Detach nullable foreign keys on non-sample rows that reference sample records
    db.query(SaleItem).filter(SaleItem.is_sample.is_(False), SaleItem.goat_id.in_(sample_goat_ids)).update(
        {SaleItem.goat_id: None}, synchronize_session=False
    )
    db.query(SaleItem).filter(SaleItem.is_sample.is_(False), SaleItem.cage_id.in_(sample_cage_ids)).update(
        {SaleItem.cage_id: None}, synchronize_session=False
    )
    db.query(Sale).filter(Sale.is_sample.is_(False), Sale.season_id.in_(sample_season_ids)).update(
        {Sale.season_id: None}, synchronize_session=False
    )
    db.query(Sale).filter(Sale.is_sample.is_(False), Sale.cage_id.in_(sample_cage_ids)).update(
        {Sale.cage_id: None}, synchronize_session=False
    )
    db.query(Purchase).filter(Purchase.is_sample.is_(False), Purchase.season_id.in_(sample_season_ids)).update(
        {Purchase.season_id: None}, synchronize_session=False
    )
    db.query(Invoice).filter(Invoice.is_sample.is_(False), Invoice.customer_id.in_(sample_customer_ids)).update(
        {Invoice.customer_id: None}, synchronize_session=False
    )
    db.query(Payment).filter(Payment.is_sample.is_(False), Payment.customer_id.in_(sample_customer_ids)).update(
        {Payment.customer_id: None}, synchronize_session=False
    )
    db.query(WeightRecord).filter(WeightRecord.is_sample.is_(False), WeightRecord.season_id.in_(sample_season_ids)).update(
        {WeightRecord.season_id: None}, synchronize_session=False
    )
    db.query(WeightRecord).filter(WeightRecord.is_sample.is_(False), WeightRecord.cage_id.in_(sample_cage_ids)).update(
        {WeightRecord.cage_id: None}, synchronize_session=False
    )
    db.query(Goat).filter(Goat.is_sample.is_(False), Goat.season_id.in_(sample_season_ids)).update(
        {Goat.season_id: None}, synchronize_session=False
    )
    db.query(Goat).filter(Goat.is_sample.is_(False), Goat.current_cage_id.in_(sample_cage_ids)).update(
        {Goat.current_cage_id: None}, synchronize_session=False
    )
    db.query(BreedingRecord).filter(BreedingRecord.sire_id.in_(sample_goat_ids)).update(
        {BreedingRecord.sire_id: None}, synchronize_session=False
    )
    db.query(BreedingRecord).filter(BreedingRecord.dam_id.in_(sample_goat_ids)).delete(synchronize_session=False)

    # Preserve sample customers/cages still referenced by non-NULL FKs on non-sample rows
    protected_customer_ids = [
        r[0] for r in db.query(Sale.customer_id).filter(Sale.is_sample.is_(False)).distinct().all() if r[0] is not None
    ]
    if protected_customer_ids:
        db.query(Customer).filter(Customer.is_sample.is_(True), Customer.id.in_(protected_customer_ids)).update(
            {Customer.is_sample: False}, synchronize_session=False
        )

    protected_cage_ids = [
        r[0]
        for r in db.query(CageAssignment.cage_id).filter(CageAssignment.is_sample.is_(False)).distinct().all()
        if r[0] is not None
    ]
    if protected_cage_ids:
        db.query(Cage).filter(Cage.is_sample.is_(True), Cage.id.in_(protected_cage_ids)).update(
            {Cage.is_sample: False}, synchronize_session=False
        )

    counts: dict[str, int] = {}
    ordered_models = [
        Notification,
        EmailLog,
        Reminder,
        Payment,
        Invoice,
        SaleItem,
        Sale,
        Expense,
        MedicalRecord,
        MedicalSchedule,
        WeightRecord,
        CageTransfer,
        CageAssignment,
        PurchaseItem,
        BreedingRecord,
        Goat,
        Purchase,
        Customer,
        Supplier,
        Batch,
        Cage,
        Season,
        SocialPost,
    ]
    for model in ordered_models:
        if hasattr(model, "is_sample"):
            deleted = db.query(model).filter(model.is_sample.is_(True)).delete(synchronize_session=False)
            counts[model.__tablename__] = deleted
    db.flush()
    return counts


def seed_sample_data(db: Session) -> dict[str, int]:
    """Seed 200 sample goats across 10 cages and 2 seasons (plus purchases, weights, health, sales, expenses)."""
    if db.query(Goat).filter(Goat.is_sample.is_(True)).count() > 0:
        return {"already_seeded": 1}

    rng = random.Random(2026)

    # 1. Two Seasons (Season 1 active/growing with 120 goats, Season 2 second batch with 80 goats)
    season1 = Season(
        farm_id=1,
        name="Season 1 - Winter 2026",
        code="SEA-S01",
        start_date=date(2026, 9, 1),
        expected_sale_date=date(2027, 2, 15),
        starting_avg_weight_kg=12.0,
        target_weight_kg=25.0,
        status="Growing",
        notes="Primary 2026-27 winter fattening season (Sample Data)",
        is_sample=True,
    )
    season2 = Season(
        farm_id=1,
        name="Season 2 - Late 2026",
        code="SEA-S02",
        start_date=date(2026, 11, 1),
        expected_sale_date=date(2027, 4, 30),
        starting_avg_weight_kg=11.5,
        target_weight_kg=26.0,
        status="Growing",
        notes="Second expansion batch (Sample Data)",
        is_sample=True,
    )
    db.add_all([season1, season2])
    db.flush()

    batch1 = Batch(
        farm_id=1,
        season_id=season1.id,
        name="Batch 1A - Boer & Osmanabadi",
        code="BAT-S01A",
        start_date=date(2026, 9, 1),
        target_weight_kg=25.0,
        expected_sale_date=date(2027, 2, 15),
        status="Active",
        is_sample=True,
    )
    batch2 = Batch(
        farm_id=1,
        season_id=season2.id,
        name="Batch 2A - Sirohi & Jamunapari",
        code="BAT-S02A",
        start_date=date(2026, 11, 1),
        target_weight_kg=26.0,
        expected_sale_date=date(2027, 4, 30),
        status="Active",
        is_sample=True,
    )
    db.add_all([batch1, batch2])
    db.flush()

    # 2. 10 Cages
    cages: list[Cage] = []
    for i in range(1, 11):
        shed = "Shed A" if i <= 5 else "Shed B"
        c = Cage(
            farm_id=1,
            cage_number=f"C-{i:02d}",
            name=f"Pen {i:02d}",
            shed_name=shed,
            max_capacity=25,
            status="Active",
            purchase_cost=18000.0,
            maintenance_notes="Sample ventilated raised-floor pen",
            is_sample=True,
        )
        db.add(c)
        cages.append(c)
    db.flush()

    # 3. Suppliers
    sup_a = Supplier(
        farm_id=1,
        supplier_code="SUP-S001",
        name="Supplier A - Sri Murugan Livestock",
        phone="+91-9842211001",
        address="Pollachi Market, Tamil Nadu",
        notes="Primary bulk kid goat supplier (Sample)",
        is_sample=True,
    )
    sup_b = Supplier(
        farm_id=1,
        supplier_code="SUP-S002",
        name="Supplier B - Deccan Goat Traders",
        phone="+91-9842211002",
        address="Salem Agri Mandi, Tamil Nadu",
        notes="Secondary breed supplier (Sample)",
        is_sample=True,
    )
    db.add_all([sup_a, sup_b])
    db.flush()

    # 4. Purchases (120 goats + 80 goats = 200 goats)
    pur1 = Purchase(
        farm_id=1,
        purchase_code="PUR-S001",
        purchase_date=date(2026, 9, 1),
        supplier_id=sup_a.id,
        season_id=season1.id,
        batch_id=batch1.id,
        goat_quantity=120,
        breed="Boer Cross",
        male_quantity=70,
        female_quantity=50,
        avg_weight_kg=12.0,
        total_weight_kg=1440.0,
        unit_price=5000.0,
        goat_purchase_amount=600000.0,
        transport_expense=12000.0,
        other_expense=3000.0,
        total_amount=615000.0,
        amount_paid=615000.0,
        payment_method="Bank Transfer",
        payment_status="Paid",
        notes="Sample Purchase 001 - Season 1",
        is_sample=True,
    )
    pur2 = Purchase(
        farm_id=1,
        purchase_code="PUR-S002",
        purchase_date=date(2026, 11, 1),
        supplier_id=sup_b.id,
        season_id=season2.id,
        batch_id=batch2.id,
        goat_quantity=80,
        breed="Sirohi",
        male_quantity=45,
        female_quantity=35,
        avg_weight_kg=11.5,
        total_weight_kg=920.0,
        unit_price=5200.0,
        goat_purchase_amount=416000.0,
        transport_expense=9000.0,
        other_expense=2000.0,
        total_amount=427000.0,
        amount_paid=350000.0,
        payment_method="UPI",
        payment_status="Partial",
        notes="Sample Purchase 002 - Season 2",
        is_sample=True,
    )
    db.add_all([pur1, pur2])
    db.flush()

    # Purchase bills
    db.add_all([
        Invoice(
            invoice_number="BILL/2026-27/S001",
            financial_year="2026-27",
            invoice_type="purchase_bill",
            farm_id=1,
            purchase_id=pur1.id,
            supplier_id=sup_a.id,
            invoice_date=pur1.purchase_date,
            subtotal=600000.0,
            additional_charges=15000.0,
            grand_total=615000.0,
            amount_paid=615000.0,
            balance_due=0.0,
            payment_status="Paid",
            is_sample=True,
        ),
        Invoice(
            invoice_number="BILL/2026-27/S002",
            financial_year="2026-27",
            invoice_type="purchase_bill",
            farm_id=1,
            purchase_id=pur2.id,
            supplier_id=sup_b.id,
            invoice_date=pur2.purchase_date,
            subtotal=416000.0,
            additional_charges=11000.0,
            grand_total=427000.0,
            amount_paid=350000.0,
            balance_due=77000.0,
            payment_status="Partial",
            is_sample=True,
        ),
    ])

    # 5. 200 Goats across 10 cages (20 goats per cage)
    breeds_s1 = ["Boer Cross", "Osmanabadi", "Tellicherry"]
    breeds_s2 = ["Sirohi", "Jamunapari", "Barbari"]
    goats: list[Goat] = []

    for idx in range(1, 201):
        is_s1 = idx <= 120
        season = season1 if is_s1 else season2
        batch = batch1 if is_s1 else batch2
        pur = pur1 if is_s1 else pur2
        sup = sup_a if is_s1 else sup_b
        cage = cages[(idx - 1) // 20]  # 20 goats per cage across 10 cages
        goat_code = f"SG{idx:04d}"
        breed = rng.choice(breeds_s1 if is_s1 else breeds_s2)
        gender = "Male" if (idx % 2 == 1) else "Female"

        init_w = round(rng.uniform(11.0, 13.5), 1)
        if is_s1:
            # Older batch: some ready for sale (>=25kg), some growing
            gain = round(rng.uniform(8.0, 14.5), 1) if idx > 15 else round(rng.uniform(13.0, 15.5), 1)
        else:
            gain = round(rng.uniform(2.5, 6.0), 1)
        cur_w = round(init_w + gain, 1)
        target_w = season.target_weight_kg
        ready = cur_w >= target_w

        # Mark 2 deceased and 4 under treatment for realistic dashboard KPIs
        deceased = idx in (119, 120)
        under_tx = idx in (45, 72, 135, 160)
        health = "Deceased" if deceased else ("Under Treatment" if under_tx else "Healthy")
        age_grp = "Mature" if cur_w >= 21.0 else "Kid"

        g = Goat(
            farm_id=1,
            goat_code=goat_code,
            qr_code_value=f"GOATFARM:{goat_code}",
            name=f"{breed} {goat_code}",
            breed=breed,
            gender=gender,
            age_group=age_grp,
            purchase_id=pur.id,
            supplier_id=sup.id,
            purchase_date=pur.purchase_date,
            initial_weight_kg=init_w,
            current_weight_kg=cur_w,
            target_weight_kg=target_w,
            purchase_price=pur.unit_price,
            estimated_value=round(cur_w * 430.0, 2),
            current_cage_id=cage.id,
            season_id=season.id,
            batch_id=batch.id,
            health_status=health,
            vaccination_status="Up to Date" if idx <= 150 else "Pending",
            deworming_status="Up to Date" if idx <= 170 else "Overdue",
            sale_status="Ready for Sale" if (ready and not deceased) else "Available",
            death_status=deceased,
            death_date=date(2026, 10, 18) if deceased else None,
            death_reason="Pneumonia" if deceased else None,
            notes="Sample goat record",
            is_sample=True,
        )
        db.add(g)
        goats.append(g)

    db.flush()

    # Purchase items, Cage assignments, and Weight history (2-3 measurements per goat)
    for g in goats:
        db.add(
            PurchaseItem(
                purchase_id=g.purchase_id,
                goat_id=g.id,
                goat_code=g.goat_code,
                breed=g.breed,
                gender=g.gender,
                weight_kg=g.initial_weight_kg,
                unit_price=g.purchase_price,
                is_sample=True,
            )
        )
        db.add(
            CageAssignment(
                goat_id=g.id,
                cage_id=g.current_cage_id,
                assigned_date=g.purchase_date,
                is_current=True,
                is_sample=True,
            )
        )

        mid_w = round((g.initial_weight_kg + g.current_weight_kg) / 2.0, 1)
        mid_date = g.purchase_date + timedelta(days=30)
        latest_date = date(2026, 12, 1)

        db.add(
            WeightRecord(
                goat_id=g.id,
                season_id=g.season_id,
                cage_id=g.current_cage_id,
                measurement_date=g.purchase_date,
                current_weight_kg=g.initial_weight_kg,
                previous_weight_kg=g.initial_weight_kg,
                weight_gained_kg=0.0,
                days_since_previous=0,
                average_daily_gain_kg=0.0,
                target_weight_kg=g.target_weight_kg,
                remaining_weight_kg=max(0.0, round(g.target_weight_kg - g.initial_weight_kg, 2)),
                is_sample=True,
            )
        )
        db.add(
            WeightRecord(
                goat_id=g.id,
                season_id=g.season_id,
                cage_id=g.current_cage_id,
                measurement_date=mid_date,
                current_weight_kg=mid_w,
                previous_weight_kg=g.initial_weight_kg,
                weight_gained_kg=round(mid_w - g.initial_weight_kg, 2),
                days_since_previous=30,
                average_daily_gain_kg=round((mid_w - g.initial_weight_kg) / 30.0, 4),
                target_weight_kg=g.target_weight_kg,
                remaining_weight_kg=max(0.0, round(g.target_weight_kg - mid_w, 2)),
                is_sample=True,
            )
        )
        days2 = max(1, (latest_date - mid_date).days)
        adg2 = round((g.current_weight_kg - mid_w) / days2, 4)
        rem = max(0.0, round(g.target_weight_kg - g.current_weight_kg, 2))
        eta = latest_date if rem == 0 else (latest_date + timedelta(days=min(365, int(rem / max(0.05, adg2)))))
        db.add(
            WeightRecord(
                goat_id=g.id,
                season_id=g.season_id,
                cage_id=g.current_cage_id,
                measurement_date=latest_date,
                current_weight_kg=g.current_weight_kg,
                previous_weight_kg=mid_w,
                weight_gained_kg=round(g.current_weight_kg - mid_w, 2),
                days_since_previous=days2,
                average_daily_gain_kg=adg2,
                target_weight_kg=g.target_weight_kg,
                remaining_weight_kg=rem,
                estimated_maturity_date=eta,
                is_sample=True,
            )
        )

    # 6. Medical Categories, Schedules, Records & Reminders
    cats = {c.code: c for c in db.query(MedicalCategory).all()}
    ppr_cat = cats.get("PPR")
    deworm_cat = cats.get("DEWORM")
    liver_cat = cats.get("LIVER_TONIC")
    tx_cat = cats.get("TREATMENT")

    if ppr_cat and deworm_cat and liver_cat:
        db.add_all([
            MedicalSchedule(
                farm_id=1,
                season_id=season1.id,
                category_id=ppr_cat.id,
                title="Season 1 PPR Immunization",
                medicine_name="Raksha PPR Vaccine",
                default_dosage="1 ml SC",
                interval_days=365,
                instructions="Administer subcutaneously to healthy goats >3 months.",
                reminder_days_before="[3,1,0]",
                is_sample=True,
            ),
            MedicalSchedule(
                farm_id=1,
                season_id=season1.id,
                category_id=deworm_cat.id,
                title="Quarterly Deworming Schedule",
                medicine_name="Albendazole 2.5%",
                default_dosage="7.5 mg/kg oral",
                interval_days=90,
                instructions="Fast goats for 4 hours before morning drench.",
                reminder_days_before="[3,1,0]",
                is_sample=True,
            ),
        ])

    # Sample medical records (completed + upcoming + overdue)
    for idx, g in enumerate(goats[:40], start=1):
        if ppr_cat:
            rec = MedicalRecord(
                record_code=f"MED-SP{idx:04d}",
                farm_id=1,
                goat_id=g.id,
                season_id=g.season_id,
                cage_id=g.current_cage_id,
                category_id=ppr_cat.id,
                medicine_name="Raksha PPR",
                medical_category_name=ppr_cat.name,
                administered_date=date(2026, 9, 15),
                next_due_date=date(2027, 9, 15),
                dosage="1 ml SC",
                cost=45.0,
                administered_by="Dr. Karthik (Vet)",
                status="Completed",
                is_sample=True,
            )
            db.add(rec)
        if deworm_cat and idx <= 15:
            due = date(2026, 12, 10) if idx <= 10 else date(2026, 11, 25)
            st = "Scheduled" if idx <= 10 else "Overdue"
            rec_d = MedicalRecord(
                record_code=f"MED-SD{idx:04d}",
                farm_id=1,
                goat_id=g.id,
                season_id=g.season_id,
                cage_id=g.current_cage_id,
                category_id=deworm_cat.id,
                medicine_name="Albendazole Oral",
                medical_category_name=deworm_cat.name,
                previous_date=date(2026, 9, 10),
                next_due_date=due,
                dosage="5 ml oral",
                cost=25.0,
                administered_by="Farm Vet",
                status=st,
                is_sample=True,
            )
            db.add(rec_d)

    if liver_cat:
        db.add(
            MedicalRecord(
                record_code="MED-SL0001",
                farm_id=1,
                goat_id=goats[0].id,
                season_id=season1.id,
                cage_id=cages[0].id,
                category_id=liver_cat.id,
                medicine_name="Brotone Liver Tonic",
                medical_category_name=liver_cat.name,
                administered_date=date(2026, 11, 15),
                next_due_date=date(2026, 12, 15),
                dosage="10 ml daily x 5 days",
                cost=350.0,
                administered_by="Farm Staff",
                status="Scheduled",
                is_sample=True,
            )
        )
    if tx_cat:
        for g in [goats[44], goats[71]]:
            db.add(
                MedicalRecord(
                    record_code=f"MED-ST{g.id:04d}",
                    farm_id=1,
                    goat_id=g.id,
                    season_id=g.season_id,
                    cage_id=g.current_cage_id,
                    category_id=tx_cat.id,
                    medicine_name="Oxytetracycline LA",
                    medical_category_name=tx_cat.name,
                    administered_date=date(2026, 12, 3),
                    next_due_date=date(2026, 12, 6),
                    dosage="2 ml IM",
                    cost=180.0,
                    administered_by="Dr. Karthik",
                    status="Pending Treatment",
                    is_sample=True,
                )
            )

    # 7. Operational Expenses (Feed, Vaccination, Deworming, Liver tonic, Labour, Electricity)
    sample_expenses = [
        ("EXP-S0001", date(2026, 9, 5), "Feed expenses", "Dry fodder & concentrates - September", 42000.0, season1.id, None),
        ("EXP-S0002", date(2026, 9, 15), "Vaccination expenses", "PPR Vaccine batch for Season 1", 9000.0, season1.id, None),
        ("EXP-S0003", date(2026, 9, 20), "Labour expenses", "Monthly farm attendant wages - Sep", 24000.0, season1.id, None),
        ("EXP-S0004", date(2026, 10, 5), "Feed expenses", "Green fodder & mineral mixture - Oct", 48000.0, season1.id, None),
        ("EXP-S0005", date(2026, 10, 12), "Deworming expenses", "Albendazole & Ivermectin stock", 3200.0, season1.id, None),
        ("EXP-S0006", date(2026, 10, 22), "Cage maintenance", "Shed A water drinker & floor repair", 4500.0, season1.id, cages[0].id),
        ("EXP-S0007", date(2026, 11, 5), "Feed expenses", "Concentrate pellets - Nov (S1 & S2)", 65000.0, season2.id, None),
        ("EXP-S0008", date(2026, 11, 15), "Liver tonic expenses", "Brotone & Liv52 bulk bottles", 2800.0, season2.id, None),
        ("EXP-S0009", date(2026, 11, 25), "Electricity", "Borewell & shed lighting bill", 3100.0, season2.id, None),
        ("EXP-S0010", date(2026, 12, 1), "Labour expenses", "Monthly farm attendant wages - Nov", 26000.0, season2.id, None),
    ]
    for code, edate, cat, desc, amt, sid, cid in sample_expenses:
        db.add(
            Expense(
                expense_code=code,
                farm_id=1,
                expense_date=edate,
                category=cat,
                description=desc,
                amount=amt,
                payment_method="UPI",
                season_id=sid,
                cage_id=cid,
                source_type="manual",
                is_sample=True,
            )
        )

    # 8. Customers & Sample Sales (sell 15 goats from goats[:15] so 185 remain live, plus 2 deceased = 183 live!)
    cust1 = Customer(
        farm_id=1,
        customer_code="CUST-S001",
        name="Royal Meat Mart",
        phone="+91-9843011223",
        whatsapp_number="+91-9843011223",
        address="Town Hall Road, Coimbatore",
        notes="Regular wholesale buyer (Sample)",
        is_sample=True,
    )
    cust2 = Customer(
        farm_id=1,
        customer_code="CUST-S002",
        name="Al-Barakah Livestock Traders",
        phone="+91-9843099887",
        whatsapp_number="+91-9843099887",
        address="Ukkadam Market, Coimbatore",
        notes="Festival & bulk buyer (Sample)",
        is_sample=True,
    )
    db.add_all([cust1, cust2])
    db.flush()

    sold_group_1 = goats[:10]
    sale1_total_w = round(sum(g.current_weight_kg for g in sold_group_1), 2)
    sale1_amt = round(len(sold_group_1) * 11500.0, 2)
    sale1 = Sale(
        sale_code="SAL-S001",
        farm_id=1,
        customer_id=cust1.id,
        sale_date=date(2026, 11, 20),
        season_id=season1.id,
        cage_id=cages[0].id,
        pricing_method="per_goat",
        quantity=len(sold_group_1),
        cage_count=0,
        total_weight_kg=sale1_total_w,
        unit_price=11500.0,
        subtotal=sale1_amt,
        discount=0.0,
        transport_charges=1500.0,
        gst_amount=0.0,
        final_amount=sale1_amt + 1500.0,
        advance_received=sale1_amt + 1500.0,
        balance_amount=0.0,
        payment_status="Paid",
        payment_method="Bank Transfer",
        notes="Sample sale 1 - 10 mature goats",
        is_sample=True,
    )
    db.add(sale1)
    db.flush()

    for g in sold_group_1:
        g.sale_status = "Sold"
        db.add(
            SaleItem(
                sale_id=sale1.id,
                goat_id=g.id,
                cage_id=g.current_cage_id,
                description=f"{g.goat_code} ({g.breed}, {g.current_weight_kg} kg)",
                weight_kg=g.current_weight_kg,
                unit_price=11500.0,
                line_total=11500.0,
                is_sample=True,
            )
        )

    sold_group_2 = goats[10:15]
    sale2_w = round(sum(g.current_weight_kg for g in sold_group_2), 2)
    sale2_sub = round(sale2_w * 460.0, 2)
    sale2 = Sale(
        sale_code="SAL-S002",
        farm_id=1,
        customer_id=cust2.id,
        sale_date=date(2026, 12, 2),
        season_id=season1.id,
        cage_id=cages[0].id,
        pricing_method="per_kg",
        quantity=len(sold_group_2),
        cage_count=0,
        total_weight_kg=sale2_w,
        unit_price=460.0,
        subtotal=sale2_sub,
        discount=1000.0,
        transport_charges=0.0,
        gst_amount=0.0,
        final_amount=sale2_sub - 1000.0,
        advance_received=35000.0,
        balance_amount=round((sale2_sub - 1000.0) - 35000.0, 2),
        payment_status="Partial",
        payment_method="UPI",
        notes="Sample sale 2 - per kg billing with partial payment",
        is_sample=True,
    )
    db.add(sale2)
    db.flush()

    for g in sold_group_2:
        g.sale_status = "Sold"
        db.add(
            SaleItem(
                sale_id=sale2.id,
                goat_id=g.id,
                cage_id=g.current_cage_id,
                description=f"{g.goat_code} ({g.breed}, {g.current_weight_kg} kg)",
                weight_kg=g.current_weight_kg,
                unit_price=460.0,
                line_total=round(g.current_weight_kg * 460.0, 2),
                is_sample=True,
            )
        )

    db.add_all([
        Invoice(
            invoice_number="INV/2026-27/S001",
            financial_year=get_financial_year(sale1.sale_date),
            invoice_type="sale_invoice",
            farm_id=1,
            sale_id=sale1.id,
            customer_id=cust1.id,
            invoice_date=sale1.sale_date,
            subtotal=sale1.subtotal,
            additional_charges=sale1.transport_charges,
            grand_total=sale1.final_amount,
            amount_paid=sale1.advance_received,
            balance_due=sale1.balance_amount,
            payment_status=sale1.payment_status,
            is_sample=True,
        ),
        Invoice(
            invoice_number="INV/2026-27/S002",
            financial_year=get_financial_year(sale2.sale_date),
            invoice_type="sale_invoice",
            farm_id=1,
            sale_id=sale2.id,
            customer_id=cust2.id,
            invoice_date=sale2.sale_date,
            due_date=date(2026, 12, 12),
            subtotal=sale2.subtotal,
            discount=sale2.discount,
            grand_total=sale2.final_amount,
            amount_paid=sale2.advance_received,
            balance_due=sale2.balance_amount,
            payment_status=sale2.payment_status,
            is_sample=True,
        ),
    ])

    db.add_all([
        Reminder(
            farm_id=1,
            title="Deworming due: Pen 01 (Season 1)",
            reminder_type="deworming",
            due_date=date(2026, 12, 10),
            remind_on_date=date(2026, 12, 7),
            offset_days=3,
            status="Pending",
            send_email=True,
            message="Scheduled Albendazole deworming for Season 1 goats on 10 Dec 2026.",
            is_sample=True,
        ),
        Reminder(
            farm_id=1,
            title="Payment follow-up: INV/2026-27/S002",
            reminder_type="payment",
            due_date=date(2026, 12, 12),
            remind_on_date=date(2026, 12, 10),
            offset_days=2,
            status="Pending",
            send_email=True,
            message=f"Pending balance Rs. {sale2.balance_amount:,.2f} from Al-Barakah Livestock Traders.",
            is_sample=True,
        ),
    ])

    db.commit()
    return {"goats": len(goats), "cages": len(cages), "seasons": 2, "purchases": 2, "sales": 2}
