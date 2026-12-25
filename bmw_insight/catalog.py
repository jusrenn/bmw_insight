"""Display-only inventory. Entries cannot authorize an ECU request."""
from .i18n import t
from dataclasses import dataclass
from enum import Enum

from .presentation import details
from .registry import PROFILE, Metric
from .snapshot import Snapshot, State


class Support(Enum):
    SAMPLE = "Sample available"
    REJECTED = "Read rejected"
    UNKNOWN = "Support unknown"
    PROFILE = "Profile information"


@dataclass(frozen=True)
class Entry:
    group: str
    name: str
    unit: str
    source: str = "Source unverified"
    support: Support = Support.UNKNOWN
    confidence: str = "Unverified"
    value: str = "Not available"
    timestamp: str = "No measurement time"

    protocol: str = "Unknown"
    ecu: str = "Unknown"

    def columns(self):
        return tuple(map(t, (self.group, self.name, self.unit, self.source,
                             self.support.value, self.confidence, self.value, self.timestamp,
                             self.protocol, self.ecu)))


HV = "High voltage"
LV = "12 V battery"
OTHER = "Other low voltage · if present"
EVENTS = "Diagnostics"
EQUIPMENT = ("Comfort", "Safety", "Infotainment", "Chassis", "Powertrain")
# Display-only fields. A unit here is a proposed display unit, not a decoder.
FIELD_GROUPS = {
    "Engine": (
        ("Engine type", "text"),
        ("Engine oil temperature", "°C"),
        ("Engine oil level", "state"),
        ("Coolant level", "state"),
        ("Fuel level", "%"),
    ),
    "Transmission": (
        ("Transmission type", "text"),
        ("Fluid temperature", "°C"),
        ("Operating state", "state"),
    ),
    "Hybrid": (
        ("Electric motor speed", "rpm"),
        ("Electric drive power", "kW"),
        ("Electric range", "km"),
    ),
    "Charging": (
        ("Charging history", "record"),
        ("Charging state", "state"),
        ("Charging duration", "min"),
        ("Energy added", "kWh"),
        ("Charge port status", "state"),
        ("Estimated completion", "date"),
    ),
    "Consumption": (
        ("Energy history", "record"),
        ("Regenerated energy", "kWh"),
        ("Fuel consumption", "L/100 km"),
    ),
    "Tires": (
        ("TPMS pressure by wheel", "kPa"),
        ("TPMS target by wheel", "kPa"),
        ("Tire temperature", "°C"),
        ("TPMS warning", "state"),
    ),
    "Driving": (
        ("Road speed", "km/h"),
        ("Drive mode", "state"),
        ("Steering angle", "°"),
        ("Wheel speeds", "km/h"),
    ),
    "Maintenance": (
        ("Service history", "record"),
        ("Next service type", "text"),
        ("Next service date", "date"),
    ),
    "CBS · Engine oil": (
        ("Due date", "date"),
        ("Distance remaining", "km"),
    ),
    "CBS · Front brake pads": (
        ("Due date", "date"),
        ("Distance remaining", "km"),
    ),
    "CBS · Rear brake pads": (
        ("Due date", "date"),
        ("Distance remaining", "km"),
    ),
    "CBS · Brake fluid": (
        ("Due date", "date"),
        ("Distance remaining", "km"),
    ),
    "CBS · Vehicle check": (
        ("Due date", "date"),
        ("Distance remaining", "km"),
    ),
    "Control units": (
        ("Control unit family", "text"),
        ("Hardware version", "text"),
        ("Software integration level", "text"),
    ),
    "Other sensors": (
        ("Ambient temperature", "°C"),
        ("Cabin temperature", "°C"),
        ("Coolant circuit temperature", "°C"),
    ),
    "Comfort systems": (
        ("Climate control", "state"),
        ("Seat equipment", "record"),
        ("Lighting", "record"),
    ),
}
VEHICLE = tuple(
    Entry("Vehicle", name, unit, "Synthetic data", Support.PROFILE, "Fictional vehicle",
          value, "No measurement", "Synthetic data", "—")
    for name, unit, value in (("Model", "text", "Demo PHEV"),
                              ("Series", "text", "Lab A"), ("Model year", "year", "2099"))
)
UDS = "HSFZ / UDS"


