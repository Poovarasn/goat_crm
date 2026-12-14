from datetime import date, datetime, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# 1. farms
class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="Green Valley Goat Farm")
    owner_name: Mapped[Optional[str]] = mapped_column(String(150))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(150))
    address: Mapped[Optional[str]] = mapped_column(Text)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))
    logo_path: Mapped[Optional[str]] = mapped_column(String(500))
    gst_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gstin: Mapped[Optional[str]] = mapped_column(String(30))
    gst_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    default_currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    currency_symbol: Mapped[str] = mapped_column(String(10), default="₹", nullable=False)
    financial_year_start_month: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    invoice_prefix: Mapped[str] = mapped_column(String(20), default="INV", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 2. users
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    password_hash: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # 'admin' | 'user'
    google_id: Mapped[Optional[str]] = mapped_column(String(120), unique=True)
    google_email: Mapped[Optional[str]] = mapped_column(String(150))
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 3. seasons
class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_sale_date: Mapped[Optional[date]] = mapped_column(Date)
    starting_avg_weight_kg: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    target_weight_kg: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Growing", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 4. batches
class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    target_weight_kg: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    expected_sale_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 5. cages
class Cage(Base):
    __tablename__ = "cages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    cage_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    shed_name: Mapped[Optional[str]] = mapped_column(String(120), default="Main Shed")
    max_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)
    purchase_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    maintenance_notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 6. suppliers
class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    supplier_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(150))
    address: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 7. attachments
class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[Optional[str]] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(50), index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    uploaded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 8. purchases
class Purchase(Base):
    __tablename__ = "purchases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    purchase_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    batch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("batches.id"), index=True)
    goat_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    species: Mapped[str] = mapped_column(String(20), default="Goat", nullable=False)  # 'Goat' | 'Sheep'
    breed: Mapped[str] = mapped_column(String(100), nullable=False)
    male_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    female_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    goat_purchase_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transport_expense: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    other_expense: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    amount_paid: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), default="Cash", nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="Paid", nullable=False)
    invoice_attachment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("attachments.id"))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 9. goats
class Goat(Base):
    __tablename__ = "goats"
    __table_args__ = (
        Index("ix_goats_season_sale_status", "season_id", "sale_status"),
        Index("ix_goats_cage_health", "current_cage_id", "health_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    goat_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    qr_code_value: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    qr_image_path: Mapped[Optional[str]] = mapped_column(String(500))
    name: Mapped[Optional[str]] = mapped_column(String(120))
    species: Mapped[str] = mapped_column(String(20), default="Goat", nullable=False, index=True)  # 'Goat' | 'Sheep'
    breed: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(15), nullable=False, index=True)  # 'Male' | 'Female'
    purpose: Mapped[str] = mapped_column(String(30), default="Sale", nullable=False, index=True)  # 'Breeding' | 'Sale'
    is_for_sale: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    age_group: Mapped[str] = mapped_column(String(20), default="Kid", nullable=False)  # 'Kid' | 'Mature'
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date)
    purchase_id: Mapped[Optional[int]] = mapped_column(ForeignKey("purchases.id"), index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id"), index=True)
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    initial_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    target_weight_kg: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    purchase_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    batch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("batches.id"), index=True)
    parent_sire_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id"))
    parent_dam_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id"))
    health_status: Mapped[str] = mapped_column(String(30), default="Healthy", nullable=False, index=True)
    vaccination_status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False)
    deworming_status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False)
    sale_status: Mapped[str] = mapped_column(String(30), default="Available", nullable=False, index=True)
    death_status: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    death_date: Mapped[Optional[date]] = mapped_column(Date)
    death_reason: Mapped[Optional[str]] = mapped_column(Text)
    primary_photo_path: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 10. purchase_items
class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id", ondelete="CASCADE"), nullable=False, index=True)
    goat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id", ondelete="SET NULL"), index=True)
    goat_code: Mapped[str] = mapped_column(String(40), nullable=False)
    species: Mapped[str] = mapped_column(String(20), default="Goat", nullable=False)
    breed: Mapped[str] = mapped_column(String(100), nullable=False)
    gender: Mapped[str] = mapped_column(String(15), nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


# 11. goat_photos
class GoatPhoto(Base):
    __tablename__ = "goat_photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    goat_id: Mapped[int] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(String(200))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


# 12. cage_assignments
class CageAssignment(Base):
    __tablename__ = "cage_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    goat_id: Mapped[int] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), nullable=False, index=True)
    cage_id: Mapped[int] = mapped_column(ForeignKey("cages.id"), nullable=False, index=True)
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False)
    released_date: Mapped[Optional[date]] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    assigned_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    override_capacity: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


