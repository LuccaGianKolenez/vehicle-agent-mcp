from decimal import Decimal

import pytest

from src.cli.parsers import (
    detect_brand,
    detect_model,
    has_vehicle_intent,
    is_skip,
    mentions_non_car_product,
    parse_price_cap,
    parse_year_range,
)
from src.domain.schemas import VehicleFilter
from src.db.seed import create_schema, seed
from src.db.session import get_session
from src.mcp_server.tools import (
    _closest_in_db,
    search_vehicles,
    search_vehicles_with_context,
)
from src.settings import reset_settings_cache


@pytest.fixture(scope="module")
def seeded_db(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "vehicles.db"
    reset_settings_cache()
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DB_URL", f"sqlite:///{db_file}")
        create_schema()
        seed(160)
        yield db_file
    reset_settings_cache()


@pytest.fixture()
def session(seeded_db):
    with get_session() as sess:
        yield sess


def test_vehicle_filter_swaps_year_bounds():
    vf = VehicleFilter(year_min=2025, year_max=2020)
    assert vf.year_min == 2020 and vf.year_max == 2025


def test_vehicle_filter_swaps_price_bounds():
    vf = VehicleFilter(price_min=Decimal("90000"), price_max=Decimal("10000"))
    assert vf.price_min == Decimal("10000") and vf.price_max == Decimal("90000")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2000 a 2010", (2000, 2010)),
        ("2020", (2020, 2020)),
        ("2015 -", (2015, None)),
    ],
)
def test_parse_year_range_variants(text, expected):
    assert parse_year_range(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("até 70.000", Decimal("70000")),
        ("R$ 55.500", Decimal("55500")),
        ("30 mil", Decimal("30000")),
    ],
)
def test_parse_price_cap_formats(text, expected):
    assert parse_price_cap(text) == expected


def test_detect_brand_alias_and_fuzzy():
    assert detect_brand("quero um VW") == "Volkswagen"
    assert detect_brand("Toyotta") == "Toyota"


def test_detect_model_alias_and_fuzzy():
    assert detect_model("gosto do polo") == "Polo"
    assert detect_model("cruzee") == "Cruze"


def test_detect_model_ignores_year_and_price_tokens():
    assert detect_model("2015 a 2022") is None
    assert detect_model("ate 120000") is None
    assert detect_model("2015 a 2022", brand="Volkswagen") is None


@pytest.mark.parametrize(
    "text",
    ["tanto faz", "qualquer um"],
)
def test_is_skip_words(text):
    assert is_skip(text)


def test_mentions_non_car_product_and_intent_flags():
    assert mentions_non_car_product("quero uma moto")
    assert has_vehicle_intent("um carro 2020")
    assert has_vehicle_intent("marca Honda")


def test_closest_in_db_requires_similarity(session):
    assert _closest_in_db(session, None, None) is None  # type: ignore[arg-type]
    assert _closest_in_db(session, None, "something") is None  # type: ignore[arg-type]


def test_search_vehicles_basic_filters_respected(session):
    filters = VehicleFilter(brand="Toyota", year_min=2015, year_max=2023, limit=5)
    results = search_vehicles(session, filters)
    assert results
    assert all(r.brand == "Toyota" for r in results)
    assert all(2015 <= r.year <= 2023 for r in results)


def test_search_with_context_exact_match_has_no_note(session):
    filters = VehicleFilter(brand="Honda", price_max=Decimal("500000"), limit=5)
    resp = search_vehicles_with_context(session, filters)
    assert resp.vehicles
    assert resp.note is None
    assert resp.applied_filters.brand == "Honda"


def test_search_with_context_brand_relaxation_note(session):
    filters = VehicleFilter(brand="Hunda", model="Civicc", limit=3)
    resp = search_vehicles_with_context(session, filters)
    assert resp.vehicles
    assert resp.note
    assert "sugeri" in resp.note or "Troquei" in resp.note
    # pode vir ajustado ou cair no fallback geral
    assert resp.applied_filters.brand in {None, "Honda", "Hyundai", "Kia", "Toyota"}


def test_search_with_context_price_relaxation_note(session):
    filters = VehicleFilter(brand="Toyota", price_max=Decimal("1000"), limit=4)
    resp = search_vehicles_with_context(session, filters)
    assert resp.vehicles
    assert resp.note
    assert "não havia veículos".lower() in resp.note.lower()
    assert resp.applied_filters.price_max is None
    assert resp.applied_filters.price_min is None


def test_search_with_context_general_fallback_note(session):
    filters = VehicleFilter(brand="MarcaInexistente", model="ModeloX", price_max=Decimal("1"), limit=2)
    resp = search_vehicles_with_context(session, filters)
    assert resp.vehicles
    assert resp.note
    assert "gerais" in resp.note.lower()


def test_search_vehicles_uses_fuzzy_brand_when_needed(session):
    filters = VehicleFilter(brand="Fiatt", limit=5)
    results = search_vehicles(session, filters)
    assert results
    assert any(r.brand == "Fiat" for r in results)


def test_search_vehicles_falls_back_to_any_when_empty(session):
    filters = VehicleFilter(brand="Inexistente", model="Nada", price_max=Decimal("1"), limit=3)
    results = search_vehicles(session, filters)
    assert results
    assert len(results) <= 3


def test_price_relaxation_returns_sorted_by_distance(session):
    filters = VehicleFilter(price_max=Decimal("1000"), limit=6)
    resp = search_vehicles_with_context(session, filters)
    assert resp.vehicles
    prices = [v.price_brl for v in resp.vehicles]
    assert prices == sorted(prices, key=lambda p: abs(p - Decimal("1000")))[: len(prices)]


def test_notes_surfaces_adjusted_filters(session):
    filters = VehicleFilter(brand="Mercedess", model="GLAA", limit=2)
    resp = search_vehicles_with_context(session, filters)
    assert resp.applied_filters.brand in {None, "Mercedes-Benz", "BMW", "Audi"}
    if resp.note:
        assert "mais próximo" in resp.note or "sugeri" in resp.note


def test_price_tolerance_and_brand_relaxation(session):
    filters = VehicleFilter(brand="MarcaInexistente", price_max=Decimal("64000"), limit=3)
    resp = search_vehicles_with_context(session, filters)

    assert resp.vehicles
    assert resp.applied_filters.brand is None
    assert any(Decimal("57600") <= v.price_brl <= Decimal("70400") for v in resp.vehicles)
    assert resp.note and "tolerância" in resp.note.lower()


def test_search_with_context_preserves_limit(session):
    filters = VehicleFilter(limit=7)
    resp = search_vehicles_with_context(session, filters)
    assert len(resp.vehicles) <= 7


@pytest.mark.parametrize(
    "text",
    [
        "quero qualquer carro",  # generic intent
        "preciso de um sedan 2018",  # body + year
        "busco onix flex",  # model + fuel
        "gosto de SUV da toyta",  # fuzzy brand
    ],
)
def test_has_vehicle_intent_varied_inputs(text):
    assert has_vehicle_intent(text)
