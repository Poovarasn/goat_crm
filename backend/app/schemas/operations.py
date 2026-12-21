from datetime import date, datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


# --- Suppliers ---
class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class SupplierOut(BaseModel):
    id: int
    supplier_code: str
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    is_sample: bool
    total_purchases: int = 0
    total_purchase_value: float = 0.0
    total_paid: float = 0.0
    pending_payments: float = 0.0
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Purchases ---
class PurchaseCreate(BaseModel):
    purchase_date: date
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    supplier_phone: Optional[str] = None
    supplier_address: Optional[str] = None
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    cage_id: Optional[int] = None
    override_capacity: bool = False
    goat_quantity: int = Field(..., ge=1, le=5000)
    species: str = Field(default="Goat", pattern="^(Goat|Sheep)$")
    breed: str = Field(..., min_length=1, max_length=100)
    male_quantity: int = Field(default=0, ge=0)
    female_quantity: int = Field(default=0, ge=0)
    avg_weight_kg: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)
    target_weight_kg: float = Field(default=25.0, gt=0)
    age_group: str = Field(default="Kid", pattern="^(Kid|Mature)$")
    discount_percent: float = Field(default=0.0, ge=0, le=100)
    discount: float = Field(default=0.0, ge=0)
    transport_expense: float = Field(default=0.0, ge=0)
    other_expense: float = Field(default=0.0, ge=0)
    amount_paid: float = Field(default=0.0, ge=0)
    payment_method: str = Field(default="Cash")
    payment_status: Optional[str] = None
    auto_generate_goats: bool = True
    goat_id_prefix: str = Field(default="G", max_length=10)
    notes: Optional[str] = None


class PurchaseOut(BaseModel):
    id: int
    purchase_code: str
    purchase_date: date
    supplier_id: int
    supplier_name: str = ""
    supplier_phone: Optional[str] = None
    season_id: Optional[int] = None
    season_name: Optional[str] = None
    batch_id: Optional[int] = None
    goat_quantity: int
    species: str = "Goat"
    breed: str
    male_quantity: int
    female_quantity: int
    avg_weight_kg: float
    total_weight_kg: float
    unit_price: float
    goat_purchase_amount: float
    discount_percent: float = 0.0
    discount: float = 0.0
    transport_expense: float
    other_expense: float
    total_amount: float
    amount_paid: float
    pending_amount: float = 0.0
    payment_method: str
    payment_status: str
    invoice_attachment_id: Optional[int] = None
    notes: Optional[str] = None
    is_sample: bool
    generated_goat_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Goats ---
class GoatCreate(BaseModel):
    goat_code: Optional[str] = None
    name: Optional[str] = None
    species: str = Field(default="Goat", pattern="^(Goat|Sheep)$")
    breed: str = Field(..., min_length=1, max_length=100)
    gender: str = Field(..., pattern="^(Male|Female)$")
    purpose: Optional[str] = Field(default=None, pattern="^(Breeding|Sale)$")
    is_for_sale: Optional[bool] = None
    age_group: str = Field(default="Kid", pattern="^(Kid|Mature)$")
    date_of_birth: Optional[date] = None
    purchase_date: Optional[date] = None
    supplier_id: Optional[int] = None
    parent_sire_id: Optional[int] = None
    parent_dam_id: Optional[int] = None
    initial_weight_kg: float = Field(default=10.0, ge=0)
    current_weight_kg: Optional[float] = Field(default=None, ge=0)
    target_weight_kg: float = Field(default=25.0, gt=0)
    purchase_price: float = Field(default=0.0, ge=0)
    estimated_value: Optional[float] = Field(default=None, ge=0)
    current_cage_id: Optional[int] = None
    override_capacity: bool = False
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    health_status: str = Field(default="Healthy")
    notes: Optional[str] = None


class GoatUpdate(BaseModel):
    name: Optional[str] = None
    species: Optional[str] = Field(default=None, pattern="^(Goat|Sheep)$")
    breed: Optional[str] = None
    gender: Optional[str] = Field(default=None, pattern="^(Male|Female)$")
    purpose: Optional[str] = Field(default=None, pattern="^(Breeding|Sale)$")
    is_for_sale: Optional[bool] = None
    age_group: Optional[str] = Field(default=None, pattern="^(Kid|Mature)$")
    date_of_birth: Optional[date] = None
    target_weight_kg: Optional[float] = Field(default=None, gt=0)
    estimated_value: Optional[float] = Field(default=None, ge=0)
    current_cage_id: Optional[int] = None
    override_capacity: bool = False
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    health_status: Optional[str] = None
    vaccination_status: Optional[str] = None
    deworming_status: Optional[str] = None
    sale_status: Optional[str] = None
    death_status: Optional[bool] = None
    death_date: Optional[date] = None
    death_reason: Optional[str] = None
    notes: Optional[str] = None


