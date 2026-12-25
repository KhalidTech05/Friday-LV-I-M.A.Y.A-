"""Deterministic unit tests for Phase 13 Safety & Live Control Pack."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from maya import health_check
from maya.plugin_loader import PluginRecord, PluginRegistry


class Phase13Tests(unittest.TestCase):
    def test_plugin_crash_isolation_and_quarantine(self):
        calls = {"n": 0}

        def flaky(parameters):
            calls["n"] += 1
            if parameters.get("fail"):
                raise RuntimeError("boom")
            return "ok"

        rec = PluginRecord(name="flaky_test", description="test", run=flaky, valid=True)
        notices: list[str] = []
        reg = PluginRegistry({"flaky_test": rec}, logger=lambda _m: None, notify=notices.append)

        with mock.patch("maya.plugin_loader.get_plugin_enabled", return_value=True):
            # Success resets count
            self.assertEqual(reg.run("flaky_test", {"fail": False}), "ok")
            # First crash logs warning, not yet quarantined
            res1 = reg.run("flaky_test", {"fail": True})
            self.assertIn("failed", res1.lower())
            self.assertFalse(reg.is_quarantined("flaky_test"))
            # Second consecutive crash triggers auto-disable/quarantine
            res2 = reg.run("flaky_test", {"fail": True})
            self.assertIn("auto-disabled", res2.lower())
            self.assertTrue(reg.is_quarantined("flaky_test"))
            # Hidden from tool declarations while quarantined
            self.assertEqual(reg.get_tool_declarations(), [])
            # Blocked from running while quarantined
            res3 = reg.run("flaky_test", {"fail": False})
            self.assertIn("auto-disabled", res3.lower())
            # Clearing quarantine restores it
            reg.clear_quarantine("flaky_test")
            self.assertFalse(reg.is_quarantined("flaky_test"))
            self.assertEqual(reg.run("flaky_test", {"fail": False}), "ok")

    def test_health_check_snapshot_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "memory" / "evolution").mkdir(parents=True)
            (root / "plugins").mkdir()
            (root / "actions").mkdir()

            (root / "config" / "api_keys.json").write_text(
                json.dumps({"gemini_api_key": "dummy-test-key"}), encoding="utf-8"
            )
            (root / "memory" / "long_term.json").write_text("{}", encoding="utf-8")
            (root / "plugins" / "sample.py").write_text("", encoding="utf-8")
            (root / "plugins" / "_template.py").write_text("", encoding="utf-8")
            (root / "actions" / "proactive.py").write_text("", encoding="utf-8")
            (root / "memory" / "evolution" / "enabled.flag").write_text("on", encoding="utf-8")
            (root / "memory" / "evolution" / "config.json").write_text(
                json.dumps({"auto_mode": "auto_safe"}), encoding="utf-8"
            )

            snap = health_check.run_health_check(root)
            self.assertEqual(snap["api_key"], "OK")
            self.assertEqual(snap["memory"], "OK")
            self.assertEqual(snap["plugins"], 1)  # ignores _template.py
            self.assertEqual(snap["proactive"], "ON")
            self.assertEqual(snap["evolution"], "AUTO_SAFE")

            line = health_check.format_health_line(root)
            self.assertIn("KEY=OK", line)
            self.assertIn("EVO=AUTO_SAFE", line)
            self.assertNotIn("dummy-test-key", line)  # never leaks secret


if __name__ == "__main__":
    unittest.main()
