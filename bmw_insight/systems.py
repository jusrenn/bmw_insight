"""Display groups only. No entry here can authorize a diagnostic request."""
from dataclasses import dataclass

from .catalog import FIELD_GROUPS, LV, OTHER
from .i18n import t


CATEGORIES = {
    "electrical": ("12 V / Electrical", (LV, OTHER)),
    "power": ("Engine / Transmission", ("Engine", "Transmission", "Hybrid", "Temperatures")),
    "chassis": ("Chassis / Safety", ("ABS / DSC", "Airbag", "Tires", "Driving")),
    "charge": ("Charging", ("Charging", "Consumption")),
    "service": ("Service", ("Maintenance", *(g for g in FIELD_GROUPS if g.startswith("CBS")))),
    "equipment": ("Equipment", ("Equipment", "Comfort systems")),
    "vehicle": ("Vehicle", ("Vehicle", "Control units", "Other sensors")),
}


@dataclass(frozen=True)
class FaultCoverage:
    system: str
    state: str = "Not read"
    reason: str = "No fault list was recorded for this system."
    evidence: str = "No verified source"


# These are coverage notes for the recording. They are never counted as DTCs.
COVERAGE = (
    FaultCoverage("SME · High-voltage battery", "Read rejected",
                  "The count request was rejected. The fault status remains unknown.",
                  "SME · 19 01 FF → 7F 19 11"),
    FaultCoverage("DME · Engine"),
    FaultCoverage("Transmission"),
    FaultCoverage("ABS / DSC"),
    FaultCoverage("Airbag"),
)


def coverage(query="", state=None):
    def normalize(text):
        return text.casefold().replace("ı", "i").replace("\u0307", "")

    return tuple(row for row in COVERAGE
                 if (state is None or row.state == state)
                 and normalize(query.strip()) in normalize(t(row.system) + " " + t(row.reason)))
