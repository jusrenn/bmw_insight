from contextlib import closing, redirect_stdout
import csv
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bmw_insight import i18n
from bmw_insight.catalog import catalog, search, soc_sample, Support, LV, OTHER, EVENTS
from bmw_insight.presentation import describe
from bmw_insight.simulator import Scenario
from bmw_insight.snapshot import capture
from bmw_insight.storage import History


class LocaleTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, i18n, "language", i18n.language)
        tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def test_auto(self):
        for name in ("tr", "tr_TR", "tr_TR.UTF-8", "tr-TR", "TR_tr@latin"):
            self.assertEqual(i18n.detect({"LANG": name}), "tr")
        for name in ("", "C", "trick", "fi_FI.UTF-8", "en_US", "de_DE"):
            self.assertEqual(i18n.detect({"LANG": name}), "en")
        self.assertEqual(i18n.detect({"LANG": "tr", "LC_MESSAGES": "fi"}), "en")
        self.assertEqual(i18n.detect({"LC_ALL": "tr", "LC_MESSAGES": "fi"}), "tr")

    def test_persistence_and_fallback(self):
        with patch.dict(os.environ, {"LC_ALL": "tr_TR.UTF-8"}):
            for choice, expected in [("tr","tr"), ("en","en"), ("auto","tr")]:
                i18n.save(self.directory, choice)
                i18n.configure(self.directory)
                self.assertEqual(i18n.language, expected)
            self.assertEqual(i18n.t("Missing key"), "Missing key")
            with self.assertRaises(ValueError):
                i18n.save(self.directory, "xx")
            (self.directory / "language").write_bytes(b"\xff")
            self.assertEqual(i18n.preference(self.directory), "auto")

    def test_same_data_bilingual_outputs(self):
        snapshot = capture(Scenario.REPLAY)
        with closing(History(self.directory)) as history:
            history.save(snapshot)
            for lang, soc, amps, title, header, unavailable in [
                    ("en", "65.0%", "-2.50 A", "Battery current", "Value", "Not available"),
                    ("tr", "%65,0", "-2,50 A", "Batarya akımı", "Değer", "Erişilemiyor")]:
                i18n.save(self.directory, lang)
                i18n.configure(self.directory)
                current = history.recent()[0]
                self.assertEqual(current, snapshot)
                self.assertIn(soc, describe(current))
                self.assertIn(amps, describe(current))
                self.assertIn(title, describe(current))
                with history.export(current).open(encoding="utf-8-sig") as file:
                    rows = list(csv.DictReader(file, delimiter=";"))
                self.assertEqual(rows[0][header], soc)
                selected = search(catalog(current), "SOCE")
                with history.export_catalog(current, selected).open(encoding="utf-8-sig") as file:
                    rows = list(csv.DictReader(file, delimiter=";"))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][header], unavailable)

    def test_cli_locale_after_restart(self):
        from bmw_insight.__main__ import main
        for code, word in [("tr","Tekrarı"), ("en","replay")]:
            i18n.save(self.directory, code)
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["--help"], directory=self.directory), 0)
            self.assertIn(word, out.getvalue())


class CatalogTests(unittest.TestCase):
    def test_unavailable_fields_and_rejections(self):
        rows = catalog(capture(Scenario.REPLAY))
        self.assertEqual(len(rows), 96)
        self.assertEqual(len(search(rows, support=Support.SAMPLE)), 4)
        self.assertEqual(len(search(rows, support=Support.REJECTED)), 5)
        for group, n in [(LV, 6), (OTHER, 6), (EVENTS, 3)]:
            selected = [r for r in rows if r.group == group]
            self.assertEqual(len(selected), n)
            self.assertTrue(all(r.value == "Not available" for r in selected))
        for row in rows:
            self.assertTrue(all(row.columns()))
            if row.group == "Equipment":
                self.assertEqual(row.value, "Not read")
            elif row.support not in (Support.SAMPLE, Support.PROFILE):
                self.assertEqual(row.value, "Not available")
        self.assertEqual(search(rows, "NRC 11")[0].source, "SME 19 01 FF")

    def test_localized_search_and_failure(self):
        with patch.object(i18n, "language", "tr"):
            rows = catalog(capture(Scenario.TIMEOUT))
            self.assertEqual(len(search(rows, "ŞARJ GÜCÜ")), 1)
            self.assertEqual(len(search(rows, "DÜŞÜK VOLTAJ")), 6)
            self.assertEqual(search(rows, "SoH", Support.SAMPLE), ())
            self.assertEqual(search(rows, "DDBC")[0].columns()[6], "Alınamadı")

    def test_no_fake_trend(self):
        row = capture(Scenario.REPLAY)
        self.assertIsNone(soc_sample([capture(Scenario.REJECT)]))
        self.assertEqual(soc_sample([row] * 50), row.readings[0])
