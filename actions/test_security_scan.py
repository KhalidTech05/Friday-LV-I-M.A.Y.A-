"""Unit tests for actions/security_scan.py (Phase 16)."""
import tempfile
import unittest
from pathlib import Path

from actions import security_scan as ss


class TestSecurityScan(unittest.TestCase):
    def test_tool_contract(self):
        self.assertEqual(ss.TOOL["name"], "security_scan")
        self.assertTrue(callable(ss.TOOL["handler"]))
        self.assertIn("properties", ss.TOOL["parameters"])
        for field in ("mode", "path", "drives"):
            self.assertIn(field, ss.TOOL["parameters"]["properties"])

    def test_double_extension_flagged_high(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "invoice.pdf.exe"
            f.write_bytes(b"MZfake")
            hit = ss._inspect_file(f)
            self.assertIsNotNone(hit)
            self.assertEqual(hit["severity"], "HIGH")
            self.assertTrue(any("double_extension" in r for r in hit["reasons"]))
            self.assertEqual(len(hit["sha256"]), 64)

    def test_script_infostealer_and_defender_tamper_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "setup.ps1"
            f.write_text(
                "Set-MpPreference -DisableRealtimeMonitoring $true\n"
                "$x = 'Login Data'\n",
                encoding="utf-8",
            )
            hit = ss._inspect_file(f)
            self.assertIsNotNone(hit)
            self.assertEqual(hit["severity"], "HIGH")
            self.assertIn("defender_tamper", hit["reasons"])
            self.assertIn("stealer_targets", hit["reasons"])

    def test_safe_files_not_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "notes.txt"
            p1.write_text("hello world", encoding="utf-8")
            p2 = Path(td) / "photo.jpg"
            p2.write_bytes(b"\xff\xd8\xff")
            self.assertIsNone(ss._inspect_file(p1))
            self.assertIsNone(ss._inspect_file(p2))

    def test_multi_drive_walk_and_counts(self):
        with tempfile.TemporaryDirectory() as td:
            c_dir = Path(td) / "C_drive"
            f_dir = Path(td) / "F_drive"
            c_dir.mkdir()
            f_dir.mkdir()
            (c_dir / "clean.txt").write_text("ok", encoding="utf-8")
            (c_dir / "movie.mp4.bat").write_text("echo hi", encoding="utf-8")
            (f_dir / "readme.md").write_text("info", encoding="utf-8")
            (f_dir / "dropper.vbs").write_text(
                "CreateObject('WScript.Shell').Run 'cmd'", encoding="utf-8"
            )
            res = ss.walk_and_analyze_paths([c_dir, f_dir])
            self.assertEqual(res["scanned_files"], 4)
            self.assertEqual(res["finding_counts"]["HIGH"], 1)
            self.assertEqual(res["finding_counts"]["MEDIUM"], 1)
            self.assertEqual(res["finding_counts"]["LOW"], 0)

    def test_custom_scan_saves_report_and_returns_summary(self):
        with tempfile.TemporaryDirectory() as td:
            sample = Path(td) / "sample_folder"
            sample.mkdir()
            (sample / "doc.pdf.scr").write_bytes(b"test")
            out = ss.security_scan({"mode": "custom", "path": str(sample)})
            self.assertIn("MAYA Security Scan", out)
            self.assertIn("Files scanned: 1", out)
            self.assertIn("HIGH=1", out)
            self.assertIn("Saved report:", out)


    def test_quarantine_and_safe_delete(self):
        with tempfile.TemporaryDirectory() as td:
            f1 = Path(td) / "bad_pua.exe"
            f1.write_bytes(b"pua-bytes")
            old_q = ss._QUARANTINE_DIR
            try:
                ss._QUARANTINE_DIR = Path(td) / "quarantine"
                qres = ss.quarantine_file(str(f1))
                self.assertTrue(qres["ok"])
                self.assertFalse(f1.exists())
                self.assertTrue(Path(qres["quarantined_path"]).exists())
            finally:
                ss._QUARANTINE_DIR = old_q

            f2 = Path(td) / "bad2.exe"
            f2.write_bytes(b"pua2")
            blocked = ss.delete_suspicious_file(str(f2), confirm=False)
            self.assertFalse(blocked["ok"])
            self.assertTrue(f2.exists())

            deleted = ss.delete_suspicious_file(str(f2), confirm=True)
            self.assertTrue(deleted["ok"])
            self.assertFalse(f2.exists())

    def test_tool_schema_includes_pua_params(self):
        props = ss.TOOL["parameters"]["properties"]
        self.assertIn("auto_remove_pua", props)
        self.assertIn("confirm", props)


    def test_consensus_verdict_levels(self):
        self.assertEqual(ss.compute_consensus_verdict({}), "CLEAN")
        self.assertEqual(
            ss.compute_consensus_verdict({"filesystem_scan": {"finding_counts": {"MEDIUM": 1}}}),
            "CAUTION",
        )
        self.assertEqual(
            ss.compute_consensus_verdict({"filesystem_scan": {"finding_counts": {"HIGH": 1}}}),
            "WARNING",
        )
        self.assertEqual(
            ss.compute_consensus_verdict({"clamav": {"infected": ["C:\\bad.exe: Win.Trojan FOUND"]}}),
            "CRITICAL",
        )
        self.assertEqual(
            ss.compute_consensus_verdict({"virustotal_batch": [{"ok": True, "stats": {"malicious": 5}}]}),
            "CRITICAL",
        )
        self.assertEqual(
            ss.compute_consensus_verdict({"eset": {"infected": ["name=C:\\bad.exe, threat=Trojan"]}}),
            "CRITICAL",
        )


if __name__ == "__main__":
    unittest.main()
