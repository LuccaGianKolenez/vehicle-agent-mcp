from enum import StrEnum


class FuelType(StrEnum):
    GASOLINE = "gasoline"
    ETHANOL = "ethanol"
    FLEX = "flex"
    DIESEL = "diesel"
    HYBRID = "hybrid"
    ELECTRIC = "electric"


class Transmission(StrEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"
    CVT = "cvt"
    DCT = "dct"


class BodyType(StrEnum):
    HATCH = "hatch"
    SEDAN = "sedan"
    SUV = "suv"
    PICKUP = "pickup"
    WAGON = "wagon"
