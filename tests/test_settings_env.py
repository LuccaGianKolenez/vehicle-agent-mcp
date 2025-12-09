from __future__ import annotations

import os

from src.settings import get_settings, reset_settings_cache


def setup_function() -> None:  # noqa: D103 - pytest hook
    reset_settings_cache()
    for key in ("DB_URL", "DB_URL_LOCAL", "DB_URL_DOCKER"):
        os.environ.pop(key, None)


def test_prefers_db_url_over_local_and_docker(monkeypatch):
    monkeypatch.setenv("DB_URL_LOCAL", "sqlite:////tmp/local.db")
    monkeypatch.setenv("DB_URL_DOCKER", "postgresql+psycopg://postgres:postgres@db:5432/vehicles")
    monkeypatch.setenv("DB_URL", "sqlite:////tmp/override.db")

    settings = get_settings()

    assert settings.db_url == "sqlite:////tmp/override.db"


def test_uses_local_when_no_db_url(monkeypatch):
    monkeypatch.setenv("DB_URL_LOCAL", "sqlite:////tmp/local.db")
    monkeypatch.delenv("DB_URL", raising=False)
    monkeypatch.delenv("DB_URL_DOCKER", raising=False)

    settings = get_settings()

    assert settings.db_url == "sqlite:////tmp/local.db"


def test_uses_docker_when_only_docker_set(monkeypatch):
    monkeypatch.setenv("DB_URL_DOCKER", "postgresql+psycopg://postgres:postgres@db:5432/vehicles")
    monkeypatch.delenv("DB_URL", raising=False)
    monkeypatch.delenv("DB_URL_LOCAL", raising=False)

    settings = get_settings()

    assert settings.db_url.startswith("postgresql+psycopg://postgres:postgres@db:5432/vehicles")

def test_prefers_docker_over_local_when_both_present(monkeypatch):
    monkeypatch.setenv("DB_URL_LOCAL", "sqlite:////tmp/local.db")
    monkeypatch.setenv("DB_URL_DOCKER", "postgresql+psycopg://postgres:postgres@db:5432/vehicles")
    monkeypatch.delenv("DB_URL", raising=False)

    settings = get_settings()

    assert settings.db_url.startswith("postgresql+psycopg://postgres:postgres@db:5432/vehicles")

