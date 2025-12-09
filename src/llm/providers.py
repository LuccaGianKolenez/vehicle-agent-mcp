from __future__ import annotations

from src.llm.fakes import NoneLLM, MockHTTPLLM
from src.llm.openai_compat import OpenAICompatLLM
from src.llm.providers_bedrock import BedrockLLM
from src.settings import get_settings


def get_llm():
    settings = get_settings()
    provider = (settings.llm_provider or "none").lower()

    if provider == "none":
        return NoneLLM()

    if provider == "mock_http":
        return MockHTTPLLM(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )

    if provider in {"openai", "openai_compat"}:
        return OpenAICompatLLM(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )

    if provider == "bedrock":
        return BedrockLLM(
            model=settings.llm_model,
            region=settings.aws_region,
        )

    # fallback seguro
    return NoneLLM()
