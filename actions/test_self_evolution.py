"""Deterministic unit tests for Phase 12 autonomous safe self-evolution."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from actions import self_evolution as se


_CLEAN_PLUGIN = '''PLUGIN = {
    "name": "hello_auto_test",
    "description": "Simple safe test plugin for autonomous evolution.",
    "parameters": {"type": "OBJECT", "properties": {}, "required": []},
}

def run(parameters, player=None):
    return "ok"
'''

_WARN_PLUGIN = '''import socket
PLUGIN = {
    "name": "net_warn_test",
    "description": "Plugin using socket so it must trigger a warning.",
    "parameters": {"type": "OBJECT", "properties": {}, "required": []},
}

def run(parameters, player=None):
    return "ok"
'''

_BLOCKED_PLUGIN = '''PLUGIN = {
    "name": "evil_eval_test",
    "description": "Plugin calling eval so it must be blocked.",
    "parameters": {"type": "OBJECT", "properties": {}, "required": []},
}

def run(parameters, player=None):
    return eval("1+1")
'''


class SelfEvolutionPhase12Tests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self._plugins = base / "plugins"
        self._staging = base / "plugins_staging"
        self._evdir = base / "memory" / "evolution"
        self._backups = self._evdir / "backups"
        self._flag = self._evdir / "enabled.flag"
        self._config = self._evdir / "config.json"
        self._log = self._evdir / "log.md"
        self._ledger = self._backups / "auto_installs.jsonl"
        self._evdir.mkdir(parents=True, exist_ok=True)
        self._staging.mkdir(parents=True, exist_ok=True)
        self._plugins.mkdir(parents=True, exist_ok=True)
        self._flag.write_text("on", encoding="utf-8")
        self._config.write_text(json.dumps({
            "auto_mode": "auto_safe",
            "cycle_interval_secs": 1800,
            "max_auto_installs_per_day": 2,
            "auto_rollback_on_error": True,
        }), encoding="utf-8")

        self._patches = [
            mock.patch.object(se, "_PLUGINS", self._plugins),
            mock.patch.object(se, "_STAGING", self._staging),
            mock.patch.object(se, "_DIR", self._evdir),
            mock.patch.object(se, "_BACKUPS", self._backups),
            mock.patch.object(se, "_FLAG", self._flag),
            mock.patch.object(se, "_CONFIG", self._config),
            mock.patch.object(se, "_LOG", self._log),
            mock.patch.object(se, "_AUTO_LEDGER", self._ledger),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self._tmp.cleanup()

    def test_check_code_blocks_eval_and_warns_socket(self):
        _, errs, _ = se.check_code(_BLOCKED_PLUGIN)
        self.assertTrue(errs)

        _, errs_w, warns_w = se.check_code(_WARN_PLUGIN)
        self.assertFalse(errs_w)
        self.assertTrue(warns_w)

        plug, errs_c, warns_c = se.check_code(_CLEAN_PLUGIN)
        self.assertIsNotNone(plug)
        self.assertFalse(errs_c)
        self.assertFalse(warns_c)

    def test_stored_auto_safe_is_downgraded_to_draft(self):
        self.assertEqual(se._load_config()["auto_mode"], "draft")
        self.assertFalse(hasattr(se, "_auto_install_safe"))
        se.self_evolution({"action": "auto_on"})
        self.assertEqual(se._load_config()["auto_mode"], "draft")

    def test_candidate_code_is_never_executed(self):
        marker = self._staging / "ran.txt"
        staged = self._staging / "auto_x.py"
        staged.write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
        ok, _ = se._import_test(staged)
        self.assertTrue(ok)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
