from __future__ import annotations

import difflib
import unicodedata
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from src.domain.models import Vehicle
from src.domain.schemas import SearchResponse, VehicleFilter, VehicleDTO
from src.utils.ranking import rank_vehicles


def apply_filters(stmt: Select, f: VehicleFilter) -> Select:
    if f.brand:
        stmt = stmt.where(Vehicle.brand.ilike(f"%{f.brand}%"))
    if f.model:
        stmt = stmt.where(Vehicle.model.ilike(f"%{f.model}%"))
    if f.color:
        stmt = stmt.where(Vehicle.color.ilike(f"%{f.color}%"))

    if f.year_min is not None:
        stmt = stmt.where(Vehicle.year >= f.year_min)
    if f.year_max is not None:
        stmt = stmt.where(Vehicle.year <= f.year_max)

    if f.fuel_type:
        stmt = stmt.where(Vehicle.fuel_type == f.fuel_type)
    if f.transmission:
        stmt = stmt.where(Vehicle.transmission == f.transmission)
    if f.body_type:
        stmt = stmt.where(Vehicle.body_type == f.body_type)
    if f.engine_displacement is not None:
        tolerance = 0.2
        lower = max(0, f.engine_displacement - tolerance)
        upper = f.engine_displacement + tolerance
        stmt = stmt.where(Vehicle.engine_displacement.between(lower, upper))
    if f.doors is not None:
        stmt = stmt.where(Vehicle.doors == f.doors)

    if f.price_min is not None:
        stmt = stmt.where(Vehicle.price_brl >= f.price_min)
    if f.price_max is not None:
        stmt = stmt.where(Vehicle.price_brl <= f.price_max)

    if f.max_mileage is not None:
        stmt = stmt.where(Vehicle.mileage_km <= f.max_mileage)

    return stmt


def _price_bounds_with_tolerance(
    filters: VehicleFilter, tolerance_rate: Decimal
) -> tuple[VehicleFilter, Decimal, Decimal] | None:
    anchor = filters.price_max or filters.price_min
    if anchor is None:
        return None

    spread = (anchor * tolerance_rate).quantize(Decimal("0.01"))
    lower = max(Decimal("0"), anchor - spread)
    upper = anchor + spread

    tolerant = filters.model_copy(deep=True)
    tolerant.price_min = lower
    tolerant.price_max = upper
    return tolerant, lower, upper


def search_vehicles(session: Session, filters: VehicleFilter) -> list[VehicleDTO]:
    def _run_query(f: VehicleFilter):
        stmt = select(Vehicle)
        stmt = apply_filters(stmt, f)
        stmt = stmt.order_by(Vehicle.price_brl.asc()).limit(f.limit)
        return session.execute(stmt).scalars().all()

    rows = _run_query(filters)

    if not rows:
        brand = _closest_in_db(session, Vehicle.brand, filters.brand) if filters.brand else None
        model = _closest_in_db(session, Vehicle.model, filters.model) if filters.model else None

        if brand or model:
            adjusted = filters.model_copy(deep=True)
            if brand:
                adjusted.brand = brand
            if model:
                adjusted.model = model
            rows = _run_query(adjusted)

    if not rows:
        tolerant = _price_bounds_with_tolerance(filters, Decimal("0.10"))
        if tolerant:
            rows = _run_query(tolerant[0])
            if not rows:
                relaxed_brand = tolerant[0].model_copy(deep=True)
                relaxed_brand.brand = None
                relaxed_brand.model = None
                rows = _run_query(relaxed_brand)

    if not rows:
        rows = _run_query(VehicleFilter(limit=filters.limit))

    return [
        VehicleDTO(
            brand=r.brand,
            model=r.model,
            year=r.year,
            color=r.color,
            mileage_km=r.mileage_km,
            price_brl=r.price_brl,
            fuel_type=r.fuel_type,
            transmission=r.transmission,
            body_type=r.body_type,
            engine_displacement=r.engine_displacement,
            doors=r.doors,
        )
        for r in rows
    ]


