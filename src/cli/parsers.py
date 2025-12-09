from __future__ import annotations

import difflib
import re
import unicodedata
from decimal import Decimal
from typing import Iterable, Optional, Tuple

from src.domain.enums import BodyType, FuelType, Transmission
from src.domain.schemas import VehicleFilter

BRAND_ALIASES = {
    "honda": "Honda",
    "toyota": "Toyota",
    "fiat": "Fiat",
    "chevrolet": "Chevrolet",
    "gm": "Chevrolet",
    "volkswagen": "Volkswagen",
    "vw": "Volkswagen",
    "byd": "BYD",
    "jeep": "Jeep",
    "hyundai": "Hyundai",
    "hyndai": "Hyundai",
    "nissan": "Nissan",
    "renault": "Renault",
    "ford": "Ford",
    "peugeot": "Peugeot",
    "citroën": "Citroën",
    "citroen": "Citroën",
    "audi": "Audi",
    "bmw": "BMW",
    "mercedes": "Mercedes-Benz",
    "mercedes-benz": "Mercedes-Benz",
    "kia": "Kia",
}

# Modelos e marcas servem de base para matching aproximado (inclusive com typos)
MODEL_CATALOG: dict[str, set[str]] = {
    "Toyota": {"Corolla", "Yaris", "Hilux", "RAV4"},
    "Honda": {"Civic", "City", "HR-V", "Fit"},
    "Volkswagen": {"Gol", "Polo", "Virtus", "T-Cross", "Amarok"},
    "Chevrolet": {"Onix", "Cruze", "Tracker", "S10"},
    "Fiat": {"Argo", "Cronos", "Toro", "Strada", "Pulse"},
    "Hyundai": {"HB20", "Creta", "Tucson"},
    "Renault": {"Kwid", "Sandero", "Duster"},
    "Nissan": {"Versa", "Kicks", "Sentra"},
    "Jeep": {"Renegade", "Compass"},
    "BYD": {"Dolphin", "Song Plus", "Seal"},
    "Ford": {"Fiesta", "Ranger", "Territory"},
    "Peugeot": {"208", "2008"},
    "Citroën": {"C4 Cactus"},
    "Audi": {"A3", "Q3"},
    "BMW": {"320i", "X1"},
    "Mercedes-Benz": {"C200", "GLA"},
    "Kia": {"Sportage", "Cerato"},
}
MODEL_ALIASES = {m.lower(): m for models in MODEL_CATALOG.values() for m in models}

FUEL_ALIASES = {
    "flex": FuelType.FLEX,
    "gasolina": FuelType.GASOLINE,
    "gasoline": FuelType.GASOLINE,
    "diesel": FuelType.DIESEL,
    "elétrico": FuelType.ELECTRIC,
    "eletrico": FuelType.ELECTRIC,
    "electric": FuelType.ELECTRIC,
    "híbrido": FuelType.HYBRID,
    "hibrido": FuelType.HYBRID,
    "hybrid": FuelType.HYBRID,
}

TRANSMISSION_ALIASES = {
    "auto": Transmission.AUTOMATIC,
    "automatica": Transmission.AUTOMATIC,
    "automática": Transmission.AUTOMATIC,
    "automatic": Transmission.AUTOMATIC,
    "automatico": Transmission.AUTOMATIC,
    "automático": Transmission.AUTOMATIC,
    "manual": Transmission.MANUAL,
    "cvt": Transmission.CVT,
    "dct": Transmission.DCT,
}

BODY_ALIASES = {
    "suv": BodyType.SUV,
    "hatch": BodyType.HATCH,
    "sedan": BodyType.SEDAN,
    "sedã": BodyType.SEDAN,
    "pick-up": BodyType.PICKUP,
    "pickup": BodyType.PICKUP,
    "picape": BodyType.PICKUP,
    "perua": BodyType.WAGON,
    "wagon": BodyType.WAGON,
}

COLOR_KEYWORDS = {
    "preto": "Preto",
    "preta": "Preto",
    "branco": "Branco",
    "branca": "Branco",
    "prata": "Prata",
    "cinza": "Cinza",
    "azul": "Azul",
    "vermelho": "Vermelho",
    "vermelha": "Vermelho",
    "verde": "Verde",
    "marrom": "Marrom",
}

SKIP_WORDS = {
    "tanto faz", "qualquer", "qualquer um", "nao sei", "não sei",
    "sem preferência", "indiferente"
}

