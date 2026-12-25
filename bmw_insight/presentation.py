from .i18n import t
from . import APP_NAME, DISCLAIMER
from .registry import PROFILE
from .snapshot import Snapshot, State

BANNER = " · SYNTHETIC DEMO · Offline · No vehicle connection"
SOURCE = "Synthetic demo · No actual vehicle data. Replay time is local."
UNKNOWN = "SoH, SOCE, capacity (kWh / Ah), cell voltages and the 12 V battery were not measured."
FAULTS = "Fault codes unavailable. The presence of faults is unknown."


def details(item):
    field = PROFILE[item.metric]
    if item.state is State.OK:
        return t(field.confidence), t(field.note)
    return t(item.state.value), t("No valid value for this replay.")


def describe(snapshot: Snapshot):
    lines = [APP_NAME + t(BANNER), t(DISCLAIMER), t(SOURCE),
             t("Synthetic vehicle demo") if snapshot.scenario.name == "REPLAY" else t("Simulated error"),
             t("Replay   ") + snapshot.local_time + " · " + snapshot.summary]
    for item in snapshot.readings:
        label, note = details(item)
        lines.append(f"{t(PROFILE[item.metric].title)}   {item.display} · {label} · {note}")
    return "\n".join([*lines, t(UNKNOWN), t(FAULTS)])