class GoatBulkCreateRequest(BaseModel):
    goats: List[GoatCreate] = Field(..., min_length=1, max_length=1000)


class GoatOut(BaseModel):
    id: int
    goat_code: str
    qr_code_value: str
    qr_image_path: Optional[str] = None
    name: Optional[str] = None
    species: str = "Goat"
    breed: str
    gender: str
    purpose: str = "Sale"
    is_for_sale: bool = True
    age_group: str
    date_of_birth: Optional[date] = None
    parent_sire_id: Optional[int] = None
    parent_dam_id: Optional[int] = None
    purchase_id: Optional[int] = None
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    purchase_date: Optional[date] = None
    initial_weight_kg: float
    current_weight_kg: float
    target_weight_kg: float
    purchase_price: float
    estimated_value: float
    current_cage_id: Optional[int] = None
    cage_number: Optional[str] = None
    cage_name: Optional[str] = None
    season_id: Optional[int] = None
    season_name: Optional[str] = None
    batch_id: Optional[int] = None
    health_status: str
    vaccination_status: str
    deworming_status: str
    sale_status: str
    death_status: bool
    death_date: Optional[date] = None
    death_reason: Optional[str] = None
    primary_photo_path: Optional[str] = None
    notes: Optional[str] = None
    is_sample: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Weight Records ---
class WeightRecordCreate(BaseModel):
    goat_id: int
    measurement_date: date
    current_weight_kg: float = Field(..., gt=0, le=300)
    target_weight_kg: Optional[float] = Field(default=None, gt=0)
    notes: Optional[str] = None


class BulkWeightItem(BaseModel):
    goat_id: int
    current_weight_kg: float = Field(..., gt=0, le=300)
    notes: Optional[str] = None


class BulkWeightCreate(BaseModel):
    measurement_date: date
    items: List[BulkWeightItem] = Field(..., min_length=1, max_length=1000)


class WeightRecordOut(BaseModel):
    id: int
    goat_id: int
    goat_code: str = ""
    goat_name: Optional[str] = None
    season_id: Optional[int] = None
    cage_id: Optional[int] = None
    measurement_date: date
    current_weight_kg: float
    previous_weight_kg: float
    weight_gained_kg: float
    days_since_previous: int
    average_daily_gain_kg: float
    monthly_weight_gain_kg: float = 0.0
    target_weight_kg: float
    remaining_weight_kg: float
    estimated_maturity_date: Optional[date] = None
    notes: Optional[str] = None
    is_sample: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Medical & Vaccination ---
class MedicalCategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: Optional[str] = None
    description: Optional[str] = None


class MedicalScheduleCreate(BaseModel):
    category_id: int
    season_id: Optional[int] = None
    cage_id: Optional[int] = None
    goat_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=160)
    medicine_name: str = Field(..., min_length=2, max_length=150)
    default_dosage: Optional[str] = None
    interval_days: Optional[int] = Field(default=None, ge=1, le=3650)
    instructions: Optional[str] = None
    reminder_days_before: List[int] = Field(default=[3, 1, 0])


class MedicalRecordCreate(BaseModel):
    goat_id: Optional[int] = None
    goat_ids: Optional[List[int]] = None
    cage_id: Optional[int] = None
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    schedule_id: Optional[int] = None
    category_id: int
    medicine_name: str = Field(..., min_length=2, max_length=150)
    previous_date: Optional[date] = None
    administered_date: Optional[date] = None
    next_due_date: Optional[date] = None
    dosage: Optional[str] = None
    vet_instructions: Optional[str] = None
    batch_number: Optional[str] = None
    expiry_date: Optional[date] = None
    cost: float = Field(default=0.0, ge=0)
    administered_by: Optional[str] = None
    status: str = Field(default="Scheduled")
    notes: Optional[str] = None
    reminder_days_before: Optional[List[int]] = None


class MedicalRecordUpdate(BaseModel):
    administered_date: Optional[date] = None
    next_due_date: Optional[date] = None
    dosage: Optional[str] = None
    vet_instructions: Optional[str] = None
    batch_number: Optional[str] = None
    expiry_date: Optional[date] = None
    cost: Optional[float] = Field(default=None, ge=0)
    administered_by: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


# --- Expenses ---
class ExpenseCreate(BaseModel):
    expense_date: date
    category: str = Field(..., min_length=2, max_length=80)
    description: str = Field(..., min_length=2, max_length=255)
    amount: float = Field(..., gt=0)
    payment_method: str = Field(default="Cash")
    recipient_name: Optional[str] = None
    supplier_id: Optional[int] = None
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    cage_id: Optional[int] = None
    goat_id: Optional[int] = None
    notes: Optional[str] = None


