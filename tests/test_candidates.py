"""Invented byte patterns exclusively for offline structural validation."""
from decimal import Decimal
import unittest

from bmw_insight.candidates import FIELDS, inspect_fault_list, inspect_sample
from bmw_insight.policy import request


class ResearchTests(unittest.TestCase):
    def test_no_approval_or_promotions(self):
        for spec in FIELDS.values():
            self.assertFalse(spec.model_verified)
            self.assertFalse(spec.sentinel_verified)
            self.assertIn("/blob/", spec.source)
            with self.assertRaises(PermissionError):
                request(spec)

    def test_health_schema(self):
        for key, prefix in [("health_a", "62dd7b"), ("health_b", "626335")]:
            header = bytes.fromhex(prefix)
            self.assertEqual(inspect_sample(key, 7, header + b"\x55"), 85)
            for bad in [header, header + b"\0", header + b"\xff", header + b"\x65",
                        header + b"\x55\0", bytes.fromhex("7f2222")]:
                with self.assertRaises(ValueError):
                    inspect_sample(key, 7, bad)
            with self.assertRaises(ValueError):
                inspect_sample(key, 18, header + b"\x55")

    def test_low_voltage_fields(self):
        self.assertEqual(inspect_sample("charge_12v", 18, bytes.fromhex("6240ad32") + bytes(23)), 50)
        cap = bytes.fromhex("6240a9460050")
        self.assertEqual(inspect_sample("registered_ah", 18, cap), 70)
        self.assertEqual(inspect_sample("original_ah", 18, cap), 80)
        ibs = bytes.fromhex("62402b00005dc009c4")
        self.assertEqual(inspect_sample("ibs_voltage", 18, ibs), 12)
        self.assertEqual(inspect_sample("ibs_current", 18, ibs), 0)
        with self.assertRaises(ValueError):
            inspect_sample("ibs_voltage", 18, bytes.fromhex("62402b0000ffff0000"))

    def test_separate_energy_and_cells(self):
        energy = bytes.fromhex("62e5c71b582710")
        self.assertEqual(inspect_sample("bev_energy", 7, energy), 20)
        self.assertEqual(inspect_sample("bev_capacity", 7, energy), 50)
        cells = bytes.fromhex("62e5530e100e74")
        self.assertEqual(inspect_sample("cell_min", 7, cells), Decimal("3.6"))
        self.assertEqual(inspect_sample("cell_max", 7, cells), Decimal("3.7"))

    def test_fault_list_no_status_interpretation(self):
        records = bytes.fromhex("59020f0102030204050601")
        self.assertEqual(inspect_fault_list(7, 7, records), ((0x010203, 2), (0x040506, 1)))
        self.assertEqual(inspect_fault_list(18, 18, records[:3]), ())
        for bad in [records[:-1], records + records[3:7], bytes.fromhex("590200"),
                    bytes.fromhex("59020101020302"), bytes.fromhex("590201ffffff01"),
                    bytes.fromhex("590101"), bytes.fromhex("7f1931")]:
            with self.assertRaises(ValueError):
                inspect_fault_list(18, 18, bad)
        for ecu, expected in [(7, 18), (18, 7), (1, 1), (True, True)]:
            with self.assertRaises(ValueError):
                inspect_fault_list(ecu, expected, records)
