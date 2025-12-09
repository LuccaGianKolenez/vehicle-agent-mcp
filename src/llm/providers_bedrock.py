from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from src.llm.base import Messages


class BedrockLLM:
    """LLM provider que usa AWS Bedrock Runtime."""

    def __init__(self, model: str | None = None, region: str | None = None):
        try:
            import boto3
        except ModuleNotFoundError as exc:  # pragma: no cover - optional dependency
            raise ValueError("boto3 é necessário para usar o provider Bedrock.") from exc

        self.model = model or "anthropic.claude-3-haiku-20240307-v1:0"
        self.client = boto3.client("bedrock-runtime", region_name=region)

    async def complete(self, messages: Messages) -> str:
        payload: Dict[str, Any] = {
            "modelId": self.model,
            "messages": messages,
            "inferenceConfig": {"maxTokens": 400, "temperature": 0.3},
        }

        response = await asyncio.to_thread(
            self.client.invoke_model, modelId=self.model, body=json.dumps(payload)
        )

        body = json.loads(response.get("body").read().decode("utf-8"))
        message = body.get("output", {}).get("message", {})
        content = message.get("content", [])
        if content and isinstance(content, list):
            text = content[0].get("text", "")
            if text:
                return str(text).strip()

        return ""
