from .i18n import t
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from .hsfz import ProtocolError
from .parser import Rejection
from .registry import InvalidReading, Metric, format_value
from .simulator import Scenario, Simulator
from .transport import read


class State(Enum):
    OK = "Read"
    TIMEOUT = "Timeout"
    OFFLINE = "Disconnection"
    REJECTED = "Unsupported (NRC 22)"
    INVALID = "Invalid data"


@dataclass(frozen=True)
class Reading:
    metric: Metric
    state: State
    data: bytes = b""

    @property
    def display(self):
        if self.state is not State.OK:
            return t("Unavailable")
        return format_value(self.metric, self.data)


@dataclass(frozen=True)
class Snapshot:
    time: datetime
    scenario: Scenario
    readings: tuple[Reading, ...]

    @property
    def count_label(self):
        n = sum(item.state is State.OK for item in self.readings)
        return t("{n}/4 readings").format(n=n)

    @property
    def summary(self):
        return f"{t(self.scenario.value)} · {self.count_label}"

    @property
    def local_time(self):
        return self.time.astimezone().strftime("%d.%m.%Y  %H:%M:%S")


def capture(scenario: Scenario) -> Snapshot:
    simulator = Simulator(scenario)
    readings = []
    for metric in Metric:
        try:
            data = read(simulator, metric)
        except TimeoutError:
            state = State.TIMEOUT
        except ConnectionError:
            state = State.OFFLINE
        except Rejection as error:
            state = State.REJECTED if error.code == 0x22 else State.INVALID
        except (ProtocolError, InvalidReading):
            state = State.INVALID
        else:
            readings.append(Reading(metric, State.OK, data))
            continue
        readings.append(Reading(metric, state))
    return Snapshot(datetime.now(timezone.utc), scenario, tuple(readings))
