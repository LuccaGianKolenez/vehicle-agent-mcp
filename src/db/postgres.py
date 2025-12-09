from __future__ import annotations

from contextlib import suppress

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


def _database_exists(conn, name: str) -> bool:
    return bool(
        conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        ).scalar()
    )


def _quoted_identifier(identifier: str) -> str:
    # Proteção contra nomes com caracteres especiais; Postgres trata aspas duplas
    escaped = identifier.replace("\"", "\"\"")
    return f'"{escaped}"'


def ensure_postgres_database(url: URL) -> None:
    """Create database if missing without requiring the caller to be superuser.

    The function connects to the maintenance DB (usually ``postgres``) to check
    if the target database exists. If it does not, it issues a CREATE DATABASE
    using an autocommit-capable connection, allowing first-run bootstrap in
    local environments or ephemeral CI runners without manual SQL steps.
    """

    if not url.drivername.startswith("postgresql"):
        return

    # Avoid recursive calls if someone already points to the maintenance DB
    target_db = url.database
    if not target_db or target_db == "postgres":
        return

    admin_url = url.set(database="postgres")
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)

    try:
        with engine.connect() as conn:
            if _database_exists(conn, target_db):
                return

            conn.execute(text(f"CREATE DATABASE {_quoted_identifier(target_db)}"))
    finally:
        with suppress(Exception):
            engine.dispose()
