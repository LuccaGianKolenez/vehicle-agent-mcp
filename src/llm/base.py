from __future__ import annotations

from typing import Any, Dict, List, Protocol

Message = Dict[str, Any]
Messages = List[Message]


class LLM(Protocol):
    async def complete(self, messages: Messages) -> str:
        ...
