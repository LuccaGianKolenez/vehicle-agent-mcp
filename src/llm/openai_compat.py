from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx

from .base import Messages


class OpenAICompatLLM:
    """
    Provider simples compatível com a interface LLM do projeto.

    Ele usa um endpoint estilo OpenAI Chat Completions.
    A ideia aqui é permitir que o avaliador configure uma chave
    e veja o agente funcionar com um LLM real, sem comprometer
    o modo offline padrão.

    Se você preferir outro provedor com API compatível, basta
    ajustar BASE_URL.
    """

    DEFAULT_MODEL = "gpt-5.1-codex"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 30.0,
    ):
        self.api_key = api_key or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("LLM_MODEL") or self.DEFAULT_MODEL
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        if not self.api_key:
            raise ValueError(
                "LLM_API_KEY/OPENAI_API_KEY não configurada para OpenAICompatLLM."
            )

    async def complete(self, messages: Messages) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            data: Dict[str, Any] = resp.json()

        # Resposta no formato clássico de Chat Completions
        return (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
