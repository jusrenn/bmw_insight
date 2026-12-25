"""Reconstruct envelopes locally. All data is fictional."""
import json
from enum import Enum
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

from .i18n import t
from .hsfz import HEADER
from .policy import request
from .registry import InvalidReading, Metric


class Scenario(Enum):
    REPLAY = "Synthetic sample"
    TIMEOUT = "Timeout"
    DISCONNECT = "Disconnection"
    REJECT = "Unsupported read"


@lru_cache(maxsize=1)
def _samples():
    path = Path(__file__).with_name("synthetic.json")
    try:
        if path.is_symlink():
            raise ValueError
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not all(row.get("synthetic") is True for row in rows.values()):
            raise ValueError
        return MappingProxyType({
            request(key): bytes.fromhex(rows[f"07/22{key.value:04x}"]["data"])
            for key in Metric
        })
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        raise InvalidReading(t("Synthetic sample unavailable.")) from error


def matches_sample(metric: Metric, data: bytes) -> bool:
    return data == _samples()[request(metric)]


def _reply(uds: bytes) -> bytes:
    return HEADER.pack(2 + len(uds), 1) + b"\x07\xf4" + uds


class Simulator:
    def __init__(self, scenario: Scenario):
        if type(scenario) is not Scenario:
            raise ValueError(t("Invalid demo"))
        self.scenario = scenario

    def exchange(self, metric: Metric) -> tuple[bytes, ...]:
        wire = request(metric)
        payload = _samples()[wire]
        if self.scenario is Scenario.TIMEOUT:
            raise TimeoutError
        if self.scenario is Scenario.DISCONNECT:
            raise ConnectionError
        ack = HEADER.pack(5, 2) + wire[6:]
        pending = _reply(b"\x7f\x22\x78")
        final = _reply(b"\x7f\x22\x22" if self.scenario is Scenario.REJECT
                       else b"\x62" + wire[-2:] + payload)
        stream = ack + pending + final
        return stream[:3], stream[3:17], stream[17:]