NON_CAR_KEYWORDS = {
    "moto", "motocicleta", "bicicleta", "bike", "patinete", "barco", "caminhao",
    "caminhão", "lancha", "quadriciclo", "onibus", "ônibus", "van", "caminhonete",
    "scooter",
}


def is_skip(text: str) -> bool:
    t = text.strip().lower()
    return t in SKIP_WORDS


def mentions_non_car_product(text: str) -> bool:
    t = normalize(text)
    return any(re.search(rf"\b{re.escape(word)}\b", t) for word in NON_CAR_KEYWORDS)


def has_vehicle_intent(text: str) -> bool:
    t = normalize(text)
    if re.search(r"\bcarro[s]?\b|autom[oó]vel", t):
        return True

    if detect_brand(t) or detect_model(t):
        return True

    if re.search(r"\b(\d{4})\b", t):
        return True

    return False


def normalize(text: str) -> str:
    return text.strip().lower()


def detect_brand(text: str) -> Optional[str]:
    t = normalize(text)
    for k, v in BRAND_ALIASES.items():
        if re.search(rf"\b{re.escape(k)}\b", t):
            return v

    # fuzzy brand lookup (typos ou grafias parecidas)
    names = list(BRAND_ALIASES.values())
    closest = _closest_token(t.split(), names)
    return closest


def detect_fuel(text: str) -> Optional[FuelType]:
    t = normalize(text)
    for k, v in FUEL_ALIASES.items():
        if re.search(rf"\b{re.escape(k)}\b", t):
            return v
    return None


def detect_transmission(text: str) -> Optional[Transmission]:
    t = normalize(text)
    for k, v in TRANSMISSION_ALIASES.items():
        if re.search(rf"\b{re.escape(k)}\b", t):
            return v
    return None


def detect_body_type(text: str) -> Optional[BodyType]:
    t = normalize(text)
    for k, v in BODY_ALIASES.items():
        if re.search(rf"\b{re.escape(k)}\b", t):
            return v
    return None


def detect_color(text: str) -> Optional[str]:
    t = normalize(text)
    for k, v in COLOR_KEYWORDS.items():
        if re.search(rf"\b{re.escape(k)}\b", t):
            return v
    return None


def detect_model(text: str, *, brand: str | None = None) -> Optional[str]:
    t = normalize(text)

    # Match direto por alias
    for alias, proper in MODEL_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", t):
            # se houver marca, prioriza apenas modelos daquela marca
            if not brand or proper in MODEL_CATALOG.get(brand, set()):
                return proper

    # Restrito à marca quando possível, senão considera todos
    candidates = (
        MODEL_CATALOG.get(brand, set())
        if brand in MODEL_CATALOG
        else MODEL_ALIASES.values()
    )

    closest = _closest_token(t.split(), candidates)
    return closest


def _year_from_token(tok: str) -> Optional[int]:
    # aceita 2000, 2.000, 2 000, 2.011 etc
    digits = re.sub(r"\D", "", tok)
    if len(digits) == 4:
        y = int(digits)
        if 1900 <= y <= 2100:
            return y
    return None


def parse_year_range(text: str) -> Tuple[Optional[int], Optional[int]]:
    t = normalize(text)

    # padrões de range: "2000 a 2010", "2000 - 2010", "2.000 a 2.010", "2019 e 2022"
    m = re.search(r"(\d[\d\.\s]{2,})\s*(a|até|ate|–|—|-|e)\s*(\d[\d\.\s]{2,})", t)
    if m:
        y1 = _year_from_token(m.group(1))
        y2 = _year_from_token(m.group(3))
        if y1 and y2:
            return (min(y1, y2), max(y1, y2))

    # aberto: "2000-" ou "2000 -"
    m = re.search(r"(\d[\d\.\s]{2,})\s*-\s*$", t)
    if m:
        y1 = _year_from_token(m.group(1))
        if y1:
            return (y1, None)

    # ano único: "2008", "2.008"
    m = re.search(r"\b\d[\d\.\s]{2,}\b", t)
    if m:
        y = _year_from_token(m.group(0))
        if y:
            return (y, y)

    return (None, None)


def parse_price_cap(text: str) -> Optional[Decimal]:
    t = normalize(text)

    # "até 70000", "ate 70.000", "até 70 mil"
    m = re.search(r"(até|ate)\s+([\d\.\,kKmil ]+)", t)
    if m:
        raw = m.group(2)
        digits = re.sub(r"[^\d]", "", raw)
        if digits:
            return Decimal(digits)

    m = re.search(r"r\$\s*([\d\.\,]+)", t)
    if m:
        digits = re.sub(r"[^\d]", "", m.group(1))
        if digits:
            return Decimal(digits)

    m = re.search(r"(\d+)\s*mil\b", t)
    if m:
        return Decimal(str(int(m.group(1)) * 1000))

    # fallback: qualquer número com 5+ dígitos tende a ser preço mais que ano
    m = re.search(r"\b(\d{5,6})\b", t)
    if m:
        return Decimal(m.group(1))

    return None


