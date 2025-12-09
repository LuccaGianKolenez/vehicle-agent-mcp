from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:  # pragma: no cover - optional dependency
    import pandas as pd  # type: ignore
except ModuleNotFoundError:  # pragma: no cover
    pd = None

    class _SimpleDataFrame:
        def __init__(self, rows: list[dict]):
            self._rows = rows
            self.columns = list(rows[0].keys()) if rows else []

        @property
        def empty(self) -> bool:
            return len(self._rows) == 0

        def iterrows(self):
            for idx, row in enumerate(self._rows):
                yield idx, row

        def duplicated(self, subset: list[str], keep: bool = False):
            seen: dict[tuple, int] = {}
            for row in self._rows:
                key = tuple(row.get(col) for col in subset)
                seen[key] = seen.get(key, 0) + 1
            return [seen[tuple(r.get(col) for col in subset)] > 1 for r in self._rows]

        def fillna(self, value):
            filled = []
            for row in self._rows:
                filled.append({k: (value if v is None else v) for k, v in row.items()})
            return _SimpleDataFrame(filled)

        def to_dict(self, orient: str):
            if orient != "records":
                raise ValueError("Only 'records' orient is supported")
            return list(self._rows)

        def __len__(self):
            return len(self._rows)

    class pd:  # type: ignore
        DataFrame = _SimpleDataFrame

        @staticmethod
        def isna(value) -> bool:
            return value is None

from src.db.seed import CURRENT_YEAR
from src.db.session import get_session
from src.domain.enums import BodyType, FuelType, Transmission
from src.domain.models import Vehicle
from src.utils.dataset_hash import hash_records


logger = logging.getLogger("data_quality")


@dataclass
class ContractValidationResult:
    valid_rows: int
    invalid_rows: int
    errors: list[str]

    @property
    def success(self) -> bool:
        return self.invalid_rows == 0


@dataclass
class DataQualityMetrics:
    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    dataset_hash: str
    contract_errors: list[str]

    @property
    def valid_ratio(self) -> float:
        return 0.0 if self.total_rows == 0 else self.valid_rows / self.total_rows


def fetch_vehicles_dataframe(session) -> pd.DataFrame:
    rows = session.query(Vehicle).all()
    payload = []
    for v in rows:
        payload.append(
            {
                "id": v.id,
                "brand": v.brand,
                "model": v.model,
                "year": v.year,
                "engine_displacement": float(v.engine_displacement),
                "fuel_type": v.fuel_type.value,
                "color": v.color,
                "mileage_km": v.mileage_km,
                "doors": v.doors,
                "transmission": v.transmission.value,
                "body_type": v.body_type.value,
                "price_brl": float(v.price_brl),
                "source": v.source,
                "row_hash": v.row_hash,
            }
        )
    return pd.DataFrame(payload)


def _validate_contract(df: pd.DataFrame) -> ContractValidationResult:
    if df.empty:
        return ContractValidationResult(valid_rows=0, invalid_rows=0, errors=[])

    allowed_fuel = {f.value for f in FuelType}
    allowed_transmission = {t.value for t in Transmission}
    allowed_body_type = {b.value for b in BodyType}

    errors: list[str] = []

    for idx, row in df.iterrows():
        row_errors: list[str] = []

        if pd.isna(row.get("id")) or int(row["id"]) < 1:
            row_errors.append("id::ge::must be >= 1")

        brand = str(row.get("brand", "") or "")
        if not (2 <= len(brand) <= 80):
            row_errors.append("brand::length::2-80")

        model = str(row.get("model", "") or "")
        if not (1 <= len(model) <= 120):
            row_errors.append("model::length::1-120")

        year = int(row.get("year", 0) or 0)
        if not (1950 <= year <= CURRENT_YEAR):
            row_errors.append("year::range::1950-current")

        engine = float(row.get("engine_displacement", 0) or 0)
        if engine < 0:
            row_errors.append("engine_displacement::ge::0")

        fuel = str(row.get("fuel_type", "") or "")
        if fuel not in allowed_fuel:
            row_errors.append("fuel_type::isin")

        color = str(row.get("color", "") or "")
        if len(color) < 2:
            row_errors.append("color::length::>=2")

        mileage = int(row.get("mileage_km", 0) or 0)
        if mileage < 0 or mileage > 650_000:
            row_errors.append("mileage_km::range::0-650000")

        doors = int(row.get("doors", 0) or 0)
        if doors < 2 or doors > 6:
            row_errors.append("doors::range::2-6")

        transmission = str(row.get("transmission", "") or "")
        if transmission not in allowed_transmission:
            row_errors.append("transmission::isin")

        body_type = str(row.get("body_type", "") or "")
        if body_type not in allowed_body_type:
            row_errors.append("body_type::isin")

        price = float(row.get("price_brl", 0) or 0)
        if price < 25_000 or price > 750_000:
            row_errors.append("price_brl::range::25000-750000")

        source = str(row.get("source", "") or "")
        if len(source) == 0:
            row_errors.append("source::required")

        # Cross checks
        if fuel == FuelType.ELECTRIC.value and transmission == Transmission.MANUAL.value:
            row_errors.append("fuel_transmission::invalid")

        minimum_by_year = 15_000 + (year - 1950) * 300
        if price < minimum_by_year:
            row_errors.append("price_brl::coherent_with_year")

        if row_errors:
            errors.extend([f"{idx}::{detail}" for detail in row_errors])

    invalid_rows = len({entry.split("::", 1)[0] for entry in errors})
    return ContractValidationResult(
        valid_rows=max(0, len(df) - invalid_rows),
        invalid_rows=invalid_rows,
        errors=errors,
    )


