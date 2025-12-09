from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import Decimal
from sqlalchemy import select, delete

from src.db.engine import get_engine
from src.db.session import get_session
from src.domain.models import Base, Vehicle
from src.domain.enums import FuelType, Transmission, BodyType
from src.utils.dataset_hash import hash_record


CURRENT_YEAR = 2025


@dataclass(frozen=True)
class ModelSpec:
    name: str
    body_type: BodyType
    base_price: int
    engines: tuple[float, ...]
    fuels: tuple[FuelType, ...]
    transmissions: tuple[Transmission, ...]
    doors: int


BRAND_SPECS: dict[str, list[ModelSpec]] = {
    "Toyota": [
        ModelSpec("Corolla", BodyType.SEDAN, 140000, (1.8, 2.0), (FuelType.FLEX, FuelType.HYBRID),
                  (Transmission.AUTOMATIC, Transmission.CVT), 4),
        ModelSpec("Yaris", BodyType.HATCH, 95000, (1.3, 1.5), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
        ModelSpec("Hilux", BodyType.PICKUP, 230000, (2.8,), (FuelType.DIESEL,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("RAV4", BodyType.SUV, 260000, (2.5,), (FuelType.HYBRID,),
                  (Transmission.CVT,), 4),
    ],
    "Honda": [
        ModelSpec("Civic", BodyType.SEDAN, 155000, (1.5, 2.0), (FuelType.GASOLINE, FuelType.HYBRID),
                  (Transmission.CVT,), 4),
        ModelSpec("City", BodyType.SEDAN, 110000, (1.5,), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
        ModelSpec("HR-V", BodyType.SUV, 145000, (1.5,), (FuelType.FLEX,),
                  (Transmission.CVT,), 4),
        ModelSpec("Fit", BodyType.HATCH, 80000, (1.5,), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
    ],
    "Volkswagen": [
        ModelSpec("Gol", BodyType.HATCH, 60000, (1.0, 1.6), (FuelType.FLEX,),
                  (Transmission.MANUAL,), 4),
        ModelSpec("Polo", BodyType.HATCH, 90000, (1.0, 1.6), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("Virtus", BodyType.SEDAN, 105000, (1.0, 1.4), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC, Transmission.MANUAL), 4),
        ModelSpec("T-Cross", BodyType.SUV, 135000, (1.0, 1.4), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Amarok", BodyType.PICKUP, 220000, (3.0, 2.0), (FuelType.DIESEL,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Chevrolet": [
        ModelSpec("Onix", BodyType.HATCH, 85000, (1.0, 1.2), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("Cruze", BodyType.SEDAN, 130000, (1.4,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Tracker", BodyType.SUV, 140000, (1.0, 1.2), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("S10", BodyType.PICKUP, 210000, (2.8,), (FuelType.DIESEL,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Fiat": [
        ModelSpec("Argo", BodyType.HATCH, 80000, (1.0, 1.3), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
        ModelSpec("Cronos", BodyType.SEDAN, 90000, (1.3,), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
        ModelSpec("Toro", BodyType.PICKUP, 170000, (1.3, 2.0), (FuelType.FLEX, FuelType.DIESEL),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Strada", BodyType.PICKUP, 120000, (1.3,), (FuelType.FLEX,),
                  (Transmission.MANUAL,), 2),
        ModelSpec("Pulse", BodyType.SUV, 120000, (1.0, 1.3), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC, Transmission.CVT), 4),
    ],
    "Hyundai": [
        ModelSpec("HB20", BodyType.HATCH, 85000, (1.0, 1.6), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("Creta", BodyType.SUV, 140000, (1.6, 2.0), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Tucson", BodyType.SUV, 160000, (2.0,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Renault": [
        ModelSpec("Kwid", BodyType.HATCH, 55000, (1.0,), (FuelType.FLEX,),
                  (Transmission.MANUAL,), 4),
        ModelSpec("Sandero", BodyType.HATCH, 70000, (1.0, 1.6), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("Duster", BodyType.SUV, 125000, (1.6, 2.0), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
    ],
    "Nissan": [
        ModelSpec("Versa", BodyType.SEDAN, 105000, (1.6,), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.CVT), 4),
        ModelSpec("Kicks", BodyType.SUV, 130000, (1.6,), (FuelType.FLEX,),
                  (Transmission.CVT,), 4),
        ModelSpec("Sentra", BodyType.SEDAN, 150000, (2.0,), (FuelType.GASOLINE,),
                  (Transmission.CVT,), 4),
    ],
    "Jeep": [
        ModelSpec("Renegade", BodyType.SUV, 140000, (1.3, 1.8), (FuelType.FLEX, FuelType.DIESEL),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Compass", BodyType.SUV, 190000, (1.3, 2.0), (FuelType.FLEX, FuelType.DIESEL),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "BYD": [
        ModelSpec("Dolphin", BodyType.HATCH, 150000, (0.0,), (FuelType.ELECTRIC,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Song Plus", BodyType.SUV, 230000, (1.5,), (FuelType.HYBRID,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Seal", BodyType.SEDAN, 300000, (0.0,), (FuelType.ELECTRIC,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Ford": [
        ModelSpec("Fiesta", BodyType.HATCH, 78000, (1.6,), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("Ranger", BodyType.PICKUP, 240000, (3.2, 2.0), (FuelType.DIESEL,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Territory", BodyType.SUV, 175000, (1.5,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Peugeot": [
        ModelSpec("208", BodyType.HATCH, 95000, (1.0, 1.6), (FuelType.FLEX,),
                  (Transmission.MANUAL, Transmission.AUTOMATIC), 4),
        ModelSpec("2008", BodyType.SUV, 140000, (1.6, 1.2), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Citroën": [
        ModelSpec("C4 Cactus", BodyType.SUV, 130000, (1.6,), (FuelType.FLEX,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Audi": [
        ModelSpec("A3", BodyType.SEDAN, 260000, (1.4, 2.0), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Q3", BodyType.SUV, 290000, (1.4, 2.0), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "BMW": [
        ModelSpec("320i", BodyType.SEDAN, 300000, (2.0,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("X1", BodyType.SUV, 320000, (2.0,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Mercedes-Benz": [
        ModelSpec("C200", BodyType.SEDAN, 340000, (1.5, 2.0), (FuelType.GASOLINE, FuelType.HYBRID),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("GLA", BodyType.SUV, 320000, (1.6, 2.0), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
    "Kia": [
        ModelSpec("Sportage", BodyType.SUV, 220000, (2.0,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
        ModelSpec("Cerato", BodyType.SEDAN, 165000, (1.6,), (FuelType.GASOLINE,),
                  (Transmission.AUTOMATIC,), 4),
    ],
}

COLORS = ["Preto", "Branco", "Prata", "Cinza", "Azul", "Vermelho", "Verde", "Marrom"]


def create_schema():
    engine = get_engine()
    Base.metadata.create_all(engine)


def _year_for_model(model: str, brand: str) -> int:
    premium_brands = {"Jeep", "Toyota", "Honda", "BYD", "Audi", "BMW", "Mercedes-Benz", "Kia"}
    premium = brand in premium_brands and model not in {"Gol", "Kwid"}
    start = 2012 if premium else 2006
    end = 2025
    mode = 2021 if premium else 2017
    return int(random.triangular(start, end, mode))


def _estimate_mileage(year: int, body: BodyType) -> int:
    age = max(0, CURRENT_YEAR - year)
    yearly = random.randint(9000, 16000)
    if body == BodyType.PICKUP:
        yearly = int(yearly * 1.2)
    base = age * yearly
    noise = random.randint(-7000, 7000)
    return max(0, base + noise)


def _depreciation_rate(body: BodyType, brand: str) -> float:
    base = 0.055
    if brand in {"Toyota", "Honda", "Jeep", "Audi", "BMW", "Mercedes-Benz", "Kia"}:
        base -= 0.005
    if body == BodyType.PICKUP:
        base -= 0.003
    return max(0.04, base)


def _estimate_price(spec: ModelSpec, brand: str, year: int, mileage: int) -> Decimal:
    age = max(0, CURRENT_YEAR - year)
    dep = _depreciation_rate(spec.body_type, brand)
    price = spec.base_price * ((1 - dep) ** age)
    km_penalty = min(0.28, mileage / 320000)
    price *= (1 - km_penalty)
    floor = 25000
    if spec.name in {"Hilux", "Amarok", "S10", "Toro"}:
        floor = 70000
    if brand == "BYD" and FuelType.ELECTRIC in spec.fuels:
        floor = 90000
    price = max(floor, price)
    return Decimal(str(round(price, 2)))


def seed(n: int = 1200, *, force: bool = False):
    create_schema()
    with get_session() as session:
        if force:
            session.execute(delete(Vehicle))
            session.commit()

        existing = session.execute(select(Vehicle.id).limit(1)).first()
        if existing:
            return

        brands = list(BRAND_SPECS.keys())

        for _ in range(n):
            brand = random.choice(brands)
            spec = random.choice(BRAND_SPECS[brand])

            year = _year_for_model(spec.name, brand)
            engine_disp = random.choice(spec.engines)
            fuel = random.choice(spec.fuels)
            transmission = random.choice(spec.transmissions)
            color = random.choice(COLORS)

            mileage = _estimate_mileage(year, spec.body_type)
            price = _estimate_price(spec, brand, year, mileage)

            row_data = {
                "brand": brand,
                "model": spec.name,
                "year": year,
                "engine_displacement": engine_disp,
                "fuel_type": fuel,
                "color": color,
                "mileage_km": mileage,
                "doors": spec.doors,
                "transmission": transmission,
                "body_type": spec.body_type,
                "price_brl": price,
                "source": "seed",
            }
            v = Vehicle(**row_data, row_hash=hash_record(row_data))
            session.add(v)

        # Garante amostras previsíveis para testes com preços mais baixos.
        curated = [
            Vehicle(
                brand="Toyota",
                model="Yaris",
                year=2015,
                engine_displacement=1.3,
                fuel_type=FuelType.FLEX,
                color="Prata",
                mileage_km=110_000,
                doors=4,
                transmission=Transmission.CVT,
                body_type=BodyType.HATCH,
                price_brl=Decimal("45000"),
                source="seed",
                row_hash=hash_record(
                    {
                        "brand": "Toyota",
                        "model": "Yaris",
                        "year": 2015,
                        "engine_displacement": 1.3,
                        "fuel_type": FuelType.FLEX,
                        "color": "Prata",
                        "mileage_km": 110_000,
                        "doors": 4,
                        "transmission": Transmission.CVT,
                        "body_type": BodyType.HATCH,
                        "price_brl": Decimal("45000"),
                        "source": "seed",
                    }
                ),
            ),
            Vehicle(
                brand="Toyota",
                model="Yaris",
                year=2016,
                engine_displacement=1.5,
                fuel_type=FuelType.FLEX,
                color="Preto",
                mileage_km=105_000,
                doors=4,
                transmission=Transmission.MANUAL,
                body_type=BodyType.HATCH,
                price_brl=Decimal("48000"),
                source="seed",
                row_hash=hash_record(
                    {
                        "brand": "Toyota",
                        "model": "Yaris",
                        "year": 2016,
                        "engine_displacement": 1.5,
                        "fuel_type": FuelType.FLEX,
                        "color": "Preto",
                        "mileage_km": 105_000,
                        "doors": 4,
                        "transmission": Transmission.MANUAL,
                        "body_type": BodyType.HATCH,
                        "price_brl": Decimal("48000"),
                        "source": "seed",
                    }
                ),
            ),
            Vehicle(
                brand="Toyota",
                model="Corolla",
                year=2014,
                engine_displacement=1.8,
                fuel_type=FuelType.FLEX,
                color="Branco",
                mileage_km=130_000,
                doors=4,
                transmission=Transmission.CVT,
                body_type=BodyType.SEDAN,
                price_brl=Decimal("49500"),
                source="seed",
                row_hash=hash_record(
                    {
                        "brand": "Toyota",
                        "model": "Corolla",
                        "year": 2014,
                        "engine_displacement": 1.8,
                        "fuel_type": FuelType.FLEX,
                        "color": "Branco",
                        "mileage_km": 130_000,
                        "doors": 4,
                        "transmission": Transmission.CVT,
                        "body_type": BodyType.SEDAN,
                        "price_brl": Decimal("49500"),
                        "source": "seed",
                    }
                ),
            ),
        ]

        session.add_all(curated)
        session.commit()


def ensure_seeded(n: int = 1000):
    """
    Garante schema + seed mínimo sem duplicar.
    """
    create_schema()
    seed(n)

def main():
    """Entry point simples para uso via terminal."""
    ensure_seeded()
    print("Banco criado e populado com dados fictícios.")


if __name__ == "__main__":
    main()
