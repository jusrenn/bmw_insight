import json
from pathlib import Path
import unittest
from bmw_insight import i18n

from bmw_insight.policy import request
from bmw_insight.registry import PROFILE, InvalidReading, Metric, decode, format_value


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, i18n, "language", i18n.language)
        i18n.language = "tr"

    def test_exact_images(self):
        expected = ["ddbc", "ddb4", "dd69", "ddc0"]
        self.assertEqual(list(PROFILE), list(Metric))
        self.assertEqual([request(k).hex() for k in Metric],
                         ["000000050001f40722" + did for did in expected])

    def test_other_inputs_denied(self):
        for candidate in [True, None, [], {}, "SOC", 0xddbc, b"\x22\xdd\xbc",
                          request(Metric.SOC), bytearray(request(Metric.PACK))]:
            with self.assertRaises(PermissionError):
                request(candidate)

    def test_synthetic_units(self):
        data = json.loads(Path("bmw_insight/synthetic.json").read_text())
        self.assertEqual(len(data), 4)
        expected = ["%65,0", "≈ 320,00 V", "≈ -2,50 A", "≈ 22,00–24,00 °C"]
        for key, label in zip(Metric, expected, strict=True):
            raw = bytes.fromhex(data[f"07/22{key.value:04x}"]["data"])
            self.assertEqual(format_value(key, raw), label)

    def test_length_and_sentinels(self):
        for key, field in PROFILE.items():
            for n in (0, field.length - 1, field.length + 1):
                with self.assertRaises(InvalidReading):
                    decode(key, bytes(n))
            for i in range(field.count):
                raw = bytearray(field.length)
                raw[i*field.width:(i+1)*field.width] = b"\xff" * field.width
                with self.assertRaises(InvalidReading):
                    decode(key, bytes(raw))

    def test_bounds_and_order(self):
        for key, bad in [(Metric.SOC, "03e900000000"), (Metric.PACK, "0000"),
                         (Metric.PACK, "fffe"), (Metric.CURRENT, "80000000"),
                         (Metric.CURRENT, "7fffffff"), (Metric.TEMPERATURE, "00020001000000"),
                         (Metric.TEMPERATURE, "00002711000000")]:
            with self.assertRaises(InvalidReading):
                decode(key, bytes.fromhex(bad))

    def test_hidden_fields_and_zero(self):
        self.assertEqual(format_value(Metric.SOC, bytes(6)), "%0,0")
        self.assertEqual(format_value(Metric.SOC, bytes.fromhex("03e8ffffffff")), "%100,0")
        self.assertEqual(format_value(Metric.CURRENT, bytes(4)), "≈ 0,00 A")
        self.assertEqual(format_value(Metric.TEMPERATURE, bytes.fromhex("00000001ffffff")),
                         "≈ 0,00–0,01 °C")