def search_vehicles_with_context(
    session: Session, filters: VehicleFilter
) -> SearchResponse:
    ranking_strategy = "semantic-preferences" if filters.user_profile else "semantic-filters"

    def _run_query(f: VehicleFilter, *, limit_override: int | None = None):
        stmt = select(Vehicle)
        stmt = apply_filters(stmt, f)
        stmt = stmt.order_by(Vehicle.price_brl.asc()).limit(
            limit_override or f.limit
        )
        return session.execute(stmt).scalars().all()

    def _to_dto(rows: list[Vehicle]):
        return [
            VehicleDTO(
                brand=r.brand,
                model=r.model,
                year=r.year,
                color=r.color,
                mileage_km=r.mileage_km,
                price_brl=r.price_brl,
                fuel_type=r.fuel_type,
                transmission=r.transmission,
                body_type=r.body_type,
                engine_displacement=r.engine_displacement,
                doors=r.doors,
            )
            for r in rows
        ]

    note_parts: list[str] = []
    applied = filters
    tolerance_rate = Decimal("0.10")

    rows = _run_query(filters)
    if rows:
        return SearchResponse(
            vehicles=_to_dto(rows),
            note=None,
            applied_filters=applied,
            ranking_strategy=ranking_strategy,
        )

    brand = _closest_in_db(session, Vehicle.brand, filters.brand) if filters.brand else None
    model = _closest_in_db(session, Vehicle.model, filters.model) if filters.model else None

    if brand or model:
        adjusted = filters.model_copy(deep=True)
        if brand:
            adjusted.brand = brand
            if brand != filters.brand:
                note_parts.append(
                    f"Não achei {filters.brand or 'a marca pedida'} exatamente; sugeri {brand}."
                )
        if model:
            adjusted.model = model
            if model != filters.model:
                note_parts.append(
                    f"Troquei para o modelo mais próximo encontrado ({model})."
                )
        rows = _run_query(adjusted)
        applied = adjusted

    tolerant = _price_bounds_with_tolerance(filters, tolerance_rate)

    tolerant_filters: VehicleFilter | None = None
    lower_bound: Decimal | None = None
    upper_bound: Decimal | None = None

    if not rows and tolerant:
        tolerant_filters, lower_bound, upper_bound = tolerant
        rows = _run_query(tolerant_filters)
        if rows:
            applied = tolerant_filters
            note_parts.append(
                "Apliquei uma tolerância de preço de ±10% "
                f"(de R$ {lower_bound:,.0f} até R$ {upper_bound:,.0f})."
            )

    if not rows and tolerant_filters:
        relaxed_brand = tolerant_filters.model_copy(deep=True)
        relaxed_brand.brand = None
        relaxed_brand.model = None
        rows = _run_query(relaxed_brand)
        if rows and lower_bound is not None and upper_bound is not None:
            applied = relaxed_brand
            note_parts.append(
                "Ampliei a busca para outras marcas mantendo a faixa com "
                f"tolerância de ±10% (R$ {lower_bound:,.0f} a R$ {upper_bound:,.0f})."
            )

    if not rows and filters.price_max is not None:
        broader = filters.model_copy(deep=True)
        broader.price_min = None
        broader.price_max = None
        # pega mais linhas para calcular vizinhos
        price_candidates = _run_query(
            broader, limit_override=max(broader.limit * 3, 30)
        )

        if price_candidates:
            target = filters.price_max
            lower = max(
                (r for r in price_candidates if r.price_brl <= target),
                default=None,
                key=lambda r: r.price_brl,
            )
            upper = min(
                (r for r in price_candidates if r.price_brl >= target),
                default=None,
                key=lambda r: r.price_brl,
            )

            if lower or upper:
                lower_txt = (
                    f"R$ {lower.price_brl:,.0f}" if lower else "nenhum abaixo"
                )
                upper_txt = (
                    f"R$ {upper.price_brl:,.0f}" if upper else "nenhum acima"
                )
                note_parts.append(
                    "Não havia veículos exatamente nesse preço; "
                    f"mais perto abaixo: {lower_txt}; acima: {upper_txt}."
                )

            ordered = sorted(
                price_candidates,
                key=lambda r: abs(r.price_brl - target),
            )
            rows = ordered[: filters.limit]
            applied = broader

    if not rows:
        rows = _run_query(VehicleFilter(limit=filters.limit))
        applied = VehicleFilter(limit=filters.limit)
        note_parts.append(
            "Usei opções gerais para não deixar você sem recomendações."
        )

    vehicles = rank_vehicles(_to_dto(rows), applied)
    note = " ".join(note_parts) if note_parts else None
    return SearchResponse(
        vehicles=vehicles,
        note=note,
        applied_filters=applied,
        ranking_strategy=ranking_strategy,
    )


def _closest_in_db(session: Session, column, value: str | None) -> str | None:
    if not value:
        return None

    raw_values = [row[0] for row in session.execute(select(column).distinct()) if row[0]]
    if not raw_values:
        return None

    norm_value = _norm(value)
    normalized = {_norm(v): v for v in raw_values}
    matches = difflib.get_close_matches(norm_value, normalized.keys(), n=1)
    if not matches:
        return None

    match = matches[0]
    score = difflib.SequenceMatcher(None, norm_value, match).ratio()
    return normalized[match] if score >= 0.64 else None


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()