# 13. cage_transfers
class CageTransfer(Base):
    __tablename__ = "cage_transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    goat_id: Mapped[int] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), nullable=False, index=True)
    from_cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"))
    to_cage_id: Mapped[int] = mapped_column(ForeignKey("cages.id"), nullable=False)
    transfer_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255))
    transferred_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    override_capacity: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 14. weight_records
class WeightRecord(Base):
    __tablename__ = "weight_records"
    __table_args__ = (Index("ix_weight_goat_date", "goat_id", "measurement_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    goat_id: Mapped[int] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), nullable=False, index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    measurement_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    current_weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    previous_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    weight_gained_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    days_since_previous: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    average_daily_gain_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    target_weight_kg: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    remaining_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_maturity_date: Mapped[Optional[date]] = mapped_column(Date)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 15. medical_categories
class MedicalCategory(Base):
    __tablename__ = "medical_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 16. medical_schedules
class MedicalSchedule(Base):
    __tablename__ = "medical_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    goat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("medical_categories.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    medicine_name: Mapped[str] = mapped_column(String(150), nullable=False)
    default_dosage: Mapped[Optional[str]] = mapped_column(String(120))
    interval_days: Mapped[Optional[int]] = mapped_column(Integer)
    instructions: Mapped[Optional[str]] = mapped_column(Text)
    reminder_days_before: Mapped[str] = mapped_column(String(60), default="[3,1,0]", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 17. medical_records
class MedicalRecord(Base):
    __tablename__ = "medical_records"
    __table_args__ = (Index("ix_medical_due_status", "next_due_date", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    goat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    batch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("batches.id"), index=True)
    schedule_id: Mapped[Optional[int]] = mapped_column(ForeignKey("medical_schedules.id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("medical_categories.id"), nullable=False, index=True)
    medicine_name: Mapped[str] = mapped_column(String(150), nullable=False)
    medical_category_name: Mapped[str] = mapped_column(String(120), nullable=False)
    previous_date: Mapped[Optional[date]] = mapped_column(Date)
    administered_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    next_due_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    dosage: Mapped[Optional[str]] = mapped_column(String(120))
    vet_instructions: Mapped[Optional[str]] = mapped_column(Text)
    batch_number: Mapped[Optional[str]] = mapped_column(String(80))
    expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    administered_by: Mapped[Optional[str]] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(30), default="Scheduled", nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 18. expenses
class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expenses_date_category", "expense_date", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    expense_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), default="Cash", nullable=False)
    recipient_name: Mapped[Optional[str]] = mapped_column(String(150))
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id"), index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    batch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("batches.id"), index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    goat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id"), index=True)
    attachment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("attachments.id"))
    source_type: Mapped[str] = mapped_column(String(30), default="manual", nullable=False, index=True)
    source_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 19. customers
class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    customer_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), index=True)
    whatsapp_number: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(150))
    address: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 20. sales
