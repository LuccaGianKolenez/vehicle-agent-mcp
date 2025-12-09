from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

from src.domain.enums import FuelType, Transmission, BodyType
from src.domain.schemas import AgentExtraction, VehicleFilter


def _user_texts(messages: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for m in messages:
        if m.get("role") == "user":
            out.append(str(m.get("content") or ""))
    return out


def _all_user_text(messages: List[Dict[str, Any]]) -> str:
    return " ".join(_user_texts(messages)).lower().strip()


def _extract_years(text: str) -> List[int]:
    # aceita 1950..2100
    years = re.findall(r"\b(19\d{2}|20\d{2}|2100)\b", text)
    ints = []
    for y in years:
        try:
            yi = int(y)
            if 1950 <= yi <= 2100:
                ints.append(yi)
        except Exception:
            pass
    return sorted(set(ints))


def _detect_brand(text: str) -> str | None:
    # Tolerância a abreviações/erros comuns no BR.
    brands = {
        # Japonesas
        "honda": "Honda",
        "toyota": "Toyota",
        "nissan": "Nissan",
        "mitsubishi": "Mitsubishi",
        "mitisubishi": "Mitsubishi",
        "mazda": "Mazda",
        "subaru": "Subaru",
        "suzuki": "Suzuki",
        "lexus": "Lexus",

        # Coreanas
        "hyundai": "Hyundai",
        "hyndai": "Hyundai",
        "hiunday": "Hyundai",
        "kia": "Kia",

        # Francesas
        "renault": "Renault",
        "peugeot": "Peugeot",
        "pgeuot": "Peugeot",
        "citroen": "Citroën",
        "citroën": "Citroën",
        "ds": "DS",

        # Italianas / Stellantis
        "fiat": "Fiat",
        "jeep": "Jeep",
        "alfa romeo": "Alfa Romeo",
        "alfaromeo": "Alfa Romeo",
        "ram": "RAM",

        # Alemãs
        "volkswagen": "Volkswagen",
        "volksvagen": "Volkswagen",
        "wolkswagen": "Volkswagen",
        "vw": "Volkswagen",
        "audi": "Audi",
        "bmw": "BMW",
        "mercedes": "Mercedes-Benz",
        "mercedes-benz": "Mercedes-Benz",
        "mercedes benz": "Mercedes-Benz",
        "mb": "Mercedes-Benz",
        "porsche": "Porsche",

        # Americanas
        "chevrolet": "Chevrolet",
        "chev": "Chevrolet",
        "gm": "Chevrolet",
        "ford": "Ford",
        "f0rd": "Ford",
        "dodge": "Dodge",
        "chrysler": "Chrysler",

        # Outras relevantes no BR
        "volvo": "Volvo",
        "land rover": "Land Rover",
        "landrover": "Land Rover",
        "jaguar": "Jaguar",

        # Chinesas em alta no BR
        "byd": "BYD",
        "gwm": "GWM",
        "great wall": "GWM",
        "greatwall": "GWM",
        "chery": "CAOA Chery",
        "caoa chery": "CAOA Chery",
        "jac": "JAC",
        "geely": "Geely",
    }

    t = text.lower().strip()

    # Siglas curtas: exigir palavra inteira para evitar falso positivo
    short_keys = {k for k in brands.keys() if len(k) <= 3 or " " not in k and k.isalpha() and k in {"vw", "gm", "mb", "ds", "ram", "byd", "gwm", "jac", "kia"}}

    # Primeiro tenta siglas com word-boundary
    for key in short_keys:
        pattern = rf"\b{re.escape(key)}\b"
        if re.search(pattern, t):
            return brands[key]

    # Depois tenta nomes longos por substring
    for key, brand in brands.items():
        if key in short_keys:
            continue
        if key in t:
            return brand

    return None



def _detect_model(text: str) -> str | None:
    # lista básica
    models = [
        "corolla", "yaris", "hilux", "rav4",
        "civic", "city", "hr-v", "hrv", "fit",
        "gol", "polo", "virtus", "t-cross", "tcross", "amarok",
        "onix", "cruze", "tracker", "s10",
        "argo", "cronos", "toro", "strada", "pulse",
        "hb20", "creta", "tucson",
        "kwid", "sandero", "duster",
        "versa", "kicks", "sentra",
        "renegade", "compass",
        "dolphin", "song plus", "seal",
    ]

    # tenta achar o primeiro modelo mencionado
    for m in models:
        if m in text:
            # normaliza capitalização simples
            return " ".join([p.capitalize() for p in m.split()])
    return None


def _detect_fuel(text: str) -> FuelType | None:
    if "diesel" in text:
        return FuelType.DIESEL
    if "eletric" in text or "elétric" in text:
        return FuelType.ELECTRIC
    if "hibrid" in text or "híbr" in text:
        return FuelType.HYBRID
    if "flex" in text or "etanol" in text:
        return FuelType.FLEX
    if "gasolina" in text:
        return FuelType.GASOLINE
    return None


def _detect_transmission(text: str) -> Transmission | None:
    if "cvt" in text:
        return Transmission.CVT
    if "manual" in text:
        return Transmission.MANUAL
    if "autom" in text or "automá" in text:
        return Transmission.AUTOMATIC
    return None


def _detect_body(text: str) -> BodyType | None:
    if "suv" in text:
        return BodyType.SUV
    if "sedan" in text:
        return BodyType.SEDAN
    if "hatch" in text or "hatchback" in text:
        return BodyType.HATCH
    if "pickup" in text or "picape" in text:
        return BodyType.PICKUP
    return None


def _extract_prices(text: str):
    """
    Heurística simples:
    - entende 'até 120 mil', '120k', 'R$ 150000', 'entre 80 e 120 mil'
    """
    norm = text.replace(".", "").replace(",", ".")
    nums = re.findall(r"\b(\d{2,6})(?:\s?k|\s?mil)?\b", norm)

    values = []
    for n in nums:
        try:
            v = int(n)
            # se texto contém "mil" perto, multiplica por 1000 quando fizer sentido
            values.append(v)
        except Exception:
            pass

    # tenta capturar padrões "até X"
    price_max = None
    if "até" in text:
        m = re.search(r"até\s+(\d{2,6})", norm)
        if m:
            try:
                price_max = int(m.group(1))
            except Exception:
                pass

    # ajuste para "mil"
    def adjust_for_mil(v: int) -> int:
        # 80 -> 80000 em contexto de preço de carro
        if v < 1000:
            return v * 1000
        return v

    values = [adjust_for_mil(v) for v in values]
    if price_max is not None:
        price_max = adjust_for_mil(price_max)

    # "entre X e Y"
    price_min = None
    if "entre" in text and " e " in text:
        m = re.search(r"entre\s+(\d{2,6})\s+e\s+(\d{2,6})", norm)
        if m:
            try:
                a = adjust_for_mil(int(m.group(1)))
                b = adjust_for_mil(int(m.group(2)))
                price_min, price_max = min(a, b), max(a, b)
            except Exception:
                pass

    return price_min, price_max


def _build_filters_from_messages(messages: List[Dict[str, Any]]) -> VehicleFilter:
    text = _all_user_text(messages)

    f = VehicleFilter()

    brand = _detect_brand(text)
    model = _detect_model(text)

    years = _extract_years(text)
    if len(years) == 1:
        f.year_min = years[0]
    elif len(years) >= 2:
        f.year_min = min(years)
        f.year_max = max(years)

    fuel = _detect_fuel(text)
    trans = _detect_transmission(text)
    body = _detect_body(text)

    price_min, price_max = _extract_prices(text)

    if brand:
        f.brand = brand
    if model:
        f.model = model
    if fuel:
        f.fuel_type = fuel
    if trans:
        f.transmission = trans
    if body:
        f.body_type = body
    if price_min is not None:
        f.price_min = price_min
    if price_max is not None:
        f.price_max = price_max

    return f


def _decide_next_step(f: VehicleFilter) -> AgentExtraction:
    """
    Decide se já dá para buscar ou se ainda falta 1 pergunta útil.
    Regra simples:
    - Se não temos nenhum sinal forte, pergunta marca/ano.
    - Se temos marca mas sem ano/combustível/carroceria/preço, pergunta refinamento.
    - Se temos pelo menos 2 sinais fortes, libera busca.
    """
    signals = 0
    if f.brand:
        signals += 1
    if f.model:
        signals += 1
    if f.year_min is not None or f.year_max is not None:
        signals += 1
    if f.fuel_type:
        signals += 1
    if f.body_type:
        signals += 1
    if f.transmission:
        signals += 1
    if f.price_min is not None or f.price_max is not None:
        signals += 1
    if f.max_mileage is not None:
        signals += 1

    if signals == 0:
        return AgentExtraction(
            filters=f,
            ready_to_search=False,
            next_question="Beleza! Você prefere alguma marca ou faixa de ano?",
            rationale="no strong signals yet",
        )

    # Com 1 sinal, pede o mais útil
    if signals == 1:
        if not f.brand:
            q = "Você tem alguma marca em mente?"
        elif f.year_min is None and f.year_max is None:
            q = "Qual faixa de ano você prefere?"
        elif not f.fuel_type:
            q = "Prefere qual combustível? Flex, gasolina, diesel, híbrido ou elétrico?"
        else:
            q = "Quer definir uma faixa de preço ou tipo de carroceria?"
        return AgentExtraction(
            filters=f,
            ready_to_search=False,
            next_question=q,
            rationale="only one signal",
        )

    # 2+ sinais -> pronto para buscar
    return AgentExtraction(
        filters=f,
        ready_to_search=True,
        next_question=None,
        rationale="enough signals to search",
    )


class NoneLLM:
    """
    Modo offline inteligente.
    Implementa a interface esperada pelo extractor:
    async complete(messages) -> str (JSON AgentExtraction)
    """

    async def complete(self, messages: List[Dict[str, Any]]) -> str:
        f = _build_filters_from_messages(messages)
        extraction = _decide_next_step(f)
        return extraction.model_dump_json()


@dataclass
class MockHTTPLLM:
    """
    Mock para testes/demo, compatível com a mesma heurística do NoneLLM,
    mas mantendo assinatura de provider configurável.
    """
    api_key: str | None = None
    model: str | None = None

    async def complete(self, messages: List[Dict[str, Any]]) -> str:
        f = _build_filters_from_messages(messages)
        extraction = _decide_next_step(f)
        extraction.rationale = "mock_http heuristic extraction"
        return extraction.model_dump_json()
class FakeLLM:
    """
    LLM determinístico para testes.

    Recebe uma lista de strings (JSONs) que serão retornadas
    em sequência a cada chamada de complete().
    """

    def __init__(self, scripted: list[str]):
        self.scripted = scripted
        self.i = 0

    async def complete(self, messages: List[Dict[str, Any]]) -> str:
        if self.i >= len(self.scripted):
            # fallback para heurística
            f = _build_filters_from_messages(messages)
            extraction = _decide_next_step(f)
            return extraction.model_dump_json()

        out = self.scripted[self.i]
        self.i += 1
        return out
