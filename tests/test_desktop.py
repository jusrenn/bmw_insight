"""Run with BMW_INSIGHT_GUI_TEST=1 on a local graphical desktop."""
from contextlib import closing
import os
from pathlib import Path
import runpy
import sys
import socket
import tempfile
import unittest
from bmw_insight import i18n
from unittest.mock import patch

from bmw_insight import storage
from bmw_insight.registry import Metric
from bmw_insight.storage import History


@unittest.skipUnless(os.getenv("BMW_INSIGHT_GUI_TEST") == "1", "Local desktop test disabled")
class DesktopTests(unittest.TestCase):
    def test_user_entry_tr(self):
        self.run_app("tr")

    def test_user_entry_en(self):
        self.run_app("en")

    def run_app(self, language):
        from bmw_insight import gui
        from gi.repository import GLib

        tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.addCleanup(setattr, i18n, "language", i18n.language)
        i18n.save(directory, language)
        windows = []
        errors = []
        original = gui.Dashboard

        def create(history):
            app = original(history)
            app.window.set_sensitive(False)
            windows.append(app)
            return app

        def exercise():
            app = windows[0]
            try:
                self.assertTrue(app.window.get_mapped())
                tr = language == "tr"
                self.assertIn("BMW Insight", app.window.get_title())
                self.assertEqual(app.root.get_visible_child_name(), "home")
                self.assertEqual(app.demo.get_label(), "Demo Modu" if tr else "Demo Mode")
                self.assertEqual(app.connect.get_label(), "Araca Bağlan" if tr else "Connect to Vehicle")
                self.assertFalse(hasattr(app, "current"))
                app.connect.emit("clicked")
                self.assertEqual(app.root.get_visible_child_name(), "safety")
                self.assertIn("kapalı" if tr else "disabled", app.blocked.get_label())
                self.assertFalse(hasattr(app, "current"))
                panel = app.trial
                self.assertFalse(panel.run.get_sensitive())
                panel.adapter.set_selected(2)
                self.assertIsNone(panel.pending)
                panel.adapter.set_selected(1)
                self.assertFalse(panel.run.get_sensitive())
                panel.approval.set_active(True)
                pending = panel.pending
                panel.scenario.set_selected(1)
                self.assertTrue(pending._io.closed)
                self.assertFalse(panel.run.get_sensitive())
                panel.approval.set_active(True)
                panel.run.emit("clicked")
                self.assertIn("süre" if tr else "timeout", panel.result.get_label())
                panel.scenario.set_selected(0)
                panel.approval.set_active(True)
                self.assertTrue(panel.run.get_sensitive())
                panel.run.emit("clicked")
                self.assertIn("kapandı" if tr else "closed", panel.result.get_label())
                self.assertFalse(panel.run.get_sensitive())
                self.assertFalse(panel.approval.get_active())
                panel.approval.set_active(True)
                app.home.emit("clicked")
                self.assertIsNone(panel.pending)
                self.assertFalse(panel.approval.get_active())
                app.demo.emit("clicked")
                self.assertEqual(app.pages.get_visible_child_name(), "summary")
                self.assertEqual(app.overview.title.get_label(), "Araç sağlığı" if tr else "Vehicle health")
                for page, button in app.overview.links.items():
                    button.emit("clicked")
                    self.assertEqual(app.pages.get_visible_child_name(), "hv" if page == "last" else page)
                app.overview.links["faults"].emit("clicked")
                app.faults.query.set_text("SME")
                self.assertEqual(len(app.faults.rows), 1)
                app.faults.filter.set_selected(2)
                self.assertEqual(len(app.faults.rows), 0)
                app.pages.set_visible_child_name("hv")
                self.assertEqual(app.root.get_visible_child_name(), "demo")
                self.assertIn("Sentetik demo" if tr else "Synthetic demo", app.session.get_label())
                self.assertEqual(app.heading.get_label(), "Sentetik araç demosu" if tr
                                 else "Synthetic vehicle demo")
                self.assertEqual([r.data.hex() for r in app.current.readings],
                                 ["028a00000000", "7d00", "ffffff06", "08980960000000"])
                values = [tile.value.get_label() for tile in app.tiles.values()]
                self.assertEqual(values, ["%65,0", "≈ 320,00 V", "≈ -2,50 A", "≈ 22,00–24,00 °C"]
                                 if tr else ["65.0%", "≈ 320.00 V", "≈ -2.50 A", "≈ 22.00–24.00 °C"])
                self.assertEqual(app.saved, [])
                if not tr:
                    app.settings.emit("clicked")
                    app.language.set_selected(2)
                    self.assertEqual(i18n.preference(directory), "tr")
                    return
                self.assertEqual(app.tiles[Metric.SOC].value.get_label(), "%65,0")
                self.assertAlmostEqual(app.gauge.get_fraction(), 0.650)
                self.assertLessEqual(app.records.get_parent().get_width(),
                                     app.window.get_width())
                for mode in [1, 2, 3]:
                    app.mode.set_selected(mode)
                    app.run.emit("clicked")
                    self.assertFalse(app.gauge.get_visible())
                    for tile in app.tiles.values():
                        self.assertEqual(tile.value.get_label(), "Alınamadı")
                app.mode.set_selected(0)
                app.run.emit("clicked")
                self.assertEqual(len(app.saved), 4)
                self.assertEqual(app.tiles[Metric.CURRENT].value.get_label(), "≈ -2,50 A")
                app.records.set_selected(2)
                self.assertIn("NRC 22", app.tiles[Metric.PACK].badge.get_label())
                app.export.emit("clicked")
                content = next(directory.glob("*.csv")).read_text()
                self.assertIn("NRC 22", content)
                self.assertNotIn("320,00", content)
                app.records.set_selected(1)
                self.assertIn("320,00", app.tiles[Metric.PACK].value.get_label())
                app.pages.set_visible_child_name("catalog")
                app.catalog.query.set_text("SOCE")
                self.assertEqual(len(app.catalog.rows), 1)
                app.catalog.export.emit("clicked")
                self.assertIn("Erişilemiyor", next(directory.glob("demo-catalog-*.csv")).read_text())
                app.catalog.filter.set_selected(1)
                self.assertFalse(app.catalog.export.get_sensitive())
                app.pages.set_visible_child_name("history")
                self.assertIsNotNone(app.timeline.chart.get_first_child())
                app.settings.emit("clicked")
                app.language.set_selected(1)
                self.assertEqual(i18n.preference(directory), "en")
                self.assertEqual(i18n.language, "tr")
                with patch.object(app.history, "save", side_effect=OSError):
                    app.run.emit("clicked")
                    self.assertIn("güncellenemedi", app.message.get_label())
                with patch.object(app.history, "export", side_effect=OSError):
                    app.export.emit("clicked")
                    self.assertIn("oluşturulamadı", app.message.get_label())
            except BaseException as exc:
                errors.append(exc)
            finally:
                app.window.close()
            return False

        # GLib wraps the two local descriptors returned by socketpair for signal handling.
        original_socket = socket.socket
        attempts = []

        class LocalOnly(original_socket):
            def __init__(self, family=socket.AF_INET, *args, **kwargs):
                if family != socket.AF_UNIX:
                    attempts.append(family)
                    raise AssertionError("Non-local socket")
                super().__init__(family, *args, **kwargs)

        with patch.object(gui, "Dashboard", side_effect=create), patch.object(
                socket, "socket", LocalOnly):
            GLib.timeout_add(450, exercise)
            with patch.object(storage, "LOCAL", directory), patch.object(sys, "argv", ["bmw_insight"]):
                with self.assertRaises(SystemExit) as result:
                    runpy.run_module("bmw_insight", run_name="__main__")
                self.assertEqual(result.exception.code, 0)
        self.assertEqual(attempts, [])
        if errors:
            raise errors[0]
        self.assertFalse(windows[0].window.get_visible())
        with closing(History(directory)) as history:
            self.assertEqual(len(history.recent()), 4 if language == "tr" else 0)
