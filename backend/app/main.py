import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.endpoints import (
    auth,
    billing,
    breeding,
    cages,
    customers,
    dashboard,
    expenses,
    goats,
    lucy,
    medical,
    purchases,
    reminders_notifications,
    reports,
    sales,
    seasons,
    settings_backup,
    social_media,
    suppliers,
    users,
    weights,
)
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.entities import User
from app.services.bootstrap import bootstrap_defaults
from app.services.sample_data import seed_sample_data
from app.tasks.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Sample data is for brand-new installs only. A farm emptied by a factory reset
        # still has its users, and must stay empty after a restart.
        is_new_install = db.query(User).count() == 0
        bootstrap_defaults(db)
        if is_new_install:
            seed_sample_data(db)
    finally:
        db.close()

    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount uploads directory
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

# API v1 routers
api_prefix = settings.API_V1_STR
app.include_router(auth.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(lucy.router, prefix=api_prefix)
app.include_router(goats.router, prefix=api_prefix)
app.include_router(breeding.router, prefix=api_prefix)
app.include_router(purchases.router, prefix=api_prefix)
app.include_router(suppliers.router, prefix=api_prefix)
app.include_router(cages.router, prefix=api_prefix)
app.include_router(seasons.router, prefix=api_prefix)
app.include_router(weights.router, prefix=api_prefix)
app.include_router(medical.router, prefix=api_prefix)
app.include_router(expenses.router, prefix=api_prefix)
app.include_router(sales.router, prefix=api_prefix)
app.include_router(customers.router, prefix=api_prefix)
app.include_router(billing.router, prefix=api_prefix)
app.include_router(reminders_notifications.router, prefix=api_prefix)
app.include_router(social_media.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(users.router, prefix=api_prefix)
app.include_router(settings_backup.router, prefix=api_prefix)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": settings.PROJECT_NAME, "version": settings.VERSION}


# Serve production React build when present
if settings.FRONTEND_DIST_DIR.exists() and (settings.FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = settings.FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("uploads/") or full_path in ("docs", "redoc", "openapi.json"):
            return {"detail": "Not found"}
        candidate = settings.FRONTEND_DIST_DIR / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(settings.FRONTEND_DIST_DIR / "index.html")