def parse_mileage(text: str) -> Optional[int]:
    t = normalize(text)
    m = re.search(r"(\d+[\.\s\d]*)\s*km", t)
    if m:
        digits = re.sub(r"[^\d]", "", m.group(1))
        if digits:
            return int(digits)

    m = re.search(r"(\d+)\s*mil\s*km", t)
    if m:
        return int(m.group(1)) * 1000

    return None


def parse_engine_displacement(text: str) -> Optional[float]:
    t = normalize(text)
    m = re.search(r"(\d+[\,\.]\d)\s*l", t)
    if m:
        return float(m.group(1).replace(",", "."))

    m = re.search(r"\b(\d\.\d)\b", t)
    if m:
        return float(m.group(1))

    m = re.search(r"\b(\d)\.?(\d)?\s*litros?\b", t)
    if m:
        base = m.group(1)
        decimal = m.group(2) or "0"
        return float(f"{base}.{decimal}")

    return None


def parse_doors(text: str) -> Optional[int]:
    t = normalize(text)
    m = re.search(r"(\d)\s*portas?", t)
    if m:
        return int(m.group(1))

    return None


def parse_filters_from_text(text: str) -> VehicleFilter:
    brand = detect_brand(text)
    model = detect_model(text, brand=brand)
    fuel = detect_fuel(text)
    transmission = detect_transmission(text)
    body_type = detect_body_type(text)
    color = detect_color(text)
    doors = parse_doors(text)
    engine_disp = parse_engine_displacement(text)
    mileage_cap = parse_mileage(text)
    year_min, year_max = parse_year_range(text)
    price_max = parse_price_cap(text)

    data = {}
    if brand:
        data["brand"] = brand
    if model:
        data["model"] = model
    if fuel:
        data["fuel_type"] = fuel
    if transmission:
        data["transmission"] = transmission
    if body_type:
        data["body_type"] = body_type
    if color:
        data["color"] = color
    if doors:
        data["doors"] = doors
    if engine_disp:
        data["engine_displacement"] = engine_disp
    if mileage_cap:
        data["max_mileage"] = mileage_cap
    if year_min is not None:
        data["year_min"] = year_min
    if year_max is not None:
        data["year_max"] = year_max
    if price_max is not None:
        data["price_max"] = price_max

    return VehicleFilter(**data)


def next_question_for(filters: VehicleFilter) -> str | None:
    if not filters.brand:
        return "Você prefere alguma marca?"
    if not filters.year_min and not filters.year_max:
        return "Qual faixa de ano você prefere? (ex: 2010 a 2020 ou 'tanto faz')"
    if not filters.price_max and not filters.price_min:
        return "Você tem alguma faixa de preço em mente? (ex: até 70000)"
    if not filters.fuel_type:
        return "Curte algum tipo de combustível? (flex, gasolina, diesel, elétrico...)"
    return None


def _closest_token(tokens: Iterable[str], candidates: Iterable[str]) -> Optional[str]:

    def _norm(s: str) -> str:
        s = unicodedata.normalize("NFKD", s)
        return "".join(c for c in s if not unicodedata.combining(c)).lower()

    candidate_list = list(candidates)
    if not candidate_list:
        return None

    normalized_candidates = {_norm(c): c for c in candidate_list}
    norm_tokens: list[str] = []
    for tok in tokens:
        if not tok:
            continue
        # ignore numeric tokens (anos, preços etc.) e palavras com menos de 2 caracteres
        cleaned = re.sub(r"[^0-9a-zA-Zá-úÁ-Ú]", "", tok, flags=re.IGNORECASE)
        if len(cleaned) < 2:
            continue
        if not re.search(r"[a-zA-Zá-úÁ-Ú]", cleaned):
            continue
        norm_tokens.append(_norm(tok))

    best: Optional[str] = None
    best_score = 0.0
    for tok in norm_tokens:
        matches = difflib.get_close_matches(tok, normalized_candidates.keys(), n=1)
        if matches:
            match = matches[0]
            score = difflib.SequenceMatcher(None, tok, match).ratio()
            if score > best_score and score >= 0.68:
                best_score = score
                best = normalized_candidates[match]

    return best
