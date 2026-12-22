"""Pydantic v2 request and response schemas with validation parity to fetch_flights."""

from __future__ import annotations

from datetime import date, datetime
import math
import re
from typing import Literal

from croniter import croniter
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.services.locations import LocationValidationError, validate_location_code

TripType = Literal["round-trip", "one-way"]
SeatClass = Literal["economy", "premium-economy", "business", "first"]
TrackingStatus = Literal["active", "paused", "archived"]
SchedulePreset = Literal["daily", "every_2_days", "every_3_days", "weekly", "custom"]

_SEARCH_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class UserInfo(BaseModel):
    email: str
    is_admin: bool


class LocationOption(BaseModel):
    code: str
    name: str
    subtitle: str
    location_type: Literal["AIRPORT", "METRO", "COUNTRY"]


class TrackingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    search_name: str = Field(..., min_length=1, max_length=64)
    origin: str = Field(..., min_length=2, max_length=3)
    destination: str = Field(..., min_length=2, max_length=3)
    start_date: str
    trip_type: TripType = "round-trip"
    trip_length: int | None = Field(default=None, ge=1, le=365)
    flexibility_window: int = Field(default=1, ge=0, le=7)
    target_price: float | None = Field(default=None, ge=0)
    alert_email: EmailStr | None = None
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    seat: SeatClass = "economy"
    adults: int = Field(default=1, ge=1, le=9)
    max_stops: int | None = Field(default=None, ge=0, le=2)
    schedule_preset: SchedulePreset = "daily"
    custom_cron: str | None = None

    @field_validator("search_name")
    @classmethod
    def validate_search_name(cls, v: str) -> str:
        if not _SEARCH_NAME_RE.fullmatch(v):
            raise ValueError("search_name must match [A-Za-z0-9_-]{1,64}")
        return v

    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, v: str) -> str:
        if not _ISO_DATE_RE.fullmatch(v):
            raise ValueError("start_date must be formatted as YYYY-MM-DD")
        try:
            date.fromisoformat(v)
        except ValueError as exc:
            raise ValueError(f"start_date is not a valid calendar date: {v}") from exc
        return v

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        upper = v.upper()
        if not _CURRENCY_RE.fullmatch(upper):
            raise ValueError("currency must be a 3-letter ISO currency code")
        return upper

    @field_validator("target_price")
    @classmethod
    def validate_target_price(cls, v: float | None) -> float | None:
        if v is not None and (not math.isfinite(v) or v < 0):
            raise ValueError("target_price must be a finite non-negative number")
        return v

    @field_validator("origin", "destination")
    @classmethod
    def validate_location(cls, v: str) -> str:
        try:
            return validate_location_code(v)
        except LocationValidationError as exc:
            raise ValueError(str(exc)) from exc

    @model_validator(mode="after")
    def validate_cross_fields(self) -> TrackingCreate:
        if self.origin.upper() == self.destination.upper():
            raise ValueError("origin and destination must be different")
        if self.trip_type == "round-trip" and self.trip_length is None:
            raise ValueError("trip_length is required for round-trip searches")
        if self.trip_type == "one-way":
            self.trip_length = None
        if self.schedule_preset == "custom":
            if not self.custom_cron or not croniter.is_valid(self.custom_cron):
                raise ValueError("A valid 5-field cron expression is required when schedule_preset is 'custom'")
        else:
            self.custom_cron = None
        return self


class TrackingUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    origin: str | None = Field(default=None, min_length=2, max_length=3)
    destination: str | None = Field(default=None, min_length=2, max_length=3)
    start_date: str | None = None
    trip_type: TripType | None = None
    trip_length: int | None = Field(default=None, ge=1, le=365)
    flexibility_window: int | None = Field(default=None, ge=0, le=7)
    target_price: float | None = Field(default=None, ge=0)
    alert_email: EmailStr | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    seat: SeatClass | None = None
    adults: int | None = Field(default=None, ge=1, le=9)
    max_stops: int | None = Field(default=None, ge=0, le=2)
    schedule_preset: SchedulePreset | None = None
    custom_cron: str | None = None
    status: Literal["active", "paused"] | None = None

    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not _ISO_DATE_RE.fullmatch(v):
            raise ValueError("start_date must be formatted as YYYY-MM-DD")
        date.fromisoformat(v)
        return v

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str | None) -> str | None:
        if v is None:
            return None
        upper = v.upper()
        if not _CURRENCY_RE.fullmatch(upper):
            raise ValueError("currency must be a 3-letter ISO currency code")
        return upper

    @field_validator("origin", "destination")
    @classmethod
    def validate_location(cls, v: str | None) -> str | None:
        if v is None:
            return None
        try:
            return validate_location_code(v)
        except LocationValidationError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("target_price")
    @classmethod
    def validate_target_price(cls, v: float | None) -> float | None:
        if v is not None and (not math.isfinite(v) or v < 0):
            raise ValueError("target_price must be a finite non-negative number")
        return v

    @field_validator("custom_cron")
    @classmethod
    def validate_custom_cron(cls, v: str | None) -> str | None:
        if v is not None and v != "" and not croniter.is_valid(v):
            raise ValueError("custom_cron must be a valid 5-field cron expression")
        return v or None


class TrackingDocument(BaseModel):
    search_name: str
    owner_email: str
    status: TrackingStatus = "active"
    origin: str
    destination: str
    start_date: str
    trip_type: TripType = "round-trip"
    trip_length: int | None = None
    flexibility_window: int = 1
    target_price: float | None = None
    alert_email: str | None = None
    currency: str = "EUR"
    seat: SeatClass = "economy"
    adults: int = 1
    max_stops: int | None = None
    schedule_preset: SchedulePreset = "daily"
    custom_cron: str | None = None
    created_at: datetime
    updated_at: datetime
    last_triggered_at: datetime | None = None
    last_execution_name: str | None = None
    last_execution_status: str | None = None


class SparklinePoint(BaseModel):
    date: str
    price: float


class DashboardMetrics(BaseModel):
    latest_scraped_at_date: str | None = None
    current_best_price: float | None = None
    all_time_low_price: float | None = None
    is_new_historical_low: bool = False
    is_below_target: bool = False
    alert_reason: str = "NONE"
    sparkline: list[SparklinePoint] = Field(default_factory=list)


class TrackingCardResponse(TrackingDocument):
    metrics: DashboardMetrics = Field(default_factory=DashboardMetrics)


class PriceHistoryPoint(BaseModel):
    scraped_at_date: str
    price: float
    currency: str
    airlines: str | None = None
    origin_airport: str | None = None
    destination_airport: str | None = None
    outbound_date: str | None = None
    return_date: str | None = None
    days_to_departure: int | None = None


class ItineraryRecord(BaseModel):
    flight_itinerary_key: str
    scraped_at_date: str
    origin_airport: str | None = None
    destination_airport: str | None = None
    outbound_date: str | None = None
    return_date: str | None = None
    airlines: str | None = None
    trip_type: str | None = None
    seat_class: str | None = None
    outbound_departure_time: str | None = None
    outbound_duration_mins: int | None = None
    return_departure_time: str | None = None
    return_duration_mins: int | None = None
    price: float
    currency: str


class TrackingDetailResponse(BaseModel):
    tracking: TrackingDocument
    metrics: DashboardMetrics
    days_to_departure: int | None = None
    history: list[PriceHistoryPoint] = Field(default_factory=list)
    itineraries: list[ItineraryRecord] = Field(default_factory=list)
    itineraries_date: str | None = None


class ExecutionTriggerResponse(BaseModel):
    execution_id: str
    execution_name: str
    state: str
    search_name: str


class ExecutionStatusResponse(BaseModel):
    execution_id: str
    execution_name: str
    state: str
    error: str | None = None
    start_time: str | None = None
    end_time: str | None = None


class DispatchResult(BaseModel):
    evaluated_count: int
    triggered_count: int
    triggered_searches: list[str]
    skipped_searches: list[str]
    errors: dict[str, str] = Field(default_factory=dict)


class AlertEmailPayload(BaseModel):
    search_name: str
    alert_email: EmailStr
    alert_reason: str
    origin: str
    destination: str
    outbound_date: str
    return_date: str | None = None
    airlines: str | None = None
    departure_time: str | None = None
    outbound_duration_mins: str | None = None
    return_departure_time: str | None = None
    return_duration_mins: str | None = None
    trip_type: str
    current_price: str
    currency: str
    previous_min_price: str | None = None
    target_price: str | None = None