class Sale(Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sale_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    sale_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seasons.id"), index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    pricing_method: Mapped[str] = mapped_column(String(30), default="per_goat", nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    subtotal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transport_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    gst_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    final_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    advance_received: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    balance_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    payment_method: Mapped[str] = mapped_column(String(40), default="Cash", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 21. sale_items
class SaleItem(Base):
    __tablename__ = "sale_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True)
    goat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id"), unique=True, index=True)
    cage_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cages.id"), index=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    line_total: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


# 22. invoices
class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    financial_year: Mapped[str] = mapped_column(String(20), nullable=False)
    invoice_type: Mapped[str] = mapped_column(String(30), default="sale_invoice", nullable=False)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    sale_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sales.id"), index=True)
    purchase_id: Mapped[Optional[int]] = mapped_column(ForeignKey("purchases.id"), index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("customers.id"), index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id"), index=True)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    subtotal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    additional_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    gst_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    gst_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    grand_total: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    amount_paid: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    balance_due: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False)
    pdf_path: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 23. payments
class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    payment_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), default="Cash", nullable=False)
    reference_number: Mapped[Optional[str]] = mapped_column(String(100))
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("customers.id"), index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id"), index=True)
    sale_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sales.id"), index=True)
    purchase_id: Mapped[Optional[int]] = mapped_column(ForeignKey("purchases.id"), index=True)
    invoice_id: Mapped[Optional[int]] = mapped_column(ForeignKey("invoices.id"), index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 24. reminders
class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    reminder_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(40))
    entity_id: Mapped[Optional[int]] = mapped_column(Integer)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    remind_on_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    offset_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    send_email: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 25. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), index=True)
    reminder_id: Mapped[Optional[int]] = mapped_column(ForeignKey("reminders.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="system", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)
    link_path: Mapped[Optional[str]] = mapped_column(String(200))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


# 26. social_accounts
class SocialAccount(Base):
    __tablename__ = "social_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)  # 'facebook'|'instagram'|'whatsapp'|'google'
    account_name: Mapped[Optional[str]] = mapped_column(String(150))
    account_identifier: Mapped[Optional[str]] = mapped_column(String(150))
    page_id: Mapped[Optional[str]] = mapped_column(String(150))
    ig_user_id: Mapped[Optional[str]] = mapped_column(String(150))
    phone_number_id: Mapped[Optional[str]] = mapped_column(String(150))
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(Text)
    encrypted_refresh_token: Mapped[Optional[str]] = mapped_column(Text)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    scopes: Mapped[Optional[str]] = mapped_column(Text)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    connected_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 27. social_posts
class SocialPost(Base):
    __tablename__ = "social_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    caption: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    hashtags: Mapped[Optional[str]] = mapped_column(Text)
    media_paths: Mapped[Optional[str]] = mapped_column(Text)  # JSON list
    post_facebook: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    post_instagram: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    share_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Draft", nullable=False, index=True)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    facebook_post_id: Mapped[Optional[str]] = mapped_column(String(120))
    instagram_media_id: Mapped[Optional[str]] = mapped_column(String(120))
    whatsapp_message_id: Mapped[Optional[str]] = mapped_column(String(120))
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 28. email_logs
class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    recipient_email: Mapped[str] = mapped_column(String(150), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body_preview: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), default="reminder", nullable=False)
    reminder_id: Mapped[Optional[int]] = mapped_column(ForeignKey("reminders.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="Sent", nullable=False)
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(150))
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


# 29. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), index=True)
    username: Mapped[Optional[str]] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer)
    details: Mapped[Optional[str]] = mapped_column(Text)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)


# 30. application_settings
class ApplicationSetting(Base):
    __tablename__ = "application_settings"
    __table_args__ = (UniqueConstraint("key", name="uq_application_settings_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    value: Mapped[Optional[str]] = mapped_column(Text)
    encrypted_value: Mapped[Optional[str]] = mapped_column(Text)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255))
    updated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 31. breeding_records
class BreedingRecord(Base):
    __tablename__ = "breeding_records"
    __table_args__ = (
        Index("ix_breeding_dam_status", "dam_id", "status"),
        Index("ix_breeding_delivery_date", "actual_delivery_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), nullable=False, default=1)
    breeding_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    dam_id: Mapped[int] = mapped_column(ForeignKey("goats.id", ondelete="CASCADE"), nullable=False, index=True)
    sire_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goats.id", ondelete="SET NULL"), index=True)
    species: Mapped[str] = mapped_column(String(20), default="Goat", nullable=False)
    mating_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    expected_due_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    actual_delivery_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="Bred / Pregnant", nullable=False, index=True)
    kids_born_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    male_kids_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    female_kids_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stillborn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 32. lucy_conversations
class LucyConversation(Base):
    __tablename__ = "lucy_conversations"
    __table_args__ = (Index("ix_lucy_conv_user_last", "user_id", "last_message_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[Optional[str]] = mapped_column(String(191))
    chat_type: Mapped[str] = mapped_column(String(30), default="question", nullable=False)
    pinned_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# 33. lucy_messages
class LucyMessage(Base):
    __tablename__ = "lucy_messages"
    __table_args__ = (Index("ix_lucy_msg_conv_created", "conversation_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("lucy_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # 'user' | 'lucy'
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta_json: Mapped[Optional[str]] = mapped_column(Text)  # JSON: metrics, rows, followups, links
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
