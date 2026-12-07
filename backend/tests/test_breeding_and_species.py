import tempfile
from datetime import date, timedelta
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
        db_path = Path(tmpdir) / "test_breeding.db"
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


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@123"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_goat_and_sheep_breeding_cycle_and_sales_rules(client: TestClient):
    h = _auth_headers(client)

    # 1. Register a Female Goat (defaults to Breeding, Not for Sale) and Male Goat (Sale)
    fem_goat = client.post(
        "/api/v1/goats",
        headers=h,
        json={
            "species": "Goat",
            "breed": "Boer",
            "gender": "Female",
            "age_group": "Mature",
            "initial_weight_kg": 32.0,
            "target_weight_kg": 35.0,
        },
    )
    assert fem_goat.status_code == 201, fem_goat.text
    fg = fem_goat.json()
    assert fg["species"] == "Goat"
    assert fg["purpose"] == "Breeding"
    assert fg["is_for_sale"] is False
    assert fg["sale_status"] == "Not for Sale"

    male_goat = client.post(
        "/api/v1/goats",
        headers=h,
        json={
            "species": "Goat",
            "breed": "Boer",
            "gender": "Male",
            "age_group": "Mature",
            "initial_weight_kg": 40.0,
            "target_weight_kg": 35.0,
        },
    )
    assert male_goat.status_code == 201, male_goat.text
    mg = male_goat.json()
    assert mg["is_for_sale"] is True
    assert mg["sale_status"] == "Ready for Sale"

    # Also register a Female Sheep
    fem_sheep = client.post(
        "/api/v1/goats",
        headers=h,
        json={
            "species": "Sheep",
            "breed": "Dorper",
            "gender": "Female",
            "age_group": "Mature",
            "initial_weight_kg": 30.0,
            "target_weight_kg": 35.0,
        },
    )
    assert fem_sheep.status_code == 201, fem_sheep.text
    assert fem_sheep.json()["species"] == "Sheep"
    assert fem_sheep.json()["is_for_sale"] is False

    # 2. Attempting to sell the breeding female must be rejected (400)
    bad_sale = client.post(
        "/api/v1/sales",
        headers=h,
        json={
            "customer_name": "Test Buyer",
            "sale_date": date.today().isoformat(),
            "pricing_method": "per_goat",
            "goat_ids": [fg["id"]],
            "unit_price": 12000,
        },
    )
    assert bad_sale.status_code == 400
    assert "Not for Sale" in bad_sale.json()["detail"]

    # 3. Record Mating / Pregnancy for Female Goat
    mating_date = date.today() - timedelta(days=140)
    mating_res = client.post(
        "/api/v1/breeding/records",
        headers=h,
        json={
            "dam_id": fg["id"],
            "sire_id": mg["id"],
            "mating_date": mating_date.isoformat(),
            "status": "Bred / Pregnant",
        },
    )
    assert mating_res.status_code == 201, mating_res.text
    rec = mating_res.json()["record"]
    assert rec["expected_due_date"] == (mating_date + timedelta(days=150)).isoformat()

    # Check monitor shows Due Soon (10 days left <= 15)
    mon = client.get("/api/v1/breeding/monitor?species=Goat", headers=h)
    assert mon.status_code == 200
    mon_fg = next(x for x in mon.json()["females"] if x["goat_id"] == fg["id"])
    assert mon_fg["monitoring_status"] == "Due Soon"
    assert mon_fg["deliveries_this_year"] == 0

    # 4. Record Delivery (1 Male kid + 1 Female kid), auto-register kids
    del_date = date.today() - timedelta(days=190) if date.today().month > 6 else date.today()
    del_res = client.put(
        f"/api/v1/breeding/records/{rec['id']}/deliver",
        headers=h,
        json={
            "actual_delivery_date": date.today().isoformat(),
            "status": "Delivered",
            "male_kids_count": 1,
            "female_kids_count": 1,
            "stillborn_count": 0,
            "auto_register_kids": True,
            "kid_initial_weight_kg": 3.0,
            "kid_target_weight_kg": 25.0,
        },
    )
    assert del_res.status_code == 200, del_res.text
    kid_codes = del_res.json()["created_kid_codes"]
    assert len(kid_codes) == 2

    # Check newborn kids: Male is for sale, Female is Breeding (Not for Sale)
    all_goats = client.get("/api/v1/goats?page_size=50", headers=h).json()["items"]
    male_kid = next(g for g in all_goats if g["goat_code"] in kid_codes and g["gender"] == "Male")
    female_kid = next(g for g in all_goats if g["goat_code"] in kid_codes and g["gender"] == "Female")
    assert male_kid["is_for_sale"] is True
    assert male_kid["parent_dam_id"] == fg["id"]
    assert female_kid["is_for_sale"] is False
    assert female_kid["sale_status"] == "Not for Sale"

    # Selling newborn male kid succeeds; selling newborn female kid fails
    ok_sale = client.post(
        "/api/v1/sales",
        headers=h,
        json={
            "customer_name": "Kid Buyer",
            "sale_date": date.today().isoformat(),
            "pricing_method": "per_goat",
            "goat_ids": [male_kid["id"]],
            "unit_price": 8000,
        },
    )
    assert ok_sale.status_code == 201, ok_sale.text

    blocked_kid_sale = client.post(
        "/api/v1/sales",
        headers=h,
        json={
            "customer_name": "Kid Buyer",
            "sale_date": date.today().isoformat(),
            "pricing_method": "per_goat",
            "goat_ids": [female_kid["id"]],
            "unit_price": 8000,
        },
    )
    assert blocked_kid_sale.status_code == 400

    # 5. Record second delivery in the same calendar year -> 2/2 Target Met
    second_del = client.post(
        "/api/v1/breeding/records",
        headers=h,
        json={
            "dam_id": fg["id"],
            "sire_id": mg["id"],
            "actual_delivery_date": date.today().isoformat(),
            "status": "Delivered",
            "male_kids_count": 1,
            "female_kids_count": 0,
            "auto_register_kids": True,
        },
    )
    assert second_del.status_code == 201, second_del.text

    mon2 = client.get("/api/v1/breeding/monitor?species=Goat", headers=h).json()
    mon_fg2 = next(x for x in mon2["females"] if x["goat_id"] == fg["id"])
    assert mon_fg2["deliveries_this_year"] == 2
    assert mon_fg2["monitoring_status"] == "Target Met (2/2)"
    assert mon_fg2["total_male_kids"] == 2
    assert mon_fg2["total_female_kids"] == 1
