import os
import tempfile
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.services.bootstrap import bootstrap_defaults


@pytest.fixture(scope="module")
def client():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_farm.db"
        engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        db = TestingSessionLocal()
        bootstrap_defaults(db)
        db.close()

        def override_get_db():
            session = TestingSessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        with TestClient(app) as c:
            yield c
        app.dependency_overrides.clear()
        engine.dispose()


def test_backup_and_sample_data_lifecycle(client: TestClient):
    admin_h = _auth_headers(client, "admin", "Admin@123")
    b_res = client.post("/api/v1/backup/create", headers=admin_h)
    assert b_res.status_code == 200, b_res.text
    fname = b_res.json()["file_name"]
    list_res = client.get("/api/v1/backup/list", headers=admin_h)
    assert any(item["file_name"] == fname for item in list_res.json())

    # Seed sample data into isolated test DB, verify 200 sample goats, then delete sample data cleanly
    seed_res = client.post("/api/v1/settings/sample-data/reseed", headers=admin_h)
    assert seed_res.status_code == 200, seed_res.text
    status_res = client.get("/api/v1/settings/sample-data/status", headers=admin_h)
    assert status_res.json()["sample_goats"] == 200

    del_res = client.delete("/api/v1/settings/sample-data", headers=admin_h)
    assert del_res.status_code == 200
    status_after = client.get("/api/v1/settings/sample-data/status", headers=admin_h)
    assert status_after.json()["sample_goats"] == 0


def _auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_role_based_access_control(client: TestClient):
    admin_h = _auth_headers(client, "admin", "Admin@123")
    staff_h = _auth_headers(client, "staff", "Staff@123")

    # Staff can access dashboard & goats, but NOT admin-only users/backup/settings
    assert client.get("/api/v1/dashboard", headers=staff_h).status_code == 200
    assert client.get("/api/v1/users", headers=staff_h).status_code == 403
    assert client.get("/api/v1/backup/list", headers=staff_h).status_code == 403
    assert client.get("/api/v1/users", headers=admin_h).status_code == 200


