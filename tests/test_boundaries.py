"""Check the package boundary and the real CLI entry without network access."""
import ast
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


class BoundaryTests(unittest.TestCase):
    def test_external_imports(self):
        # Changes to dependencies (especially networking or process execution)
        # require a deliberate review. Tests themselves are outside the package.
        allowed = {"os", "tempfile", "functools", "collections", "contextlib", "csv", "dataclasses",
                   "datetime", "decimal", "enum", "gi", "json", "pathlib",
                   "sqlite3", "struct", "sys", "types", "ipaddress", "typing", "time", "threading"}
        for path in Path("bmw_insight").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(alias.name.split(".")[0], allowed, path)
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    self.assertIn(node.module.split(".")[0], allowed, path)

    def test_synthetic_data_only(self):
        fixture = json.loads(Path("bmw_insight/synthetic.json").read_text())
        self.assertEqual(set(fixture), {"07/22ddbc", "07/22ddb4", "07/22dd69", "07/22ddc0"})
        self.assertTrue(all(row["synthetic"] is True for row in fixture.values()))

    def test_cli_process_and_network_audit(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            root = Path(tmp)
            runner = """
import sys, runpy
from pathlib import Path
from bmw_insight import storage
storage.LOCAL = Path(sys.argv.pop(1))
runpy.run_module("bmw_insight", run_name="__main__")
"""
            for flag in ["--demo", "--history", "--export"]:
                result = subprocess.run([sys.executable, "-B", "-c", runner, tmp, flag],
                                        env={**os.environ, "LC_ALL": "C"}, text=True, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("DEMO", result.stdout)
                if flag != "--export":
                    self.assertIn("≈ 320.00 V", result.stdout)
            self.assertEqual(len(list(root.glob("*.csv"))), 1)
            # Installed before any BMW Insight import, even an attempted socket fails.
            audit = """
import sys
events = []
def check(event, args):
    if event.startswith(('socket.', 'subprocess.', 'os.system')):
        events.append(event)
        raise AssertionError(event)
sys.addaudithook(check)
from pathlib import Path
from bmw_insight.__main__ import main
from bmw_insight.simulator import Scenario
from bmw_insight.snapshot import capture
from bmw_insight.session import Adapter, Trial
for scenario in Scenario:
    capture(scenario)
    try:
        Trial(Adapter.ETHERNET, scenario).run(approved=True)
    except (TimeoutError, ConnectionError, ValueError):
        if scenario is Scenario.REPLAY:
            raise
for flag in ('--demo', '--history', '--export'):
    if main([flag], directory=Path(sys.argv[1])) != 0:
        raise AssertionError(flag)
if events:
    raise AssertionError(events)
"""
            result = subprocess.run([sys.executable, "-B", "-c", audit, tmp],
                                    text=True, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
