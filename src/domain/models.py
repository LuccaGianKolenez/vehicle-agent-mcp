from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    Numeric,
    Enum,
    Float,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .enums import FuelType, Transmission, BodyType


class Base(DeclarativeBase):
    pass


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    brand: Mapped[str] = mapped_column(String(80), index=True)
    model: Mapped[str] = mapped_column(String(120), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)

    engine_displacement: Mapped[float] = mapped_column(Float)  # liters
    fuel_type: Mapped[FuelType] = mapped_column(Enum(FuelType), index=True)

    color: Mapped[str] = mapped_column(String(40))
    mileage_km: Mapped[int] = mapped_column(Integer)
    doors: Mapped[int] = mapped_column(Integer)

    transmission: Mapped[Transmission] = mapped_column(Enum(Transmission), index=True)
    body_type: Mapped[BodyType] = mapped_column(Enum(BodyType), index=True)

    price_brl: Mapped[Decimal] = mapped_column(Numeric(12, 2), index=True)

    source: Mapped[str] = mapped_column(String(40), default="seed", server_default="seed")
    row_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint("year >= 1950", name="ck_vehicle_year_min"),
        CheckConstraint("doors > 0", name="ck_vehicle_doors_pos"),
        Index("ix_vehicle_brand_year", "brand", "year"),
        Index("ix_vehicle_brand_model", "brand", "model"),
        Index("ix_vehicle_row_hash", "row_hash"),
    )
