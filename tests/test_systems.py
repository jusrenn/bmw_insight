from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bmw_insight import i18n
from bmw_insight.catalog import catalog, EQUIPMENT, FIELD_GROUPS, Support
from bmw_insight.hsfz import HEADER, ProtocolError
from bmw_insight.parser import response
from bmw_insight.policy import request
from bmw_insight.registry import Metric
from bmw_insight.simulator import Scenario
from bmw_insight.snapshot import capture
from bmw_insight.storage import History
from bmw_insight.systems import CATEGORIES, coverage


class SystemTests(unittest.TestCase):
    def test_categories_service_and_equipment(self):
        rows = catalog()
        groups = {r.group for r in rows}
        self.assertTrue(all(group in groups for _, items in CATEGORIES.values() for group in items))
        self.assertEqual({r.name for r in rows if r.group == "Equipment"}, set(EQUIPMENT))
        cbs = [name for name in FIELD_GROUPS if name.startswith("CBS")]
        self.assertEqual(len(cbs), 5)
        for group in cbs:
            fields = [r for r in rows if r.group == group]
            self.assertEqual({r.unit for r in fields}, {"km", "date"})
            self.assertTrue(all(r.support is Support.UNKNOWN for r in fields))

    def test_profile_and_provenance(self):
        rows = catalog(capture(Scenario.REPLAY))
        self.assertEqual(len({(row.group, row.name) for row in rows}), len(rows))
        self.assertEqual({r.value for r in rows if r.support is Support.PROFILE},
                         {"Demo PHEV", "2099", "Lab A"})
        for row in rows:
            if row.support in (Support.REJECTED, Support.SAMPLE):
                self.assertIn(row.ecu, {"SME", "DME"})
                self.assertEqual(row.protocol, "HSFZ / UDS")
            elif row.support is Support.UNKNOWN:
                self.assertIn(row.value, {"Not available", "Not read"})
        self.assertEqual({r.ecu for r in rows if r.support is Support.SAMPLE}, {"SME"})

    def test_fault_coverage_without_fictitious_records(self):
        self.assertEqual(len(coverage(state="Read rejected")), 1)
        self.assertEqual(coverage("SME")[0].state, "Read rejected")
        self.assertEqual(coverage("DME")[0].state, "Not read")
        self.assertEqual(coverage("SME", "Not read"), ())
        self.assertFalse(coverage(state="No faults"))
        with patch.object(i18n, "language", "tr"):
            self.assertEqual(coverage("HAVA YASTIĞI")[0].system, "Airbag")

    def test_filtered_export_has_protocol_and_ecu(self):
        snapshot = capture(Scenario.REPLAY)
        rows = [r for r in catalog(snapshot) if r.group == "Control units"]
        with tempfile.TemporaryDirectory(dir=".") as d, closing(History(Path(d))) as history:
            text = history.export_catalog(snapshot, rows).read_text(encoding="utf-8-sig")
            self.assertIn("HSFZ / UDS;SME", text)
            self.assertNotIn("DDBC", text)
            self.assertEqual(len(text.splitlines()), len(rows)+1)

    def test_research_candidates_stay_outside_policy_and_parser(self):
        # These are synthetic inbound payloads, never sent or stored as readings.
        for key in (0xDD7B, 0x6335, 0x402B, 0x40A9, 0x40AD, 0x59AB, 0x1902):
            with self.assertRaises(PermissionError):
                request(key)
            self.assertNotIn(key, {m.value for m in Metric})
        for sample in ("62dd7b50", "626335ff", "5902ff", "5902ff00000000", "7f1911"):
            body = bytes.fromhex("07f4" + sample)
            for metric in Metric:
                with self.assertRaises(ProtocolError):
                    response(metric, (HEADER.pack(len(body), 1) + body,))

    def test_translated_labels(self):
        rows = catalog(capture(Scenario.REPLAY))
        for row in rows:
            for item in (row.group, row.name, row.support.value):
                if item != "ABS / DSC":
                    self.assertIn(item, i18n.TR)
