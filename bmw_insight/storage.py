"""Local demo records. Persist raw samples, derive labels and units on read."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from .i18n import t
from .presentation import FAULTS, SOURCE, UNKNOWN, details
from .registry import PROFILE, Metric, decode
from .simulator import Scenario, matches_sample
from .snapshot import Reading, Snapshot, State

LOCAL = Path(__file__).resolve().parent.parent / ".synthetic"
ERRORS = (OSError, sqlite3.Error, ValueError)


_STATES = {
    Scenario.REPLAY: (State.OK, State.INVALID),
    Scenario.TIMEOUT: (State.TIMEOUT,),
    Scenario.DISCONNECT: (State.OFFLINE,),
    Scenario.REJECT: (State.REJECTED,),
}


def _unpack(stamp, scenario, raw):
    try:
        if type(raw) is not str or len(raw) > 1024:
            raise ValueError
        when = datetime.fromisoformat(stamp)
        if when.tzinfo != timezone.utc:
            raise ValueError
        mode = Scenario[scenario]
        rows = json.loads(raw)
        if type(rows) is not list:
            raise ValueError
        readings = []
        for metric, row in zip(Metric, rows, strict=True):
            if type(row) is not list or len(row) != 3 or row[0] != metric.name:
                raise ValueError
            state = State[row[1]]
            if state not in _STATES[mode]:
                raise ValueError
            data = bytes.fromhex(row[2])
            if state is State.OK:
                if not matches_sample(metric, data):
                    raise ValueError
                decode(metric, data)
            elif data:
                raise ValueError
            readings.append(Reading(metric, state, data))
        return Snapshot(when, mode, tuple(readings))
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError(t("Cannot read demo record")) from exc


class History:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(mode=0o700, exist_ok=True)
        path = directory / "demo.sqlite3"
        if directory.is_symlink() or path.is_symlink():
            raise ValueError(t("Invalid storage location"))
        self.db = sqlite3.connect(path, timeout=1)
        try:
            self.db.execute("PRAGMA trusted_schema = OFF")
            self.db.execute("""CREATE TABLE IF NOT EXISTS demo_v1 (
                id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, scenario TEXT NOT NULL,
                samples TEXT NOT NULL)""")
        except sqlite3.Error:
            self.close()
            raise

    def close(self):
        self.db.close()

    def save(self, snapshot: Snapshot):
        rows = [[r.metric.name, r.state.name, r.data.hex()] for r in snapshot.readings]
        record = snapshot.time.isoformat(), snapshot.scenario.name, json.dumps(rows)
        _unpack(*record)
        with self.db:
            self.db.execute("INSERT INTO demo_v1(stamp,scenario,samples) VALUES(?,?,?)", record)

    def recent(self):
        cursor = self.db.execute("SELECT stamp,scenario,samples FROM demo_v1 ORDER BY id DESC LIMIT 50")
        return [_unpack(*row) for row in cursor]

    def export(self, snapshot: Snapshot):
        suffix = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        path = self.directory / f"demo-{suffix}.csv"
        with path.open("x", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out, delimiter=";")
            writer.writerow([t("Type"), t("Source"), t("Replay (UTC)"), t("Scenario"), t("Measurement"), t("Value"),
                             t("Status"), t("Note"), t("Scope")])
            for item in snapshot.readings:
                writer.writerow([t("Synthetic demo"), t(SOURCE), snapshot.time.isoformat(), t(snapshot.scenario.value),
                                 t(PROFILE[item.metric].title), item.display, *details(item),
                                 t(UNKNOWN) + " " + t(FAULTS)])
        return path

    def export_catalog(self, snapshot, rows):
        suffix = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        path = self.directory / f"demo-catalog-{suffix}.csv"
        with path.open("x", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out, delimiter=";")
            writer.writerow([t("Type"), t("Replay (UTC)"), t("Scenario"), t("Group"), t("Field"),
                             t("Unit (target if unavailable)"), t("Source"), t("Support"),
                             t("Validation"), t("Value"), t("Measurement time"), t("Protocol"), "ECU"])
            for row in rows:
                writer.writerow([t("Synthetic demo"), snapshot.time.isoformat(), t(snapshot.scenario.value),
                                 *row.columns()])
        return path
