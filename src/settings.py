from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Tuple

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# settings.py está em /src
# parents[1] -> raiz do projeto
PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB = PROJECT_DIR / "data" / "vehicles.db"

_ENV_KEYS: Tuple[str, ...] = (
    "DB_URL",
    "DB_URL_LOCAL",
    "DB_URL_DOCKER",
    "LLM_PROVIDER",
    "LLM_API_KEY",
    "LLM_MODEL",
    "AWS_REGION",
    "AWS_EXPORT_BUCKET",
)
_cached_settings: Optional["Settings"] = None
_cached_signature: Optional[Tuple[Optional[str], ...]] = None


class Settings(BaseSettings):
    # Compatibilidade com .env usando DB_URL
    db_url: str = Field(
        default=f"sqlite:///{DEFAULT_DB}",
        # Prefer Docker when both local and docker URLs are present; DB_URL still overrides all.
        validation_alias=AliasChoices("DB_URL", "DB_URL_DOCKER", "DB_URL_LOCAL"),

    )

    # none | mock_http | openai | etc...
    llm_provider: str = Field(default="none", validation_alias="LLM_PROVIDER")
    llm_api_key: str | None = Field(default=None, validation_alias="LLM_API_KEY")
    llm_model: str | None = Field(default=None, validation_alias="LLM_MODEL")

    aws_region: str | None = Field(default=None, validation_alias="AWS_REGION")
    aws_export_bucket: str | None = Field(default=None, validation_alias="AWS_EXPORT_BUCKET")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="",
        extra="ignore",
        case_sensitive=False,
    )


def _env_signature() -> Tuple[Optional[str], ...]:
    """Representa o estado atual das variáveis de ambiente relevantes."""
    return tuple(os.getenv(key) for key in _ENV_KEYS)


def get_settings() -> Settings:
    """
    Factory resiliente a alterações de ambiente.

    O cache é invalidado automaticamente quando as variáveis de
    ambiente sensíveis (DB_URL/LLM_*) mudam, evitando a necessidade
    de limpeza manual em testes que usam monkeypatch.
    """
    global _cached_settings, _cached_signature

    signature = _env_signature()
    if _cached_settings is None or signature != _cached_signature:
        _cached_signature = signature
        _cached_settings = Settings()
    return _cached_settings


def reset_settings_cache() -> None:
    """
    Útil em testes quando você altera env vars manualmente.
    """
    global _cached_settings, _cached_signature
    _cached_settings = None
    _cached_signature = None
