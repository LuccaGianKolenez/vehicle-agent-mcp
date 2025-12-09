from decimal import Decimal

from sqlalchemy import select

from src.db.seed import ensure_seeded, create_schema, seed
from src.db.session import get_session
from src.domain.models import Vehicle
from src.domain.schemas import VehicleFilter
from src.mcp_server.tools import search_vehicles_with_context
from src.settings import reset_settings_cache


def test_search_with_context_returns_results(tmp_path, monkeypatch):
    db_file = tmp_path / "context.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")
    reset_settings_cache()

    # Popula uma base dedicada para o teste.
    create_schema()
    seed(240)

    filters = VehicleFilter(brand="Toyota", price_max=Decimal("50000"), limit=5)

    with get_session() as session:
        response = search_vehicles_with_context(session, filters)

    assert response.vehicles
    assert response.applied_filters is not None
    assert all(v.brand == "Toyota" for v in response.vehicles)
    assert all(v.price_brl <= Decimal("50000") for v in response.vehicles)


def test_ensure_seeded_idempotent(tmp_path, monkeypatch):
    db_file = tmp_path / "idempotent.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")
    reset_settings_cache()

    ensure_seeded(80)
    with get_session() as session:
        first_count = session.execute(select(Vehicle.id)).all()

    # Segunda chamada não deve duplicar dados.
    ensure_seeded(80)
    with get_session() as session:
        second_count = session.execute(select(Vehicle.id)).all()

    assert len(first_count) == len(second_count)