def _duplicates(df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    subset = [
        "brand",
        "model",
        "year",
        "fuel_type",
        "transmission",
        "body_type",
        "engine_displacement",
    ]
    if "row_hash" in df.columns:
        subset.append("row_hash")
    return int(df.duplicated(subset=subset, keep=False).sum())


def _record_iterable(df: pd.DataFrame) -> Iterable[dict]:
    return df.fillna("").to_dict("records")


def build_quality_metrics(df: pd.DataFrame) -> DataQualityMetrics:
    contract = _validate_contract(df)
    dupes = _duplicates(df)
    dataset_hash = hash_records(_record_iterable(df)) if not df.empty else ""
    return DataQualityMetrics(
        total_rows=len(df),
        valid_rows=contract.valid_rows,
        invalid_rows=contract.invalid_rows,
        duplicate_rows=dupes,
        dataset_hash=dataset_hash,
        contract_errors=contract.errors,
    )


def profile_dataset(df: pd.DataFrame, output: Path) -> Path:
    try:
        from ydata_profiling import ProfileReport
    except ModuleNotFoundError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "ydata-profiling não está instalado. Adicione 'ydata-profiling' às dependências."
        ) from exc

    report = ProfileReport(df, title="Vehicles dataset", minimal=True, explorative=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    report.to_file(output)
    return output


def log_metrics(metrics: DataQualityMetrics, *, level: int = logging.INFO) -> None:
    logger.log(
        level,
        "data_quality",
        extra={
            "total_rows": metrics.total_rows,
            "valid_rows": metrics.valid_rows,
            "invalid_rows": metrics.invalid_rows,
            "duplicate_rows": metrics.duplicate_rows,
            "dataset_hash": metrics.dataset_hash,
            "valid_ratio": round(metrics.valid_ratio, 3),
        },
    )


def run_quality_audit(profile_html: Path | None = None) -> DataQualityMetrics:
    with get_session() as session:
        df = fetch_vehicles_dataframe(session)
    metrics = build_quality_metrics(df)

    if profile_html:
        profile_dataset(df, profile_html)

    log_metrics(metrics)
    return metrics


def main():  # pragma: no cover - CLI helper
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Validações de qualidade de dados")
    parser.add_argument(
        "--profile-html",
        type=Path,
        help="Gera um HTML de profiling (ydata-profiling) para o dataset atual.",
    )
    parser.add_argument(
        "--fail-under",
        type=float,
        default=0.95,
        help="Falha se a razão de linhas válidas ficar abaixo do limite.",
    )
    args = parser.parse_args()

    metrics = run_quality_audit(profile_html=args.profile_html)
    if metrics.valid_ratio < args.fail_under:
        raise SystemExit(
            f"Data quality abaixo do limite: {metrics.valid_ratio:.2%} < {args.fail_under:.0%}"
        )


if __name__ == "__main__":  # pragma: no cover - CLI helper
    main()

