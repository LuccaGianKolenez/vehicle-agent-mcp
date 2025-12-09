from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.pool import QueuePool, StaticPool

from src.settings import get_settings
from .postgres import ensure_postgres_database


_engine_cache: Engine | None = None
_engine_signature: tuple[str, bool] | None = None


def _ensure_sqlite_dir(db_url: str) -> None:
    url = make_url(db_url)
    if url.drivername != "sqlite" or url.database in {None, ":memory:"}:
        return

    db_path = Path(url.database).expanduser().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)


def _build_engine(db_url: str, *, echo: bool) -> Engine:
    url = make_url(db_url)
    _ensure_sqlite_dir(db_url)

    if url.drivername.startswith("postgresql"):
        ensure_postgres_database(url)
        return create_engine(
            url,
            echo=echo,
            future=True,
            poolclass=QueuePool,
            pool_size=5,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=1800,
            pool_pre_ping=True,
            pool_use_lifo=True,
            connect_args={
                "connect_timeout": 5,
                # Garantia de timezone consistente em logs e cálculo de datas
                "options": "-c timezone=UTC -c statement_timeout=5000",
            },
        )

    if url.drivername.startswith("sqlite"):
        connect_args = {"check_same_thread": False} if url.database != ":memory:" else {}
        poolclass = StaticPool if url.database in {None, ":memory:"} else QueuePool
        return create_engine(
            db_url,
            echo=echo,
            future=True,
            pool_pre_ping=True,
            connect_args=connect_args,
            poolclass=poolclass,
        )

    return create_engine(
        db_url,
        echo=echo,
        future=True,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_recycle=1800,
        pool_pre_ping=True,
    )


def get_engine(echo: bool = False) -> Engine:
    settings = get_settings()
    global _engine_cache, _engine_signature

    signature = (settings.db_url, echo)
    if _engine_cache is None or signature != _engine_signature:
        if _engine_cache is not None:
            _engine_cache.dispose()
        _engine_cache = _build_engine(settings.db_url, echo=echo)
        _engine_signature = signature

    return _engine_cache
