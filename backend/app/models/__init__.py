"""Modelo de dados: routes, searches, offers, price_snapshots, alerts."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, utcnow


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(String(120))
    origin: Mapped[str] = mapped_column(String(3))
    extra_origins: Mapped[list[str]] = mapped_column(JSON, default=list)
    destination: Mapped[str] = mapped_column(String(3))
    trip_type: Mapped[str] = mapped_column(String(16), default="round_trip")  # one_way|round_trip
    date_mode: Mapped[str] = mapped_column(String(8), default="fixed")  # fixed|flex|month
    departure_date: Mapped[date | None] = mapped_column(Date)
    return_date: Mapped[date | None] = mapped_column(Date)
    flex_days: Mapped[int] = mapped_column(Integer, default=3)
    month: Mapped[str | None] = mapped_column(String(7))  # YYYY-MM
    trip_length_days: Mapped[int | None] = mapped_column(Integer)
    adults: Mapped[int] = mapped_column(Integer, default=1)
    cabin: Mapped[str] = mapped_column(String(16), default="ECONOMY")
    max_stops: Mapped[int | None] = mapped_column(Integer)
    target_price: Mapped[float | None] = mapped_column(Float)
    alert_drop_percent: Mapped[float | None] = mapped_column(Float)
    alert_channels: Mapped[list[str]] = mapped_column(JSON, default=list)
    frequency_per_day: Mapped[int] = mapped_column(Integer, default=2)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)

    searches: Mapped[list["Search"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", passive_deletes=True
    )


class Search(Base):
    __tablename__ = "searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), index=True)
    trigger: Mapped[str] = mapped_column(String(16), default="schedule")  # schedule|manual|seed
    status: Mapped[str] = mapped_column(String(16), default="running")  # running|ok|partial|failed
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    provider_status: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    offers_count: Mapped[int] = mapped_column(Integer, default=0)
    best_price: Mapped[float | None] = mapped_column(Float)

    route: Mapped[Route] = relationship(back_populates="searches")
    offers: Mapped[list["Offer"]] = relationship(
        back_populates="search", cascade="all, delete-orphan", passive_deletes=True
    )


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (Index("ix_offers_route_collected", "route_id", "collected_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    search_id: Mapped[int] = mapped_column(
        ForeignKey("searches.id", ondelete="CASCADE"), index=True
    )
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    origin: Mapped[str | None] = mapped_column(String(3))
    price_total_brl: Mapped[float] = mapped_column(Float)
    price_per_pax_brl: Mapped[float] = mapped_column(Float)
    original_price: Mapped[float] = mapped_column(Float)
    original_currency: Mapped[str] = mapped_column(String(3))
    fx_rate: Mapped[float] = mapped_column(Float, default=1.0)
    airline: Mapped[str] = mapped_column(String(64))
    flight_number: Mapped[str | None] = mapped_column(String(64))
    departure_at: Mapped[datetime] = mapped_column(DateTime)
    arrival_at: Mapped[datetime] = mapped_column(DateTime)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    stops: Mapped[int] = mapped_column(Integer, default=0)
    connections: Mapped[list[str]] = mapped_column(JSON, default=list)
    cabin: Mapped[str] = mapped_column(String(16))
    baggage_included: Mapped[bool | None] = mapped_column(Boolean)
    fare_conditions: Mapped[str | None] = mapped_column(Text)
    deeplink: Mapped[str | None] = mapped_column(Text)
    departure_date: Mapped[date] = mapped_column(Date)
    return_date: Mapped[date | None] = mapped_column(Date)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    search: Mapped[Search] = relationship(back_populates="offers")


class PriceSnapshot(Base):
    """Menor preço por (coleta, fonte, data de partida). Base dos gráficos e comparações."""

    __tablename__ = "price_snapshots"
    __table_args__ = (Index("ix_snap_route_collected", "route_id", "collected_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    search_id: Mapped[int] = mapped_column(ForeignKey("searches.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    departure_date: Mapped[date] = mapped_column(Date)
    min_price_brl: Mapped[float] = mapped_column(Float)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), index=True)
    search_id: Mapped[int | None] = mapped_column(ForeignKey("searches.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(16))  # target|drop
    price_brl: Mapped[float] = mapped_column(Float)
    previous_price_brl: Mapped[float | None] = mapped_column(Float)
    message: Mapped[str] = mapped_column(Text)
    channels: Mapped[list[str]] = mapped_column(JSON, default=list)
    delivery: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


__all__ = ["Alert", "Base", "Offer", "PriceSnapshot", "Route", "Search"]
