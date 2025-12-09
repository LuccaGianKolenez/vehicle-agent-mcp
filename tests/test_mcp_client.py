import pytest
from unittest.mock import AsyncMock

from src.mcp_client.client import VehicleSearchClient
from src.domain.schemas import VehicleFilter


@pytest.mark.asyncio
async def test_search_wraps_filters_and_parses_results():
    client = VehicleSearchClient()
    client.session = AsyncMock()

    filters = VehicleFilter(brand="Toyota", limit=1)

    vehicle = {
        "brand": "Toyota",
        "model": "Yaris",
        "year": 2020,
        "color": "Preto",
        "mileage_km": 12345,
        "price_brl": "45000",
        "fuel_type": "flex",
        "transmission": "automatic",
        "body_type": "hatch",
        "engine_displacement": 1.5,
        "doors": 4,
    }

    client.session.call_tool.return_value = type(
        "Response", (object,), {"content": [vehicle]}
    )()

    response = await client.search(filters)

    client.session.call_tool.assert_awaited_once_with(
        "search_vehicles_tool", {"filters": filters.model_dump()}
    )

    assert response.vehicles
    assert response.vehicles[0].brand == "Toyota"


def test_parse_tool_content_raises_on_error_text():
    client = VehicleSearchClient()

    class ErrorContent:
        text = "Error executing tool search_vehicles_tool: boom"

    with pytest.raises(ValueError):
        client._parse_tool_content([ErrorContent()])
