"""Schemas Pydantic da API."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator


def _utc_iso(d: datetime) -> str:
    return d.replace(tzinfo=d.tzinfo or UTC).isoformat().replace("+00:00", "Z")


# Instantes gravados em UTC (coletas, criação). Horários de voo são locais e ficam sem "Z".
UTCDatetime = Annotated[datetime, PlainSerializer(_utc_iso, return_type=str)]

Channel = Literal["email", "telegram"]


class RouteIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    origin: str
    extra_origins: list[str] = Field(default_factory=list, max_length=5)
    destination: str
    trip_type: Literal["one_way", "round_trip"] = "round_trip"
    date_mode: Literal["fixed", "flex", "month"] = "fixed"
    departure_date: date | None = None
    return_date: date | None = None
    flex_days: int = Field(default=3, ge=1, le=7)
    month: str | None = None
    trip_length_days: int | None = Field(default=None, ge=1, le=60)
    adults: int = Field(default=1, ge=1, le=9)
    cabin: Literal["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"] = "ECONOMY"
    max_stops: int | None = Field(default=None, ge=0, le=3)
    target_price: float | None = Field(default=None, gt=0)
    alert_drop_percent: float | None = Field(default=None, gt=0, le=90)
    alert_channels: list[Channel] = Field(default_factory=list)
    frequency_per_day: Literal[1, 2, 4] = 2
    active: bool = True

    @field_validator("origin", "destination")
    @classmethod
    def _iata(cls, v: str) -> str:
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", v):
            raise ValueError("Use o código IATA de 3 letras (ex.: GRU)")
        return v

    @field_validator("extra_origins")
    @classmethod
    def _extra_iata(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for code in v:
            code = code.strip().upper()
            if not re.fullmatch(r"[A-Z]{3}", code):
                raise ValueError("Use o código IATA de 3 letras nas origens extras")
            if code not in out:
                out.append(code)
        return out

    @field_validator("month")
    @classmethod
    def _month(cls, v: str | None) -> str | None:
        if v is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", v):
            raise ValueError("Mês no formato AAAA-MM")
        return v

    @model_validator(mode="after")
    def _coherent(self) -> RouteIn:
        if self.destination in (self.origin, *self.extra_origins):
            raise ValueError("Origem e destino devem ser diferentes")
        self.extra_origins = [o for o in self.extra_origins if o != self.origin]
        if self.date_mode == "month":
            if not self.month:
                raise ValueError("Informe o mês para o modo 'qualquer dia do mês'")
        elif not self.departure_date:
            raise ValueError("Informe a data de ida")
        if self.trip_type == "round_trip" and self.date_mode != "month":
            if not self.return_date and not self.trip_length_days:
                raise ValueError("Informe a data de volta")
            if self.return_date and self.departure_date and self.return_date < self.departure_date:
                raise ValueError("A volta deve ser depois da ida")
        if self.trip_type == "one_way":
            self.return_date = None
            self.trip_length_days = None
        return self


class SparkPoint(BaseModel):
    t: UTCDatetime
    price: float


class RouteSummary(BaseModel):
    best_price: float | None = None
    previous_price: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    last_collected_at: UTCDatetime | None = None
    sparkline: list[SparkPoint] = Field(default_factory=list)
    good_moment: bool = False


class RouteOut(RouteIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: UTCDatetime
    updated_at: UTCDatetime
    last_run_at: UTCDatetime | None = None
    summary: RouteSummary | None = None

    @model_validator(mode="after")
    def _coherent(self) -> RouteOut:
        return self  # dados do banco já foram validados na criação


class OfferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    search_id: int
    source: str
    origin: str | None
    price_total_brl: float
    price_per_pax_brl: float
    original_price: float
    original_currency: str
    fx_rate: float
    airline: str
    flight_number: str | None
    departure_at: datetime
    arrival_at: datetime
    duration_minutes: int
    stops: int
    connections: list[str]
    cabin: str
    baggage_included: bool | None
    fare_conditions: str | None
    deeplink: str | None
    departure_date: date
    return_date: date | None
    collected_at: UTCDatetime


class SearchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    trigger: str
    status: str
    started_at: UTCDatetime
    finished_at: UTCDatetime | None
    provider_status: dict[str, Any]
    offers_count: int
    best_price: float | None


class WindowStats(BaseModel):
    days: int
    avg: float | None
    min: float | None
    samples: int
    diff_vs_avg_pct: float | None
    diff_vs_min_pct: float | None


class Comparison(BaseModel):
    current: float | None
    previous: float | None
    change_abs: float | None
    change_pct: float | None
    window_30: WindowStats
    window_90: WindowStats
    all_time_min: float | None
    all_time_min_at: UTCDatetime | None
    diff_vs_all_time_min_pct: float | None
    percentile: float | None
    samples: int
    good_moment: bool
    good_moment_threshold: float
    explanation: str


class HistoryPoint(BaseModel):
    collected_at: UTCDatetime
    source: str
    price: float


class CalendarDay(BaseModel):
    departure_date: date
    price: float
    source: str


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    kind: str
    price_brl: float
    previous_price_brl: float | None
    message: str
    channels: list[str]
    delivery: dict[str, Any]
    created_at: UTCDatetime


class ProviderInfo(BaseModel):
    name: str
    label: str
    kind: str
    enabled: bool
    configured: bool
    last_status: str | None = None
    last_elapsed_ms: int | None = None
    last_error: str | None = None
    last_checked_at: UTCDatetime | None = None


class Airport(BaseModel):
    iata: str
    name: str
    city: str
    country: str
