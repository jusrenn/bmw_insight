"""Fixed profile. Ranges are demo sanity filters, never safety thresholds."""
from . import i18n
from .i18n import t
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from types import MappingProxyType


class Metric(Enum):
    SOC = 0xDDBC
    PACK = 0xDDB4
    CURRENT = 0xDD69
    TEMPERATURE = 0xDDC0


@dataclass(frozen=True)
class Field:
    title: str
    length: int
    width: int
    signed: bool
    places: int
    unit: str
    lower: int
    upper: int
    confidence: str
    note: str
    count: int = 1

    @property
    def sentinels(self):
        return (b"\xff" * self.width,)


PROFILE = MappingProxyType({
    Metric.SOC: Field("State of charge · SoC", 6, 2, False, 1, "%", 0, 100,
                      "Simulated", "First field only. Battery health remains unknown."),
    Metric.PACK: Field("Pack voltage", 2, 2, False, 2, "V", 1, 600,
                       "Provisional scale", "Scale unverified for this model."),
    Metric.CURRENT: Field("Battery current", 4, 4, True, 2, "A", -600, 600,
                          "Provisional scale", "Current direction unverified."),
    Metric.TEMPERATURE: Field("Cell temperature", 7, 2, False, 2, "°C", 0, 100,
                              "Provisional range", "Meaning of the first two fields is unconfirmed.", 2),
})


class InvalidReading(ValueError):
    pass


def decode(metric: Metric, payload: bytes) -> tuple[Decimal, ...]:
    if type(metric) is not Metric or type(payload) is not bytes:
        raise InvalidReading(t("Invalid data type"))
    field = PROFILE[metric]
    if len(payload) != field.length:
        raise InvalidReading(t("Unexpected field length"))
    values = []
    for i in range(field.count):
        part = payload[i * field.width:(i + 1) * field.width]
        if part in field.sentinels:
            raise InvalidReading(t("Missing value marker"))
        raw = int.from_bytes(part, "big", signed=field.signed)
        value = Decimal(raw).scaleb(-field.places)
        if not field.lower <= value <= field.upper:
            raise InvalidReading(t("Outside demo range"))
        values.append(value)
    if values != sorted(values):
        raise InvalidReading(t("Inconsistent range"))
    return tuple(values)


def format_value(metric: Metric, payload: bytes) -> str:
    field = PROFILE[metric]
    number = "–".join(format(v, "f") for v in decode(metric, payload))
    if i18n.language == "tr":
        number = number.replace(".", ",")
    if metric is Metric.SOC:
        return "%" + number if i18n.language == "tr" else number + "%"
    return f"≈ {number} {field.unit}"
