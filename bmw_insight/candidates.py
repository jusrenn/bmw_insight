"""Offline research only. No request API, vehicle access, or presentation imports.

Independently specified from the eDrive schema at SOURCE_REVISION. Widths are
minimum field bounds, not proven Lab A response lengths. A successful structural
check never promotes a candidate into the measurement profile.
"""
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

SOURCE_REVISION = "d44cbdc95b8ecc5a90b8367e3384ae2f75c5a799"
SOURCE = ("https://github.com/cauliflowermossgrape/idrive7-apps/blob/"
          + SOURCE_REVISION + "/apps/edrive/app.json")


@dataclass(frozen=True)
class Candidate:
    ecu: int
    did: int
    offset: int
    width: int
    factor: str
    bias: int
    unit: str
    minimum: int | float
    maximum: int | float
    layout: str
    source: str = SOURCE
    model_verified: bool = False
    sentinel_verified: bool = False

    @property
    def end(self):
        return self.offset + self.width


# Test hypotheses, in particular narrow the one-byte health range to 1..100.
# Different hardware families stay out of the production policy.
FIELDS = MappingProxyType({
    "health_a": Candidate(7, 0xDD7B, 0, 1, "1", 0, "%", 1, 100, "soh[0]"),
    "health_b": Candidate(7, 0x6335, 0, 1, "1", 0, "%", 1, 100, "soh[1]"),
    "charge_12v": Candidate(18, 0x40AD, 0, 1, "1", 0, "%", 0, 100, "soc40[0].soc"),
    "registered_ah": Candidate(18, 0x40A9, 0, 1, "1", 0, "Ah", 10, 250, "cap12[0].cap"),
    "original_ah": Candidate(18, 0x40A9, 2, 1, "1", 0, "Ah", 10, 250, "cap12[0].capNew"),
    "ibs_voltage": Candidate(18, 0x402B, 2, 2, "0.00025", 6, "V", 5, 18, "v12[7]"),
    "ibs_current": Candidate(18, 0x402B, 4, 2, "-0.08", 200, "A", -200, 200, "i12[1]"),
    "bev_energy": Candidate(7, 0xE5C7, 0, 2, "0.01", -50, "kWh", 0, 200, "energy[0].stored"),
    "bev_capacity": Candidate(7, 0xE5C7, 2, 2, "0.01", -50, "kWh", 10, 200, "energy[0].cap"),
    "cell_min": Candidate(7, 0xE553, 0, 2, "0.001", 0, "V", 2.5, 4.4, "slow.cellV[1].min"),
    "cell_max": Candidate(7, 0xE553, 2, 2, "0.001", 0, "V", 2.5, 4.4, "slow.cellV[1].max"),
})


def inspect_sample(key: str, ecu: int, reply: bytes) -> Decimal:
    """Evaluate one synthetic positive UDS fixture, never a live measurement."""
    if type(key) is not str or key not in FIELDS or type(reply) is not bytes:
        raise ValueError
    spec = FIELDS[key]
    if (type(ecu) is not int or ecu != spec.ecu
            or reply[:3] != b"\x62" + spec.did.to_bytes(2, "big")):
        raise ValueError
    # Strict fixture layouts. Unrecognized extensions require a new review.
    size = max(s.end for s in FIELDS.values() if s.ecu == ecu and s.did == spec.did)
    if spec.did == 0x40AD:
        size = 24
    if len(reply) != 3 + size:
        raise ValueError
    part = reply[3+spec.offset:3+spec.end]
    if part == b"\xff" * spec.width:
        raise ValueError
    result = Decimal(int.from_bytes(part, "big")) * Decimal(spec.factor) + spec.bias
    if not Decimal(str(spec.minimum)) <= result <= Decimal(str(spec.maximum)):
        raise ValueError
    return result


def inspect_fault_list(ecu: int, expected: int, reply: bytes) -> tuple[tuple[int, int], ...]:
    """Synthetic 0x59/02 record framing only. No inferred status or severity."""
    if (type(ecu) is not int or type(expected) is not int or expected not in (7, 18)
            or ecu != expected or type(reply) is not bytes or not 3 <= len(reply) <= 4094
            or reply[:2] != b"\x59\x02" or not reply[2] or (len(reply)-3) % 4):
        raise ValueError
    mask = reply[2]
    records = []
    seen = set()
    for i in range(3, len(reply), 4):
        code = int.from_bytes(reply[i:i+3], "big")
        status = reply[i+3]
        if code in (0, 0xFFFFFF) or code in seen or status & ~mask:
            raise ValueError
        seen.add(code)
        records.append((code, status))
    return tuple(records)
