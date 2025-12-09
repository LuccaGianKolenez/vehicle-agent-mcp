from __future__ import annotations

import sys

from mcp.server.fastmcp import FastMCP

from src.db.seed import ensure_seeded
from src.db.session import get_session
from src.domain.schemas import VehicleFilter
from src.mcp_server.tools import search_vehicles_with_context
from src.utils.logging_conf import configure_logging
from dotenv import load_dotenv
load_dotenv()

configure_logging()

mcp = FastMCP("vehicle-search")


@mcp.tool()
def search_vehicles_tool(filters: dict) -> dict:
    vf = VehicleFilter.model_validate(filters)

    ensure_seeded(140)

    with get_session() as session:
        result = search_vehicles_with_context(session, vf)

    return result.model_dump()


def _print_instructions():
    print(
        "Este servidor MCP usa transporte STDIO e deve ser iniciado pelo client.\n"
        "Rode o agente:\n"
        "  poetry run python -m src.cli.main\n\n"
        "Ou rode apenas o seed:\n"
        "  poetry run python -m src.db.seed\n"
    )


if __name__ == "__main__":
    # Se está sendo executado diretamente no terminal, não tente rodar STDIO
    if sys.stdin.isatty():
        _print_instructions()
        raise SystemExit(0)

    mcp.run()
