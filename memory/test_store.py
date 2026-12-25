"""Standard-library tests for SQLite memory persistence and access isolation."""
import json
import tempfile
import unittest
from pathlib import Path

from memory.store import MemoryStore
from memory.access import MemoryAccessPolicy, isolated_agent_policy


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.legacy = root / "long_term.json"
        self.db = root / "maya_memory.sqlite3"
        self.store = MemoryStore(self.db, self.legacy)

    def tearDown(self):
        self.temp.cleanup()

    def test_imports_legacy_json_once_without_modifying_source(self):
        original = {"identity": {"name": {"value": "Khalid", "updated": "2026-01-01"}},
                    "projects": {"maya": {"value": "assistant project"}},
                    "sessions": [{"date": "2026-01-01", "summary": "started project"}]}
        self.legacy.write_text(json.dumps(original), encoding="utf-8")
        store = MemoryStore(self.db, self.legacy)
        loaded = store.load(scopes=("personal",))
        self.assertEqual(loaded["identity"]["name"]["value"], "Khalid")
        self.assertEqual(loaded["projects"]["maya"]["value"], "assistant project")
        self.assertEqual(loaded["sessions"][0]["summary"], "started project")
        self.assertEqual(json.loads(self.legacy.read_text(encoding="utf-8")), original)

    def test_fts_search_and_update(self):
        self.store.upsert("projects", "maya_assistant", {"value": "universal assistant memory engine"})
        hits = self.store.search("assistant memory")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["key"], "maya_assistant")
        self.store.upsert("projects", "maya_assistant", {"value": "updated orchestration project"})
        self.assertEqual(self.store.search("universal"), [])
        self.assertEqual(len(self.store.search("orchestration")), 1)

    def test_search_falls_back_when_fts_is_unavailable(self):
        self.store.upsert("notes", "fallback", {"value": "bounded fallback retrieval"})
        self.store.fts_available = False
        hits = self.store.search("bounded fallback")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["key"], "fallback")

    def test_scope_isolation(self):
        self.store.upsert("notes", "private_fact", {"value": "private"}, scope="personal")
        self.store.upsert("notes", "team_fact", {"value": "shared"}, scope="shared")
        self.store.upsert("notes", "agent_fact", {"value": "research"}, scope="agent:researcher")
        self.assertEqual(len(self.store.search("private", scopes=("personal",))), 1)
        self.assertEqual(self.store.search("shared", scopes=("personal",)), [])
        self.assertEqual(len(self.store.search("shared", scopes=("shared",))), 1)
        self.assertEqual(self.store.load(scopes=("agent:researcher",))["notes"]["agent_fact"]["value"], "research")

    def test_delete_updates_fts_index(self):
        self.store.upsert("notes", "temporary", {"value": "remove this marker"})
        self.assertEqual(len(self.store.search("marker")), 1)
        self.assertTrue(self.store.delete("notes", "temporary"))
        self.assertEqual(self.store.search("marker"), [])

    def test_session_summaries_are_bounded_and_consumable(self):
        for i in range(5):
            self.store.add_session(f"session {i}", keep=3)
        self.assertEqual([x["summary"] for x in self.store.load()["sessions"]],
                         ["session 2", "session 3", "session 4"])
        self.assertEqual(self.store.pop_session()["summary"], "session 4")

    def test_integrity_check_and_consistent_backup(self):
        self.store.upsert("notes", "backup_test", {"value": "durable record"})
        self.assertEqual(self.store.integrity_check(), "ok")
        backup_path = self.store.backup_to(Path(self.temp.name) / "backup.sqlite3")
        backup = MemoryStore(backup_path)
        self.assertEqual(backup.search("durable" )[0]["key"], "backup_test")
        self.assertEqual(backup.integrity_check(), "ok")

    def test_store_rejects_unrecognised_scope(self):
        with self.assertRaises(ValueError):
            self.store.upsert("notes", "bad", {"value": "no"}, scope="personal+shared")
        with self.assertRaises(ValueError):
            self.store.load(scopes=("all",))

    def test_access_policy_denies_unapproved_scope(self):
        policy = isolated_agent_policy("Researcher")
        self.assertTrue(policy.can_read("shared"))
        self.assertTrue(policy.can_write("agent:researcher"))
        self.assertFalse(policy.can_read("personal"))
        with self.assertRaises(PermissionError):
            policy.require_read("personal")
        with self.assertRaises(ValueError):
            MemoryAccessPolicy("bad", frozenset({"personal"}), frozenset({"shared"}))


if __name__ == "__main__":
    unittest.main()