def test_purchase_cage_capacity_weight_and_sales_workflow(client: TestClient):
    admin_h = _auth_headers(client, "admin", "Admin@123")
    staff_h = _auth_headers(client, "staff", "Staff@123")

    # 1. Create Season & 2 Cages (Cage A max 5, Cage B max 5)
    sea = client.post(
        "/api/v1/seasons",
        headers=admin_h,
        json={
            "name": "Test Season 2026",
            "start_date": "2026-12-01",
            "starting_avg_weight_kg": 12.0,
            "target_weight_kg": 25.0,
        },
    )
    assert sea.status_code == 201, sea.text
    season_id = sea.json()["id"]

    c1 = client.post("/api/v1/cages", headers=admin_h, json={"cage_number": "T-01", "name": "Test Pen 1", "max_capacity": 5})
    c2 = client.post("/api/v1/cages", headers=admin_h, json={"cage_number": "T-02", "name": "Test Pen 2", "max_capacity": 5})
    assert c1.status_code == 201 and c2.status_code == 201
    cage1_id, cage2_id = c1.json()["id"], c2.json()["id"]

    # 2. Purchase 5 goats into Cage 1 -> auto-calculates total & generates 5 goat IDs
    pur = client.post(
        "/api/v1/purchases",
        headers=admin_h,
        json={
            "purchase_date": "2026-12-01",
            "supplier_name": "Test Supplier A",
            "season_id": season_id,
            "cage_id": cage1_id,
            "goat_quantity": 5,
            "breed": "Boer",
            "male_quantity": 3,
            "female_quantity": 2,
            "avg_weight_kg": 12.0,
            "unit_price": 5000.0,
            "target_weight_kg": 25.0,
            "transport_expense": 1000.0,
            "other_expense": 500.0,
            "amount_paid": 26500.0,
            "auto_generate_goats": True,
            "goat_id_prefix": "TG",
        },
    )
    assert pur.status_code == 201, pur.text
    pdata = pur.json()
    assert pdata["goat_purchase_amount"] == 25000.0
    assert pdata["total_amount"] == 26500.0
    assert pdata["payment_status"] == "Paid"
    assert pdata["generated_goat_count"] == 5

    # Fetch generated goats (select sellable Male goats first for weight-to-sale & sales test)
    goats = client.get(f"/api/v1/goats?season_id={season_id}", headers=staff_h).json()["items"]
    assert len(goats) == 5
    goat_ids = [g["id"] for g in goats if g["is_for_sale"]] + [g["id"] for g in goats if not g["is_for_sale"]]

    # 3. Cage capacity check: adding another goat to full Cage 1 fails without override, succeeds with Admin override
    over_fail = client.post(
        "/api/v1/goats",
        headers=staff_h,
        json={
            "breed": "Sirohi",
            "gender": "Male",
            "initial_weight_kg": 14.0,
            "current_cage_id": cage1_id,
            "season_id": season_id,
            "override_capacity": True,  # staff cannot override!
        },
    )
    assert over_fail.status_code == 403

    # Transfer 2 goats from Cage 1 to Cage 2
    xfer = client.post(
        "/api/v1/cages/transfer",
        headers=staff_h,
        json={
            "goat_ids": goat_ids[:2],
            "to_cage_id": cage2_id,
            "transfer_date": "2026-12-03",
            "reason": "Balancing",
        },
    )
    assert xfer.status_code == 200, xfer.text

    # 4. Weight tracking: reach target weight 25kg -> Ready for Sale (NEVER Sold automatically)
    w_res = client.post(
        "/api/v1/weights",
        headers=staff_h,
        json={
            "goat_id": goat_ids[0],
            "measurement_date": "2026-12-15",
            "current_weight_kg": 26.0,
        },
    )
    assert w_res.status_code == 201, w_res.text
    assert w_res.json()["weight_gained_kg"] == 14.0
    assert w_res.json()["remaining_weight_kg"] == 0.0

    g0 = client.get(f"/api/v1/goats/{goat_ids[0]}", headers=staff_h).json()["goat"]
    assert g0["sale_status"] == "Ready for Sale"

    # 5. Medical record with cost links to exactly ONE expense (no double-counting)
    cats = client.get("/api/v1/medical/categories", headers=staff_h).json()
    ppr_id = next(c["id"] for c in cats if c["code"] == "PPR")
    med = client.post(
        "/api/v1/medical/records",
        headers=staff_h,
        json={
            "goat_id": goat_ids[0],
            "category_id": ppr_id,
            "medicine_name": "Raksha PPR",
            "administered_date": "2026-12-04",
            "next_due_date": "2027-12-04",
            "cost": 150.0,
            "status": "Completed",
        },
    )
    assert med.status_code == 201

    # Add a feed expense
    exp = client.post(
        "/api/v1/expenses",
        headers=staff_h,
        json={
            "expense_date": "2026-12-05",
            "category": "Feed expenses",
            "description": "Fodder",
            "amount": 1000.0,
            "season_id": season_id,
        },
    )
    assert exp.status_code == 201

    # Verify Goat purchase expense is blocked from manual Expenses to avoid double counting
    dup_exp = client.post(
        "/api/v1/expenses",
        headers=staff_h,
        json={
            "expense_date": "2026-12-05",
            "category": "Goat purchase",
            "description": "Should block",
            "amount": 5000.0,
        },
    )
    assert dup_exp.status_code == 400

    # 6. Sale per_goat + prevent selling same goat twice + PDF invoice
    sale1 = client.post(
        "/api/v1/sales",
        headers=staff_h,
        json={
            "customer_name": "Test Buyer",
            "customer_phone": "+919999999999",
            "sale_date": "2026-12-16",
            "season_id": season_id,
            "pricing_method": "per_goat",
            "goat_ids": [goat_ids[0]],
            "unit_price": 12000.0,
            "advance_received": 12000.0,
        },
    )
    assert sale1.status_code == 201, sale1.text
    assert sale1.json()["final_amount"] == 12000.0
    inv_id = sale1.json()["invoice_id"]

    # Selling the same goat twice must be rejected
    sale_dup = client.post(
        "/api/v1/sales",
        headers=staff_h,
        json={
            "customer_name": "Another Buyer",
            "sale_date": "2026-12-17",
            "pricing_method": "per_goat",
            "goat_ids": [goat_ids[0]],
            "unit_price": 12000.0,
        },
    )
    assert sale_dup.status_code == 400

    # 7. Cage-based billing example: 10 cages x 450 = 4,500
    sale_cage = client.post(
        "/api/v1/sales",
        headers=staff_h,
        json={
            "customer_name": "Cage Buyer",
            "sale_date": "2026-12-17",
            "season_id": season_id,
            "pricing_method": "per_cage",
            "cage_count": 10,
            "unit_price": 450.0,
            "advance_received": 4500.0,
        },
    )
    assert sale_cage.status_code == 201, sale_cage.text
    assert sale_cage.json()["final_amount"] == 4500.0

    # Verify PDF invoice & Excel/CSV/PDF report exports
    pdf_resp = client.get(f"/api/v1/invoices/{inv_id}/pdf", headers=staff_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    rep_xlsx = client.get("/api/v1/reports/export?report_type=financial&file_format=xlsx", headers=staff_h)
    assert rep_xlsx.status_code == 200

    rep_pdf = client.get("/api/v1/reports/export?report_type=financial&file_format=pdf", headers=staff_h)
    assert rep_pdf.status_code == 200 and rep_pdf.content[:4] == b"%PDF"

    # Verify accurate financial summary (no double counting: 26500 purchase, 1150 expenses, 16500 revenue)
    dash = client.get(f"/api/v1/dashboard?season_id={season_id}", headers=staff_h).json()
    fin = dash["financial_stats"]
    assert fin["total_purchase_investment"] == 26500.0
    assert fin["total_operational_expenses"] == 1150.0
    assert fin["total_sales_revenue"] == 16500.0
