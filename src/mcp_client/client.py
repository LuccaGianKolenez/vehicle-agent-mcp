from __future__ import annotations

import asyncio
import json
import sys
from contextlib import AsyncExitStack
from typing import Optional, Any
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from src.domain.schemas import SearchResponse, VehicleFilter, VehicleDTO


class VehicleSearchClient:
    """
    Cliente MCP via STDIO.

    - Sobe o servidor como módulo (-m) para garantir que o pacote `src` seja resolvido corretamente.
    - Faz parsing robusto de retorno do MCP (string, list[dict], list[TextContent]).
    """

    def __init__(self, server_module: str = "src.mcp_server.server"):
        self.server_module = server_module
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self._stdio = None
        self._write = None

    async def __aenter__(self):
        env = dict(os.environ)
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", self.server_module],
            env=env,
        )

        stdio_transport = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        self._stdio, self._write = stdio_transport

        self.session = await self.exit_stack.enter_async_context(
            ClientSession(self._stdio, self._write)
        )
        await self.session.initialize()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            await self.exit_stack.aclose()
        except asyncio.CancelledError:
            # Permite encerramento gracioso quando o usuário interrompe o programa
            pass

    def _parse_tool_content(self, content: Any):
        # vazio -> nenhum resultado
        if content is None:
            return []

        # lista (TextContent ou dict)
        if isinstance(content, list):
            if not content:
                return []

            first = content[0]

            # TextContent-like do MCP
            if hasattr(first, "text"):
                text = "".join(
                    [c.text for c in content if hasattr(c, "text")]
                ).strip()

                if not text:
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError as exc:
                        raise ValueError(text) from exc

                try:
                    return json.loads(text)
                except json.JSONDecodeError as exc:
                    raise ValueError(text) from exc

            # lista de dict já pronta
            if all(isinstance(i, dict) for i in content):
                return content

            # fallback saudável
            return content

        # dict pronto
        if isinstance(content, dict):
            return content

        # string JSON
        if isinstance(content, str):
            text = content.strip()
            if not text:
                return []
            try:
                return json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(text) from exc

        # fallback
        raise TypeError(f"Unexpected tool response content type: {type(content)}")

    async def search(self, filters: VehicleFilter) -> SearchResponse:
        if not self.session:
            raise RuntimeError("Client session not initialized")

        # Confirme o nome da tool no servidor.
        # Se no server você registrou "search_vehicles", troque aqui.
        res = await self.session.call_tool(
            "search_vehicles_tool",
            {"filters": filters.model_dump()},
        )

        data = self._parse_tool_content(res.content)

        if isinstance(data, dict) and "vehicles" in data:
            return SearchResponse.model_validate(data)

        if isinstance(data, list):
            vehicles = [VehicleDTO.model_validate(item) for item in data]
            return SearchResponse(vehicles=vehicles)

        raise TypeError("Tool response JSON is not a list or dict with vehicles")


async def _main():
    f = VehicleFilter(brand="Honda", year_min=2018, year_max=2023, limit=5)

    async with VehicleSearchClient() as c:
        res = await c.search(f)

    for v in res.vehicles:
        print(v.model_dump())


if __name__ == "__main__":
    asyncio.run(_main())
