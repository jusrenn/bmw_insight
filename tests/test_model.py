import csv
from contextlib import closing, redirect_stdout, redirect_stderr
from dataclasses import replace
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from bmw_insight import i18n
from unittest.mock import patch

from bmw_insight.presentation import describe
from bmw_insight.registry import InvalidReading
from bmw_insight.simulator import Scenario
from bmw_insight.snapshot import capture
from bmw_insight.storage import History


class ModelTests(unittest.TestCase):
    def test_summary(self):
        text = describe(capture(Scenario.REPLAY))
        for expected in ["DEMO", "4/4", "%65,0", "≈ -2,50 A", "Aday", "SoH",
                         "ölçülemedi", "belirlenemedi", "doğrulanmadı"]:
            self.assertIn(expected, text)
        for hidden in ["88,8", "22,2", "20,55", "18,10", "Arıza yok", "42 kWh"]:
            self.assertNotIn(hidden, text)

    def test_unavailable_never_reuses_previous_data(self):
        for scenario in list(Scenario)[1:]:
            text = describe(capture(scenario))
            self.assertEqual(text.count("Alınamadı"), 4)
            self.assertNotIn("65,0", text)
        with patch("bmw_insight.snapshot.read", side_effect=InvalidReading):
            self.assertEqual(describe(capture(Scenario.REPLAY)).count("Geçersiz veri"), 4)

    def setUp(self):
        self.addCleanup(setattr, i18n, "language", i18n.language)
        i18n.language = "tr"
        tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        i18n.save(self.directory, "tr")

    def test_reopen_and_order(self):
        snapshots = [capture(s) for s in Scenario]
        with closing(History(self.directory)) as h:
            for row in snapshots:
                h.save(row)
            with self.assertRaises(ValueError):
                h.save(replace(row, readings=row.readings[::-1]))
        with closing(History(self.directory)) as h:
            self.assertEqual(h.recent(), snapshots[::-1])
            for _ in range(55):
                h.save(row)
            self.assertEqual(len(h.recent()), 50)

    def test_corrupt_storage(self):
        with closing(History(self.directory)) as h:
            h.save(capture(Scenario.REPLAY))
            for broken in ["{", "null", "[]", "false", '[["SOC","OK","ffff"]]']:
                h.db.execute("UPDATE demo_v1 SET samples=?", (broken,))
                with self.assertRaises(ValueError):
                    h.recent()

    def test_plausible_but_wrong_history(self):
        with closing(History(self.directory)) as h:
            h.save(capture(Scenario.REPLAY))
            h.db.execute("UPDATE demo_v1 SET samples=replace(samples, '7d00', '7d01')")
            with self.assertRaises(ValueError):
                h.recent()
            h.db.execute("UPDATE demo_v1 SET scenario='TIMEOUT'")
            with self.assertRaises(ValueError):
                h.recent()

    def test_cli_and_export(self):
        from bmw_insight.__main__ import main
        out = StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(main(["--export"], directory=self.directory), 1)
            for flag in ["--demo", "--history", "--export"]:
                self.assertEqual(main([flag], directory=self.directory), 0)
            for flag in ["--live", "--raw", "--de", "--host"]:
                with self.assertRaises(SystemExit):
                    main([flag], directory=self.directory)
        self.assertEqual(out.getvalue().count("%65,0"), 2)
        with next(self.directory.glob("*.csv")).open(encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file, delimiter=";"))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["Tür"] == "Sentetik demo" and "SoH" in r["Kapsam"] for r in rows))
        self.assertEqual(rows[1]["Değer"], "≈ 320,00 V")
