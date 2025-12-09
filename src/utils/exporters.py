from __future__ import annotations

import asyncio
import importlib
import json
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Literal

from pydantic import BaseModel

from src.domain.schemas import SearchResponse, VehicleDTO
from src.utils.dataset_hash import hash_records
from src.settings import get_settings


class ExportError(RuntimeError):
    pass


class ExportResult(BaseModel):
    local_path: Path
    metadata_path: Path
    dataset_hash: str
    s3_location: str | None = None
    download_url: str | None = None

    model_config = {
        "arbitrary_types_allowed": True,
    }

    def __fspath__(self) -> str:
        return str(self.local_path)


_PD: ModuleType | None = None


def _get_pandas() -> ModuleType:
    global _PD
    if _PD is None:
        if importlib.util.find_spec("pandas") is None:
            raise ExportError(
                "Dependências de exportação não estão instaladas (pandas/pyarrow). "
                "Instale-as para exportar em CSV ou Parquet."
            )
        _PD = importlib.import_module("pandas")
    return _PD


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _to_dataframe(vehicles: list[VehicleDTO]):
    pd = _get_pandas()
    return pd.DataFrame([v.model_dump() for v in vehicles])


def _export_metadata(path: Path, vehicles: list[VehicleDTO]) -> tuple[Path, dict]:
    metadata_path = path.with_suffix(path.suffix + ".meta.json")
    payload = [v.model_dump() for v in vehicles]
    dataset_hash = hash_records(payload)
    metadata = {
        "created_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "rows": len(vehicles),
        "dataset_hash": dataset_hash,
        "columns": sorted(payload[0].keys()),
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    return metadata_path, metadata


def export_search_results(
    response: SearchResponse,
    *,
    target: str | Path | None = None,
    format: Literal["csv", "parquet"] = "csv",
    upload_to_s3: bool | None = None,
) -> ExportResult:
    vehicles = response.vehicles
    if not vehicles:
        raise ExportError("Não há resultados para exportar.")

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = ".csv" if format == "csv" else ".parquet"
    default_path = Path("data/exports") / f"vehicles-{timestamp}{suffix}"
    path = Path(target) if target else default_path
    _ensure_parent(path)

    df = _to_dataframe(vehicles)

    if format == "csv":
        df.to_csv(path, index=False)
    else:
        df.to_parquet(path, index=False)

    metadata_path, metadata = _export_metadata(path, vehicles)

    settings = get_settings()
    should_upload = upload_to_s3 if upload_to_s3 is not None else bool(settings.aws_export_bucket)
    s3_location = None
    download_url = None

    if should_upload and settings.aws_export_bucket:
        try:
            from src.aws.s3_exporter import upload_export

            s3_location, download_url = asyncio.run(
                upload_export(
                    path,
                    dataset_hash=metadata["dataset_hash"],
                )
            )
        except Exception as exc:  # pragma: no cover - integration path
            raise ExportError(f"Falha ao enviar exportação para S3: {exc}") from exc

    return ExportResult(
        local_path=path,
        metadata_path=metadata_path,
        dataset_hash=metadata["dataset_hash"],
        s3_location=s3_location,
        download_url=download_url,
    )


def as_rest_payload(response: SearchResponse) -> dict:
    return {
        "meta": {
            "count": len(response.vehicles),
            "ranking_strategy": response.ranking_strategy,
            "applied_filters": response.applied_filters.model_dump() if response.applied_filters else None,
        },
        "results": [v.model_dump() for v in response.vehicles],
    }
