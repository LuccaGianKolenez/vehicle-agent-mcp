from __future__ import annotations

from decimal import Decimal
from pydantic import BaseModel, Field, model_validator, field_validator

from .enums import FuelType, Transmission, BodyType


class VehicleFilter(BaseModel):
    brand: str | None = None
    model: str | None = None

    color: str | None = None
    engine_displacement: float | None = Field(default=None, ge=0)
    doors: int | None = Field(default=None, ge=2, le=6)

    year_min: int | None = Field(default=None, ge=1950, le=2100)
    year_max: int | None = Field(default=None, ge=1950, le=2100)

    fuel_type: FuelType | None = None
    transmission: Transmission | None = None
    body_type: BodyType | None = None

    price_max: Decimal | None = None
    price_min: Decimal | None = None

    max_mileage: int | None = Field(default=None, ge=0)

    limit: int = Field(default=10, ge=1, le=50)

    user_profile: UserProfile | None = None

    @model_validator(mode="after")
    def _validate_ranges(self):
        if self.year_min and self.year_max and self.year_min > self.year_max:
            self.year_min, self.year_max = self.year_max, self.year_min
        if self.price_min and self.price_max and self.price_min > self.price_max:
            self.price_min, self.price_max = self.price_max, self.price_min
        return self
    
    @field_validator("price_max", "price_min", mode="before")
    @classmethod
    def coerce_decimal(cls, v):
        if v is None:
            return v
        return Decimal(str(v))


class VehicleDTO(BaseModel):
    brand: str
    model: str
    year: int
    color: str
    mileage_km: int
    price_brl: Decimal

    fuel_type: FuelType
    transmission: Transmission
    body_type: BodyType
    engine_displacement: float
    doors: int


class UserProfile(BaseModel):
    preferred_brands: list[str] = Field(default_factory=list)
    preferred_models: list[str] = Field(default_factory=list)
    preferred_body_types: list[BodyType] = Field(default_factory=list)
    preferred_fuel_types: list[FuelType] = Field(default_factory=list)
    preferred_transmissions: list[Transmission] = Field(default_factory=list)
    budget_brl: Decimal | None = None

    @field_validator(
        "preferred_brands",
        "preferred_models",
        mode="before",
    )
    @classmethod
    def _normalize_strings(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return [str(v) for v in value]

class SearchResponse(BaseModel):
    vehicles: list[VehicleDTO]
    note: str | None = None
    applied_filters: VehicleFilter | None = None
    ranking_strategy: str | None = None


class AgentTurn(BaseModel):
    user_message: str
    agent_message: str


class AgentExtraction(BaseModel):
    filters: VehicleFilter = Field(default_factory=VehicleFilter)
    ready_to_search: bool = False
    next_question: str | None = None
    rationale: str | None = None

    @model_validator(mode="after")
    def _ensure_question_when_not_ready(self):
        if not self.ready_to_search and not self.next_question:
            self.next_question = "Pode me dizer sua marca preferida ou uma faixa de ano?"
        return self
