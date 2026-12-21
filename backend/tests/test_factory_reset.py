import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.api.v1.endpoints import settings_backup
from app.core import database
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.entities import ApplicationSetting, AuditLog, Farm, Goat, User
from app.services import factory_reset as reset_service
from app.services.bootstrap import bootstrap_defaults
from app.services.sample_data import seed_sample_data

URL = "/api/v1/backup/factory-reset"


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Everything here uses temporary folders and never contacts the real WhatsApp bridge."""
    for name in ("DATA_DIR", "BACKUP_DIR", "UPLOAD_DIR"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(settings, name, tmp_path / name)
    for sub in ("goats", "qrcodes"):
        (settings.UPLOAD_DIR / sub).mkdir()
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{(settings.DATA_DIR / 'goat_farm.db').as_posix()}")
    logouts = []
    monkeypatch.setattr(settings_backup, "_logout_whatsapp", lambda: logouts.append(1) or True)

    engine = database._build_engine()
    Base.metadata.create_all(engine)
    make_session = database.sessionmaker(autoflush=False, bind=engine)
    with make_session() as db:
        bootstrap_defaults(db)
        seed_sample_data(db)
        db.query(Farm).update({"name": "My Real Farm", "gstin": "GST123"})
        db.query(ApplicationSetting).filter_by(key="price_per_kg_goat_kid").update({"value": "999"})
        db.commit()
    (settings.UPLOAD_DIR / "goats" / "photo.jpg").write_bytes(b"photo")

    def override():
        with make_session() as db:
            yield db

    app.dependency_overrides[get_db] = override
    client = TestClient(app)  # no lifespan: startup would open the real database
    client.make_session, client.logouts = make_session, logouts
    yield client
    app.dependency_overrides.clear()
    engine.dispose()


def _login(client, username="admin", password="Admin@123"):
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _goats(client):
    with client.make_session() as db:
        return db.query(Goat).count()


def test_only_admin_with_confirmation_can_reset(env):
    assert env.post(URL, json={"confirmation": "RESET"}).status_code in (401, 403)
    staff = _login(env, "staff", "Staff@123")
    assert env.post(URL, headers=staff, json={"confirmation": "RESET"}).status_code == 403
    assert env.post(URL, headers=_login(env), json={"confirmation": "reset"}).status_code == 400
    assert _goats(env) == 200
    assert env.logouts == []


def test_reset_erases_everything_but_users_and_can_be_restored(env):
    admin = _login(env)
    with env.make_session() as db:
        users_before = db.execute(select(User.__table__)).all()

    res = env.post(URL, headers=admin, json={"confirmation": "RESET"})
    assert res.status_code == 200, res.text
    assert env.logouts == [1]

    defaults_only = {"users", "farms", "medical_categories", "application_settings", "social_accounts", "audit_logs"}
    with env.make_session() as db:
        for table in Base.metadata.sorted_tables:
            if table.name not in defaults_only:
                assert db.execute(select(func.count()).select_from(table)).scalar_one() == 0, table.name
        assert db.execute(select(User.__table__)).all() == users_before
        farm = db.query(Farm).one()
        assert (farm.name, farm.gstin) == ("Green Valley Goat Farm", None)
        assert db.query(ApplicationSetting).filter_by(key="price_per_kg_goat_kid").one().value == "550"
        assert [a.action for a in db.query(AuditLog)] == ["FACTORY_RESET"]
        assert db.execute(text("PRAGMA foreign_key_check")).all() == []
    assert [p for p in settings.UPLOAD_DIR.rglob("*") if p.is_file()] == []
    assert (settings.UPLOAD_DIR / "goats").is_dir()

    # The same login still works, and the backup brings back both data and files.
    backup = res.json()["backup_file"]
    listed = env.get("/api/v1/backup/list", headers=admin).json()
    assert [(b["file_name"], b["backup_type"]) for b in listed] == [(backup, "factory_reset")]
    assert env.post(f"/api/v1/backup/restore/{backup}", headers=admin).status_code == 200
    assert _goats(env) == 200
    assert (settings.UPLOAD_DIR / "goats" / "photo.jpg").read_bytes() == b"photo"


@pytest.mark.parametrize("step", ["create_sqlite_backup", "_verify_db_backup", "_backup_uploads", "bootstrap_defaults"])
def test_nothing_is_deleted_if_any_step_fails(env, monkeypatch, step):
    def fail(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(reset_service, step, fail)
    res = env.post(URL, headers=_login(env), json={"confirmation": "RESET"})
    assert res.status_code == 500
    assert _goats(env) == 200
    assert (settings.UPLOAD_DIR / "goats" / "photo.jpg").exists()
    assert env.logouts == []


def test_restart_after_reset_does_not_add_sample_data(env, monkeypatch):
    import app.main as main

    env.post(URL, headers=_login(env), json={"confirmation": "RESET"})
    monkeypatch.setattr(main, "SessionLocal", env.make_session)
    monkeypatch.setattr(main, "engine", env.make_session.kw["bind"])
    monkeypatch.setattr(main, "start_scheduler", lambda: None)
    with TestClient(app):
        pass
    assert _goats(env) == 0
