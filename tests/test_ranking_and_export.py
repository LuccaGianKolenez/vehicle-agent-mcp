import importlib.util
import os
from decimal import Decimal
from pathlib import Path

import json
import pytest

HAS_PANDAS = importlib.util.find_spec("pandas") is not None

from src.db.engine import get_engine
from src.db.session import get_session
from src.domain.enums import BodyType, FuelType, Transmission
from src.domain.models import Base, Vehicle
from src.domain.schemas import UserProfile, VehicleDTO, VehicleFilter
from src.mcp_server.tools import search_vehicles_with_context
from src.settings import reset_settings_cache
from src.utils.exporters import ExportError, as_rest_payload, export_search_results
from src.utils.ranking import rank_vehicles


def setup_module(module):
    os.environ["DB_URL"] = "sqlite:///:memory:"
    reset_settings_cache()
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(
            Vehicle.__table__.insert(),
            [
                {
                    "brand": "Honda",
                    "model": "Civic",
                    "year": 2022,
                    "color": "Preto",
                    "mileage_km": 15000,
                    "price_brl": Decimal("150000"),
                    "fuel_type": FuelType.GASOLINE,
                    "transmission": Transmission.CVT,
                    "body_type": BodyType.SEDAN,
                    "engine_displacement": 2.0,
                    "doors": 4,
                },
                {
                    "brand": "Toyota",
                    "model": "Corolla",
                    "year": 2022,
                    "color": "Branco",
                    "mileage_km": 12000,
                    "price_brl": Decimal("152000"),
                    "fuel_type": FuelType.HYBRID,
                    "transmission": Transmission.CVT,
                    "body_type": BodyType.SEDAN,
                    "engine_displacement": 2.0,
                    "doors": 4,
                },
            ],
        )


def test_rank_prefers_profile():
    vehicles = [
        VehicleDTO(
            brand="Honda",
            model="Civic",
            year=2022,
            color="Preto",
            mileage_km=15000,
            price_brl=Decimal("150000"),
            fuel_type=FuelType.GASOLINE,
            transmission=Transmission.CVT,
            body_type=BodyType.SEDAN,
            engine_displacement=2.0,
            doors=4,
        ),
        VehicleDTO(
            brand="Toyota",
            model="Corolla",
            year=2022,
            color="Branco",
            mileage_km=12000,
            price_brl=Decimal("152000"),
            fuel_type=FuelType.HYBRID,
            transmission=Transmission.CVT,
            body_type=BodyType.SEDAN,
            engine_displacement=2.0,
            doors=4,
        ),
    ]

    filters = VehicleFilter(user_profile=UserProfile(preferred_brands=["Honda"]))
    ranked = rank_vehicles(vehicles, filters)

    assert ranked[0].brand == "Honda"


def test_rest_payload_contains_ranking(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    filters = VehicleFilter(user_profile=UserProfile(preferred_brands=["Toyota"]))

    with get_session() as session:
        response = search_vehicles_with_context(session, filters)

    payload = as_rest_payload(response)
    assert payload["meta"]["ranking_strategy"] is not None
    assert payload["meta"]["count"] == len(payload["results"])


@pytest.mark.skipif(not HAS_PANDAS, reason="Dependências de exportação não instaladas.")
def test_export_creates_csv(tmp_path):
    vehicles = [
        VehicleDTO(
            brand="Honda",
            model="Civic",
            year=2022,
            color="Preto",
            mileage_km=15000,
            price_brl=Decimal("150000"),
            fuel_type=FuelType.GASOLINE,
            transmission=Transmission.CVT,
            body_type=BodyType.SEDAN,
            engine_displacement=2.0,
            doors=4,
        )
    ]
    response = type(
        "DummyResponse",
        (),
        {
            "vehicles": vehicles,
            "applied_filters": VehicleFilter(),
            "ranking_strategy": "semantic-preferences",
        },
    )()

    path = Path(tmp_path / "out.csv")
    exported = export_search_results(response, target=path, format="csv")
    assert exported.local_path.exists()
    metadata = json.loads((exported.metadata_path).read_text())
    assert metadata["rows"] == 1
    assert len(metadata["dataset_hash"]) > 10


def test_export_without_results_raises():
    response = type(
        "DummyResponse",
        (),
        {
            "vehicles": [],
            "applied_filters": VehicleFilter(),
            "ranking_strategy": None,
        },
    )()

    with pytest.raises(ExportError):
        export_search_results(response)
