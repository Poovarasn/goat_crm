from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.entities import ApplicationSetting, Farm, MedicalCategory, SocialAccount, User


DEFAULT_MEDICAL_CATEGORIES = [
    ("PPR vaccination", "PPR", "Peste des Petits Ruminants (PPR) immunization"),
    ("Deworming", "DEWORM", "Internal/external parasite deworming protocol"),
    ("Liver tonic", "LIVER_TONIC", "Hepatic support and appetite tonic"),
    ("General vaccination", "GENERAL_VAX", "General flock vaccination"),
    ("Enterotoxaemia vaccination", "ET_VAX", "Enterotoxaemia (ET) clostridial vaccination"),
    ("Foot-and-mouth disease vaccination", "FMD_VAX", "FMD biannual/seasonal vaccination"),
    ("Other vaccinations", "OTHER_VAX", "Custom or regional vaccinations"),
    ("Vitamin supplements", "VITAMINS", "Mineral and vitamin supplementation"),
    ("Medical treatments", "TREATMENT", "Acute illness or wound treatment"),
    ("Veterinary consultations", "VET_CONSULT", "Veterinary visit and clinical checkup"),
]

DEFAULT_SETTINGS = [
    ("reminder_offsets_days", "[3, 1, 0]", "notifications", "Days before due date to send reminders"),
    ("reminder_recipients", "", "notifications", "Comma-separated email recipients for reminders"),
    ("daily_digest_enabled", "false", "notifications", "Send daily farm summary email"),
    ("weekly_report_enabled", "false", "notifications", "Send weekly financial report email"),
    ("monthly_report_enabled", "false", "notifications", "Send monthly business report email"),
    ("auto_backup_enabled", "true", "backup", "Enable automatic local SQLite database backup"),
    ("auto_backup_interval_hours", "24", "backup", "Hours between automatic database backups"),
    ("auto_backup_retain_count", "30", "backup", "Maximum automatic backups to keep"),
    ("google_client_id", "", "google", "Google OAuth 2.0 Client ID"),
    ("google_redirect_uri", "http://localhost:8000/api/v1/auth/google/callback", "google", "Google OAuth Redirect URI"),
    ("meta_app_id", "", "social", "Meta Graph API App ID"),
    ("meta_redirect_uri", "http://localhost:8000/api/v1/social-media/meta/callback", "social", "Meta OAuth Redirect URI"),
    ("whatsapp_business_account_id", "", "whatsapp", "WhatsApp Business Account ID"),
    ("whatsapp_phone_number_id", "", "whatsapp", "WhatsApp Cloud API Phone Number ID"),
    ("whatsapp_default_country_code", "91", "whatsapp", "Default country code for click-to-chat fallback"),
    ("price_per_kg_goat_kid", "550", "pricing", "Default sale price per kg (INR) for Goat Kid"),
    ("price_per_kg_goat_mature", "500", "pricing", "Default sale price per kg (INR) for Goat Mature"),
    ("price_per_kg_sheep_kid", "520", "pricing", "Default sale price per kg (INR) for Sheep Kid"),
    ("price_per_kg_sheep_mature", "480", "pricing", "Default sale price per kg (INR) for Sheep Mature"),
    ("price_per_animal_goat_kid", "9000", "pricing", "Default sale price per animal (INR) for Goat Kid"),
    ("price_per_animal_goat_mature", "12000", "pricing", "Default sale price per animal (INR) for Goat Mature"),
    ("price_per_animal_sheep_kid", "8500", "pricing", "Default sale price per animal (INR) for Sheep Kid"),
    ("price_per_animal_sheep_mature", "11500", "pricing", "Default sale price per animal (INR) for Sheep Mature"),
]


def bootstrap_defaults(db: Session) -> None:
    farm = db.query(Farm).filter(Farm.id == 1).first()
    if not farm:
        farm = Farm(
            id=1,
            name="Green Valley Goat Farm",
            owner_name="Farm Administrator",
            phone="+91-9876543210",
            email="admin@goatfarm.local",
            address="Plot 12, Rural Agri Zone",
            city="Coimbatore",
            state="Tamil Nadu",
            gst_enabled=False,
            gst_rate=0.0,
            default_currency="INR",
            currency_symbol="₹",
            financial_year_start_month=4,
            invoice_prefix="INV",
        )
        db.add(farm)
        db.flush()

    if db.query(User).count() == 0:
        db.add(
            User(
                farm_id=farm.id,
                username="admin",
                email="admin@goatfarm.local",
                full_name="Farm Administrator",
                phone="+91-9876543210",
                password_hash=hash_password("Admin@123"),
                role="admin",
                is_active=True,
            )
        )
        db.add(
            User(
                farm_id=farm.id,
                username="staff",
                email="staff@goatfarm.local",
                full_name="Farm Operations Staff",
                phone="+91-9876500001",
                password_hash=hash_password("Staff@123"),
                role="user",
                is_active=True,
            )
        )

    for name, code, desc in DEFAULT_MEDICAL_CATEGORIES:
        if not db.query(MedicalCategory).filter(MedicalCategory.code == code).first():
            db.add(MedicalCategory(name=name, code=code, description=desc, is_default=True, is_active=True))

    for key, val, cat, desc in DEFAULT_SETTINGS:
        if not db.query(ApplicationSetting).filter(ApplicationSetting.key == key).first():
            db.add(ApplicationSetting(key=key, value=val, is_secret=False, category=cat, description=desc))

    for platform in ("facebook", "instagram", "whatsapp", "google"):
        if not db.query(SocialAccount).filter(SocialAccount.platform == platform).first():
            db.add(SocialAccount(platform=platform, is_connected=False))

    db.commit()
