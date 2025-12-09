from __future__ import annotations

import math
import unicodedata
from difflib import SequenceMatcher
from decimal import Decimal
from typing import Iterable

from src.domain.schemas import UserProfile, VehicleDTO, VehicleFilter


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _string_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def _budget_score(price: Decimal, budget: Decimal | None) -> float:
    if budget is None or budget <= 0:
        return 0.0
    diff = abs(float(price) - float(budget))
    return max(0.0, 1.0 - min(diff / float(budget), 1.0))


def _preference_boost(value: str, preferences: Iterable[str]) -> float:
    normalized_value = _normalize(value)
    normalized_pref = [_normalize(v) for v in preferences]
    best = max((_string_similarity(normalized_value, p) for p in normalized_pref), default=0.0)
    return best


def score_vehicle(vehicle: VehicleDTO, filters: VehicleFilter, profile: UserProfile | None) -> float:
    score = 0.0

    if filters.brand:
        score += 0.4 * _string_similarity(vehicle.brand, filters.brand)
    if filters.model:
        score += 0.4 * _string_similarity(vehicle.model, filters.model)

    if profile:
        score += 0.3 * _preference_boost(vehicle.brand, profile.preferred_brands)
        score += 0.2 * _preference_boost(vehicle.model, profile.preferred_models)

        if profile.preferred_body_types:
            score += 0.15 if vehicle.body_type in profile.preferred_body_types else 0.0
        if profile.preferred_fuel_types:
            score += 0.1 if vehicle.fuel_type in profile.preferred_fuel_types else 0.0
        if profile.preferred_transmissions:
            score += 0.1 if vehicle.transmission in profile.preferred_transmissions else 0.0

        score += 0.3 * _budget_score(vehicle.price_brl, profile.budget_brl)

    # Pequena penalização para veículos muito distantes do orçamento do filtro
    if filters.price_max:
        score += 0.1 * _budget_score(vehicle.price_brl, filters.price_max)

    return score


def rank_vehicles(
    vehicles: list[VehicleDTO],
    filters: VehicleFilter,
) -> list[VehicleDTO]:
    profile = filters.user_profile
    scored = [
        (score_vehicle(vehicle, filters, profile), vehicle)
        for vehicle in vehicles
    ]
    scored.sort(key=lambda item: (-(item[0]), float(item[1].price_brl)))
    return [vehicle for _, vehicle in scored]
