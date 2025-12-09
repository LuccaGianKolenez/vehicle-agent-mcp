from __future__ import annotations

from fastapi import FastAPI, HTTPException

from src.db.seed import ensure_seeded
from src.db.session import get_session
from src.domain.schemas import SearchResponse, VehicleFilter
from src.mcp_server.tools import search_vehicles_with_context
from src.utils.exporters import ExportError, export_search_results

app = FastAPI(
    title="Vehicle Agent REST API",
    version="0.1.0",
    description=(
        "Consulta veículos fictícios, exporta resultados e expõe health check. "
        "A documentação interativa (Swagger UI) fica disponível em /docs."
    ),
    docs_url="/docs",
    openapi_url="/openapi.json",
    swagger_ui_parameters={
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "defaultModelsExpandDepth": 0,
    },
)


@app.on_event("startup")
def startup_event():
    ensure_seeded(200)


@app.post("/search", response_model=SearchResponse)
def search(filters: VehicleFilter) -> SearchResponse:
    with get_session() as session:
        return search_vehicles_with_context(session, filters)


@app.post("/export")
def export(filters: VehicleFilter, format: str = "csv"):
    with get_session() as session:
        response = search_vehicles_with_context(session, filters)

    try:
        export = export_search_results(response, format=format)  # type: ignore[arg-type]
    except ExportError as exc:  # pragma: no cover - error path
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    media_type = "text/csv" if format == "csv" else "application/octet-stream"
    return {
        "local_path": str(export.local_path),
        "metadata_path": str(export.metadata_path),
        "dataset_hash": export.dataset_hash,
        "s3_location": export.s3_location,
        "download_url": export.download_url,
        "format": format,
        "content_type": media_type,
    }


@app.get("/health")
def healthcheck():
    return {"status": "ok"}