class ExpenseUpdate(BaseModel):
    expense_date: Optional[date] = None
    category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[float] = Field(default=None, gt=0)
    payment_method: Optional[str] = None
    recipient_name: Optional[str] = None
    season_id: Optional[int] = None
    batch_id: Optional[int] = None
    cage_id: Optional[int] = None
    goat_id: Optional[int] = None
    notes: Optional[str] = None


# --- Customers ---
class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


# --- Sales & Payments ---
class SaleCreate(BaseModel):
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_address: Optional[str] = None
    sale_date: date
    season_id: Optional[int] = None
    cage_id: Optional[int] = None
    pricing_method: str = Field(..., pattern="^(per_goat|per_kg|per_cage|custom)$")
    goat_ids: List[int] = Field(default=[])
    cage_count: int = Field(default=0, ge=0)
    unit_price: float = Field(default=0.0, ge=0)
    custom_subtotal: Optional[float] = Field(default=None, ge=0)
    discount: float = Field(default=0.0, ge=0)
    transport_charges: float = Field(default=0.0, ge=0)
    advance_received: float = Field(default=0.0, ge=0)
    payment_method: str = Field(default="Cash")
    notes: Optional[str] = None
    generate_invoice: bool = True


class PaymentCreate(BaseModel):
    payment_type: str = Field(..., pattern="^(customer_receipt|supplier_payment|expense_payment)$")
    payment_date: date
    amount: float = Field(..., gt=0)
    payment_method: str = Field(default="Cash")
    reference_number: Optional[str] = None
    customer_id: Optional[int] = None
    supplier_id: Optional[int] = None
    sale_id: Optional[int] = None
    purchase_id: Optional[int] = None
    invoice_id: Optional[int] = None
    notes: Optional[str] = None


# --- Social Media ---
class SocialPostCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    caption: str = Field(..., min_length=1)
    description: Optional[str] = None
    hashtags: Optional[str] = None
    media_paths: List[str] = Field(default=[])
    post_facebook: bool = False
    post_instagram: bool = False
    share_whatsapp: bool = False
    whatsapp_recipient_phone: Optional[str] = None
    publish_now: bool = True
    scheduled_at: Optional[datetime] = None


class FactoryResetRequest(BaseModel):
    confirmation: str


class SettingUpdateItem(BaseModel):
    key: str
    value: Optional[str] = None
    is_secret: bool = False
    category: Optional[str] = None


# --- Breeding & Kidding/Lambing Monitoring ---
class BreedingRecordCreate(BaseModel):
    dam_id: int
    sire_id: Optional[int] = None
    mating_date: Optional[date] = None
    expected_due_date: Optional[date] = None
    actual_delivery_date: Optional[date] = None
    status: str = Field(default="Bred / Pregnant", pattern="^(Planned|Bred / Pregnant|Delivered|Aborted / Failed)$")
    male_kids_count: int = Field(default=0, ge=0, le=20)
    female_kids_count: int = Field(default=0, ge=0, le=20)
    stillborn_count: int = Field(default=0, ge=0, le=20)
    auto_register_kids: bool = True
    kid_initial_weight_kg: float = Field(default=2.5, ge=0, le=30)
    kid_target_weight_kg: float = Field(default=25.0, gt=0, le=200)
    notes: Optional[str] = None


class BreedingDeliveryUpdate(BaseModel):
    actual_delivery_date: date
    status: str = Field(default="Delivered", pattern="^(Delivered|Aborted / Failed)$")
    male_kids_count: int = Field(default=0, ge=0, le=20)
    female_kids_count: int = Field(default=0, ge=0, le=20)
    stillborn_count: int = Field(default=0, ge=0, le=20)
    auto_register_kids: bool = True
    kid_initial_weight_kg: float = Field(default=2.5, ge=0, le=30)
    kid_target_weight_kg: float = Field(default=25.0, gt=0, le=200)
    notes: Optional[str] = None


class BreedingRecordOut(BaseModel):
    id: int
    breeding_code: str
    dam_id: int
    dam_code: str = ""
    dam_name: Optional[str] = None
    sire_id: Optional[int] = None
    sire_code: Optional[str] = None
    sire_name: Optional[str] = None
    species: str
    mating_date: Optional[date] = None
    expected_due_date: Optional[date] = None
    actual_delivery_date: Optional[date] = None
    status: str
    kids_born_count: int
    male_kids_count: int
    female_kids_count: int
    stillborn_count: int
    notes: Optional[str] = None
    is_sample: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}
