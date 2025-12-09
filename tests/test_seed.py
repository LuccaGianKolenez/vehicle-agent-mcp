from sqlalchemy import select, func

from src.db.seed import create_schema, seed
from src.domain.models import Vehicle
from src.db.session import get_session
from src.settings import reset_settings_cache


def test_seed_inserts_100_plus(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    print(f"\n[SEED TEST] Using DB: {db_file}")

    print("[SEED TEST] Creating schema...")
    create_schema()

    print("[SEED TEST] Seeding 140 vehicles...")
    seed(140)

    with get_session() as session:
        count = session.execute(select(func.count(Vehicle.id))).scalar_one()

    print(f"[SEED TEST] Inserted rows: {count}")

    assert count >= 100

    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")

    create_schema()
    seed(140)

    with get_session() as session:
        count = session.execute(select(func.count(Vehicle.id))).scalar_one()

    assert count >= 100


def test_ensure_seeded_creates_sqlite_path(tmp_path, monkeypatch):
    db_file = tmp_path / "default.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{db_file}")
    reset_settings_cache()

    # Deve criar diretório, schema e popular com dados.
    create_schema()
    seed(120)

    assert db_file.exists()

    with get_session() as session:
        count = session.execute(select(func.count(Vehicle.id))).scalar_one()

    assert count > 0
