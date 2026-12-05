from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class FarmOut(BaseModel):
    id: int
    name: str
    owner_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    logo_path: Optional[str] = None
    gst_enabled: bool
    gstin: Optional[str] = None
    gst_rate: float
    default_currency: str
    currency_symbol: str
    financial_year_start_month: int
    invoice_prefix: str

    model_config = {"from_attributes": True}


class FarmUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    owner_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    gst_enabled: Optional[bool] = None
    gstin: Optional[str] = None
    gst_rate: Optional[float] = Field(default=None, ge=0, le=100)
    financial_year_start_month: Optional[int] = Field(default=None, ge=1, le=12)
    invoice_prefix: Optional[str] = Field(default=None, min_length=1, max_length=20)


class SeasonCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: Optional[str] = None
    start_date: date
    expected_sale_date: Optional[date] = None
    starting_avg_weight_kg: float = Field(default=12.0, ge=0)
    target_weight_kg: float = Field(default=25.0, gt=0)
    status: str = Field(default="Growing")
    notes: Optional[str] = None


class SeasonUpdate(BaseModel):
    name: Optional[str] = None
    start_date: Optional[date] = None
    expected_sale_date: Optional[date] = None
    starting_avg_weight_kg: Optional[float] = Field(default=None, ge=0)
    target_weight_kg: Optional[float] = Field(default=None, gt=0)
    status: Optional[str] = None
    notes: Optional[str] = None


class SeasonOut(BaseModel):
    id: int
    farm_id: int
    name: str
    code: str
    start_date: date
    expected_sale_date: Optional[date] = None
    starting_avg_weight_kg: float
    target_weight_kg: float
    status: str
    notes: Optional[str] = None
    is_sample: bool
    goat_count: int = 0
    live_count: int = 0
    sold_count: int = 0
    ready_count: int = 0
    avg_current_weight_kg: float = 0.0
    total_purchase_investment: float = 0.0
    total_expenses: float = 0.0
    total_sales_revenue: float = 0.0
    net_profit: float = 0.0
    created_at: datetime

    model_config = {"from_attributes": True}


class BatchCreate(BaseModel):
    season_id: int
    name: str = Field(..., min_length=2, max_length=150)
    code: Optional[str] = None
    start_date: date
    target_weight_kg: float = Field(default=25.0, gt=0)
    expected_sale_date: Optional[date] = None
    status: str = Field(default="Active")
    notes: Optional[str] = None


class BatchUpdate(BaseModel):
    season_id: Optional[int] = None
    name: Optional[str] = None
    start_date: Optional[date] = None
    target_weight_kg: Optional[float] = Field(default=None, gt=0)
    expected_sale_date: Optional[date] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class BatchOut(BaseModel):
    id: int
    season_id: int
    season_name: Optional[str] = None
    name: str
    code: str
    start_date: date
    target_weight_kg: float
    expected_sale_date: Optional[date] = None
    status: str
    notes: Optional[str] = None
    is_sample: bool
    goat_count: int = 0

    model_config = {"from_attributes": True}


class CageCreate(BaseModel):
    cage_number: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=120)
    shed_name: Optional[str] = "Main Shed"
    max_capacity: int = Field(..., ge=1, le=5000)
    status: str = Field(default="Active")
    purchase_cost: float = Field(default=0.0, ge=0)
    maintenance_notes: Optional[str] = None


class CageUpdate(BaseModel):
    name: Optional[str] = None
    shed_name: Optional[str] = None
    max_capacity: Optional[int] = Field(default=None, ge=1, le=5000)
    status: Optional[str] = None
    purchase_cost: Optional[float] = Field(default=None, ge=0)
    maintenance_notes: Optional[str] = None


class CageOut(BaseModel):
    id: int
    cage_number: str
    name: str
    shed_name: Optional[str] = None
    max_capacity: int
    status: str
    purchase_cost: float
    maintenance_notes: Optional[str] = None
    is_sample: bool
    current_goat_count: int = 0
    available_capacity: int = 0
    occupancy_pct: float = 0.0
    avg_weight_kg: float = 0.0
    total_expenses: float = 0.0
    total_sales_revenue: float = 0.0

    model_config = {"from_attributes": True}


class CageTransferRequest(BaseModel):
    goat_ids: List[int] = Field(..., min_length=1)
    to_cage_id: int
    transfer_date: date
    reason: Optional[str] = None
    override_capacity: bool = False
    notes: Optional[str] = None
