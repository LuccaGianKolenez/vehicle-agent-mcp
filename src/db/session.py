from __future__ import annotations

from contextlib import contextmanager
from sqlalchemy.orm import sessionmaker, Session

from .engine import get_engine


_SessionFactory: sessionmaker | None = None


def _session_factory():
    global _SessionFactory
    engine = get_engine()
    if _SessionFactory is None or _SessionFactory.kw.get("bind") is not engine:
        _SessionFactory = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            future=True,
        )
    return _SessionFactory


@contextmanager
def get_session() -> Session:
    SessionLocal = _session_factory()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