def rejected(group, name, unit, ecu, identifier, nrc):
    return Entry(group, name, unit, f"{ecu} {identifier}", Support.REJECTED, nrc,
                 protocol=UDS, ecu=ecu)


UNAVAILABLE = (
    *(Entry(group, name, unit) for group, fields in FIELD_GROUPS.items() for name, unit in fields),
    rejected("Control units", "SME part number", "text", "SME", "F187", "NRC 22"),
    rejected("Control units", "SME software version", "text", "SME", "F189", "NRC 22"),
    Entry("ABS / DSC", "System status", "state"),
    Entry("Airbag", "System status", "state"),
    *(Entry("Equipment", group, "record", value="Not read") for group in EQUIPMENT),
    Entry(HV, "Battery health · SoH", "%"),
    Entry(HV, "State of certified energy · SOCE", "%"),
    Entry(HV, "Remaining usable energy", "kWh"),
    Entry(HV, "Remaining charge", "Ah"),
    Entry(HV, "Full usable energy", "kWh"),
    Entry(HV, "Full usable capacity", "Ah"),
    rejected(HV, "Cell voltages", "V", "SME", "DDBF", "NRC 22"),
    rejected(EVENTS, "Fault count", "count", "SME", "19 01 FF", "NRC 11"),
    Entry(EVENTS, "Fault codes · DTC", "record"),
    Entry(EVENTS, "Important events · freeze frame", "record"),
    Entry("Engine", "Engine speed", "rpm"),
    Entry("Transmission", "Gear", "position"),
    Entry("Hybrid", "Operating mode", "state"),
    Entry("Charging", "Charging power", "kW"),
    Entry("Temperatures", "Coolant temperature", "°C", "SME DD6C",
          confidence="Meaning and scale unverified", protocol=UDS, ecu="SME"),
    Entry("Consumption", "Electricity consumption", "kWh/100 km"),
    Entry("Tires", "Tire pressures", "bar"),
    Entry("Maintenance", "Distance until service", "km"),
)
LOW_FIELDS = (("State of charge · SoC", "%"), ("Health · SoH", "%"), ("Voltage", "V"),
              ("Capacity", "Ah"), ("Temperature", "°C"), ("Health records", "record"))


def catalog(snapshot: Snapshot | None = None) -> tuple[Entry, ...]:
    rows = [r for r in UNAVAILABLE if r.group == HV]
    for item in (snapshot.readings if snapshot else ()):
        field = PROFILE[item.metric]
        status, note = details(item)
        rows.append(Entry(HV, field.title, field.unit, f"SME {item.metric.value:04X}",
                          Support.SAMPLE, status + " · " + note, item.display,
                          "Synthetic example" if item.state is State.OK
                          else "No measurement time", protocol=UDS, ecu="SME"))
    for group in (LV, OTHER):
        for name, unit in LOW_FIELDS:
            if group == LV and name == "Voltage":
                rows.append(rejected(group, name, unit, "DME", "F442", "NRC 22"))
            else:
                rows.append(Entry(group, name, unit))
    rows.extend(r for r in UNAVAILABLE if r.group != HV)
    return (*rows, *VEHICLE)


def _fold(text):
    return text.casefold().replace("ı", "i").replace("\u0307", "")


def search(rows, query="", support=None):
    words = _fold(query).split()
    if len(words) >= 2 and words[0] == "nrc":
        words[:2] = [" ".join(words[:2])]
    return tuple(row for row in rows
                 if (support is None or row.support is support)
                 and all(word in _fold(" ".join(row.columns())) for word in words))


def soc_sample(history):
    """The entire demo has only one source, regardless of replay count."""
    for snapshot in history:
        for item in snapshot.readings:
            if item.metric is Metric.SOC and item.state is State.OK:
                return item
    return None
