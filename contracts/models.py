"""Shared v1 wire models used by backend routes and generated frontend types."""

from typing import Generic, Literal, TypeVar
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class User(Model):
    id: str
    name: str
    email: str
    role: Literal["admin", "operator", "viewer"]
    workspace_id: str


class Session(Model):
    user: User
    csrf_token: str


class Login(Model):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class ProductWrite(Model):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(max_length=80, default="")
    description: str = Field(max_length=2000, default="")
    unit_mass_g: float = Field(gt=0, le=1000000, strict=True)
    minimum: int = Field(ge=0, le=1000000000, strict=True)


class Product(ProductWrite):
    id: str
    revision: int = Field(ge=1)
    archived_at: AwareDatetime | None
    quantity: int | None = Field(ge=0)
    assigned_bins: int = Field(ge=0)
    unknown_bins: int = Field(ge=0)
    stale_bins: int = Field(ge=0)


class LocationWrite(Model):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(max_length=1000, default="")


class Location(LocationWrite):
    id: str
    bin_count: int = Field(ge=0)


class BinWrite(Model):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    location_id: str
    capacity_g: float = Field(gt=0, le=1000000000, strict=True)


class Bin(BinWrite):
    id: str
    revision: int = Field(ge=1)
    product_id: str | None
    product_name: str | None
    device_id: str | None
    device_label: str | None
    location_name: str
    source: Literal["hardware", "simulator"] | None
    quantity: int | None = Field(ge=0)
    gross_weight_g: float | None
    net_weight_g: float | None
    tare_g: float = Field(ge=0)
    unit_mass_g: float | None = Field(gt=0)
    minimum: int = Field(ge=0)
    stock_status: Literal["normal", "low", "out", "unknown"]
    freshness: Literal["current", "stale", "offline", "never_seen"]
    quality: Literal[
        "valid",
        "uncalibrated",
        "sensor_error",
        "overload",
        "negative",
        "inconsistent",
        "unstable",
        "unknown",
    ]
    measured_at: AwareDatetime | None
    assignment_revision: int | None
    calibration_revision: int | None


class AssignmentWrite(Model):
    expected_revision: int = Field(ge=1, strict=True)
    product_id: str
    device_id: str
    tare_g: float = Field(ge=0, le=1000000000, strict=True)
    minimum: int = Field(ge=0, le=1000000000, strict=True)
    reason: str = Field(min_length=3, max_length=500)


class DeviceWrite(Model):
    external_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    label: str = Field(min_length=1, max_length=160)
    source: Literal["hardware", "simulator"]
    sensor_type: Literal["hx711", "fsr", "simulated", "other"]
    expected_interval_s: float = Field(ge=0.1, le=3600, strict=True)


class Device(DeviceWrite):
    id: str
    bin_id: str | None
    status: Literal["online", "stale", "offline", "fault", "never_seen"]
    calibration_status: Literal["uncalibrated", "pending", "verified", "failed"]
    last_seen_at: AwareDatetime | None
    last_valid_at: AwareDatetime | None
    firmware_version: str | None
    rssi_dbm: int | None


class Movement(Model):
    id: str
    product_id: str
    product_name: str
    bin_id: str
    bin_code: str
    kind: Literal["baseline", "stock_in", "stock_out", "rebaseline"]
    previous_quantity: int | None = Field(ge=0)
    quantity: int = Field(ge=0)
    delta: int | None
    source: Literal["hardware", "simulator", "manual"]
    occurred_at: AwareDatetime
    reason: str


class Alert(Model):
    id: str
    bin_id: str | None
    bin_code: str | None
    device_id: str | None
    title: str
    message: str
    type: Literal["stock", "offline", "quality"]
    severity: Literal["warning", "critical"]
    state: Literal["active", "resolved"]
    opened_at: AwareDatetime
    acknowledged_at: AwareDatetime | None
    acknowledged_by: str | None
    resolved_at: AwareDatetime | None


class Measurement(Model):
    id: str
    bin_id: str
    bin_code: str
    device_id: str
    measured_at: AwareDatetime
    received_at: AwareDatetime
    gross_weight_g: float | None
    net_weight_g: float | None
    quantity: int | None = Field(ge=0)
    quality: str
    source: Literal["hardware", "simulator"]


class Summary(Model):
    product_count: int = Field(ge=0)
    bin_count: int = Field(ge=0)
    assigned_bin_count: int = Field(ge=0)
    low_bin_count: int = Field(ge=0)
    out_bin_count: int = Field(ge=0)
    unknown_bin_count: int = Field(ge=0)
    online_device_count: int = Field(ge=0)
    device_count: int = Field(ge=0)
    active_alert_count: int = Field(ge=0)
    updated_at: AwareDatetime


class Overview(Model):
    summary: Summary
    bins: list[Bin]
    alerts: list[Alert]
    movements: list[Movement]
    history: list[Measurement]


class Settings(Model):
    workspace_name: str
    timezone: str
    locale: Literal["en", "fr"]
    api_version: str
    database: Literal["healthy", "unavailable", "unknown"]
    broker: Literal["healthy", "unavailable", "unknown"]
    ingestion: Literal["healthy", "unavailable", "unknown"]
    last_ingest_at: AwareDatetime | None


class ApiErrorDetail(Model):
    code: str
    message: str
    field_errors: dict[str, str] = Field(default_factory=dict)
    request_id: str


class ApiError(Model):
    error: ApiErrorDetail


T = TypeVar("T")


class Page(Model, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
