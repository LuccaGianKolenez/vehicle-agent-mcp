from decimal import Decimal

from sqlalchemy import select

from src.db.seed import create_schema, seed
from src.db.session import get_session
from src.domain.models import Vehicle
from src.domain.schemas import VehicleFilter
from src.mcp_server.tools import search_vehicles


def test_search_by_brand_and_year(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    print(f"\n[SEARCH TEST] Using DB: {db_file}")

    print("[SEARCH TEST] Creating schema...")
    create_schema()

    print("[SEARCH TEST] Seeding 140 vehicles...")
    seed(140)

    with get_session() as session:
        any_brand = session.execute(select(Vehicle.brand).limit(1)).scalar_one()
        print("[SEARCH TEST] Picked brand from DB:", any_brand)

        filters = VehicleFilter(brand=any_brand, year_min=2015, year_max=2025, limit=20)
        print("[SEARCH TEST] Filters:", filters.model_dump())

        results = search_vehicles(session, filters)

    print("[SEARCH TEST] Results count:", len(results))
    if results:
        print("[SEARCH TEST] First result:", results[0].model_dump())

    assert results
    assert all(any_brand.lower() in r.brand.lower() for r in results)
    assert all(2015 <= r.year <= 2025 for r in results)

    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    create_schema()
    seed(140)

    with get_session() as session:
        any_brand = session.execute(select(Vehicle.brand).limit(1)).scalar_one()

        filters = VehicleFilter(brand=any_brand, year_min=2015, year_max=2025, limit=20)
        results = search_vehicles(session, filters)

    assert results
    assert all(any_brand.lower() in r.brand.lower() for r in results)
    assert all(2015 <= r.year <= 2025 for r in results)


def test_search_by_price_cap(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    print(f"\n[PRICE TEST] Using DB: {db_file}")

    create_schema()
    seed(140)

    with get_session() as session:
        filters = VehicleFilter(price_max=Decimal("70000"), limit=50)
        print("[PRICE TEST] Filters:", filters.model_dump())

        results = search_vehicles(session, filters)

    print("[PRICE TEST] Results count:", len(results))
    if results:
        print("[PRICE TEST] Max price in results:", max(r.price_brl for r in results))

    assert all(r.price_brl <= Decimal("70000") for r in results)

    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    create_schema()
    seed(140)

    with get_session() as session:
        filters = VehicleFilter(price_max=Decimal("70000"), limit=50)
        results = search_vehicles(session, filters)

    assert all(r.price_brl <= Decimal("70000") for r in results)
