from src.db.quality import build_quality_metrics, fetch_vehicles_dataframe
from src.db.seed import create_schema, seed
from src.db.session import get_session
from src.domain.enums import BodyType, FuelType, Transmission
from src.domain.models import Vehicle
from src.utils.dataset_hash import hash_record


def _setup_db(tmp_path, monkeypatch):
    db_file = tmp_path / "quality.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")
    create_schema()
    seed(30)
    return db_file


def test_quality_metrics_flag_invalid_and_duplicate(tmp_path, monkeypatch):
    _setup_db(tmp_path, monkeypatch)

    with get_session() as session:
        invalid = Vehicle(
            brand="Future",
            model="EV",
            year=2030,
            engine_displacement=0.0,
            fuel_type=FuelType.ELECTRIC,
            color="Azul",
            mileage_km=-10,
            doors=4,
            transmission=Transmission.MANUAL,
            body_type=BodyType.HATCH,
            price_brl=-1,
            source="test",
            row_hash="invalid",
        )
        duplicate_payload = {
            "brand": "Toyota",
            "model": "Yaris",
            "year": 2015,
            "engine_displacement": 1.3,
            "fuel_type": FuelType.FLEX,
            "color": "Prata",
            "mileage_km": 110_000,
            "doors": 4,
            "transmission": Transmission.CVT,
            "body_type": BodyType.HATCH,
            "price_brl": 45_000,
            "source": "fixture",
        }
        duplicate_hash = hash_record(duplicate_payload)
        dup1 = Vehicle(**duplicate_payload, row_hash=duplicate_hash)
        dup2 = Vehicle(**duplicate_payload, row_hash=duplicate_hash)
        session.add_all([invalid, dup1, dup2])
        session.commit()

        df = fetch_vehicles_dataframe(session)

    metrics = build_quality_metrics(df)
    assert metrics.total_rows >= 33
    assert metrics.invalid_rows >= 1
    assert metrics.duplicate_rows >= 2
    assert metrics.dataset_hash


def test_dataset_hash_changes_with_content(tmp_path, monkeypatch):
    _setup_db(tmp_path, monkeypatch)
    with get_session() as session:
        base_df = fetch_vehicles_dataframe(session)
    base_metrics = build_quality_metrics(base_df)

    with get_session() as session:
        session.add(
            Vehicle(
                brand="Audit",
                model="Trace",
                year=2020,
                engine_displacement=1.0,
                fuel_type=FuelType.FLEX,
                color="Preto",
                mileage_km=10_000,
                doors=4,
                transmission=Transmission.AUTOMATIC,
                body_type=BodyType.SEDAN,
                price_brl=75_000,
                source="test",
                row_hash="audit",
            )
        )
        session.commit()

    with get_session() as session:
        updated_df = fetch_vehicles_dataframe(session)

    updated_metrics = build_quality_metrics(updated_df)

    assert base_metrics.dataset_hash != updated_metrics.dataset_hash
