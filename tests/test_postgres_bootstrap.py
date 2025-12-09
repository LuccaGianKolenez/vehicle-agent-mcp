from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from sqlalchemy.engine import URL

from src.db.postgres import ensure_postgres_database


@dataclass
class DummyResult:
    value: Any

    def scalar(self) -> Any:  # pragma: no cover - trivial
        return self.value


@dataclass
class DummyConnection:
    exists: bool
    executed: list[tuple[Any, Any]] = field(default_factory=list)

    def execute(self, stmt, params=None):
        self.executed.append((stmt, params))
        if "pg_database" in str(stmt):
            return DummyResult(1 if self.exists else None)
        return DummyResult(None)


class DummyEngine:
    def __init__(self, exists: bool, seen_urls: list[str]):
        self.exists = exists
        self.connect_calls: list[DummyConnection] = []
        self.disposed = False
        self.seen_urls = seen_urls

    def connect(self):
        engine = self

        class _Ctx:
            def __enter__(self_inner):
                conn = DummyConnection(engine.exists)
                engine.connect_calls.append(conn)
                return conn

            def __exit__(self_inner, exc_type, exc, tb):
                return False

        return _Ctx()

    def dispose(self):  # pragma: no cover - trivial
        self.disposed = True


@pytest.fixture
def url():
    return URL.create(
        "postgresql+psycopg",
        username="postgres",
        password="postgres",
        host="localhost",
        port=5432,
        database="vehicles",
    )


def test_creates_database_when_missing(monkeypatch, url):
    seen_urls: list[str] = []
    dummy_engine = DummyEngine(exists=False, seen_urls=seen_urls)

    def fake_create_engine(target_url, **kwargs):
        seen_urls.append(str(target_url))
        return dummy_engine

    monkeypatch.setattr("src.db.postgres.create_engine", fake_create_engine)

    ensure_postgres_database(url)

    assert seen_urls[-1].endswith("/postgres"), "Deve conectar na base de manutenção"
    assert dummy_engine.connect_calls, "Deve abrir conexão para checar/criar database"

    executed = dummy_engine.connect_calls[0].executed
    assert any("pg_database" in str(stmt) for stmt, _ in executed)
    assert any("CREATE DATABASE \"vehicles\"" in str(stmt) for stmt, _ in executed)


def test_skips_creation_when_exists(monkeypatch, url):
    dummy_engine = DummyEngine(exists=True, seen_urls=[])

    def fake_create_engine(*args, **kwargs):
        return dummy_engine

    monkeypatch.setattr("src.db.postgres.create_engine", fake_create_engine)

    ensure_postgres_database(url)

    executed = dummy_engine.connect_calls[0].executed
    assert len(executed) == 1
    assert any("pg_database" in str(stmt) for stmt, _ in executed)
    assert not any("CREATE DATABASE" in str(stmt) for stmt, _ in executed)


def test_noop_on_maintenance_db(monkeypatch):
    call_count = 0

    def fake_create_engine(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise AssertionError("Não deveria conectar ao Postgres")

    monkeypatch.setattr("src.db.postgres.create_engine", fake_create_engine)

    maintenance_url = URL.create("postgresql+psycopg", host="localhost", database="postgres")
    ensure_postgres_database(maintenance_url)

    assert call_count == 0
