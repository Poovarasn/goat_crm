import json
import secrets
from pathlib import Path
from typing import List
from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
BACKUP_DIR = ROOT_DIR / "backups"
UPLOAD_DIR = ROOT_DIR / "uploads"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


def _ensure_dirs_and_secrets() -> tuple[str, str]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / "goats").mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / "attachments").mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / "social").mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / "logo").mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / "qrcodes").mkdir(parents=True, exist_ok=True)

    secret_file = DATA_DIR / ".secrets.json"
    if secret_file.exists():
        try:
            data = json.loads(secret_file.read_text(encoding="utf-8"))
            if data.get("secret_key") and data.get("encryption_key"):
                return data["secret_key"], data["encryption_key"]
        except Exception:
            pass

    secret_key = secrets.token_urlsafe(48)
    encryption_key = Fernet.generate_key().decode("utf-8")
    secret_file.write_text(
        json.dumps({"secret_key": secret_key, "encryption_key": encryption_key}, indent=2),
        encoding="utf-8",
    )
    return secret_key, encryption_key


_DEFAULT_SECRET_KEY, _DEFAULT_ENCRYPTION_KEY = _ensure_dirs_and_secrets()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "Goat Farm CRM & ERP"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'goat_farm.db').as_posix()}"
    SECRET_KEY: str = _DEFAULT_SECRET_KEY
    ENCRYPTION_KEY: str = _DEFAULT_ENCRYPTION_KEY
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    ALGORITHM: str = "HS256"

    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"

    DATA_DIR: Path = DATA_DIR
    BACKUP_DIR: Path = BACKUP_DIR
    UPLOAD_DIR: Path = UPLOAD_DIR
    FRONTEND_DIST_DIR: Path = FRONTEND_DIST_DIR


settings = Settings()
