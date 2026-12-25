"""Deterministic unit tests for Phase 14 ResponseCache and SecretsStore."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from maya.response_cache import ResponseCache
from maya import secrets_store


class _FakeKeyring:
    def __init__(self):
        self.store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, key: str):
        return self.store.get((service, key))

    def set_password(self, service: str, key: str, value: str):
        self.store[(service, key)] = value

    def delete_password(self, service: str, key: str):
        self.store.pop((service, key), None)


class Phase14Tests(unittest.TestCase):
    def test_response_cache_hit_miss_ttl_and_stats(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = ResponseCache(db_path=Path(tmp) / "cache.sqlite3", default_ttl_secs=60)
            self.assertIsNone(cache.get("search", "weather sale", now=100.0))
            cache.set("search", "  Weather   Sale ", "Sunny 22C", ttl_secs=60, now=100.0)
            # Case/whitespace normalized hit
            self.assertEqual(cache.get("search", "weather sale", now=120.0), "Sunny 22C")
            # Expired
            self.assertIsNone(cache.get("search", "weather sale", now=200.0))
            cache.record_api_call(ok=True)
            cache.record_api_call(ok=False)

            st = cache.stats()
            self.assertEqual(st["hits"], 1)
            self.assertEqual(st["misses"], 2)
            self.assertEqual(st["api_calls"], 2)
            self.assertEqual(st["api_errors"], 1)

    def test_secrets_store_json_fallback_and_keyring(self):
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "api_keys.json"
            with mock.patch.object(secrets_store, "_load_keyring", return_value=None):
                self.assertEqual(secrets_store.backend_name(), "json_file")
                used = secrets_store.set_secret("gemini_api_key", "test-secret", fallback_file=fp)
                self.assertEqual(used, "json_file")
                self.assertEqual(secrets_store.get_secret("gemini_api_key", fallback_file=fp), "test-secret")
                self.assertTrue(secrets_store.delete_secret("gemini_api_key", fallback_file=fp))
                self.assertEqual(secrets_store.get_secret("gemini_api_key", fallback_file=fp), "")

            fake_kr = _FakeKeyring()
            with mock.patch.object(secrets_store, "_load_keyring", return_value=fake_kr):
                self.assertEqual(secrets_store.backend_name(), "keyring")
                used = secrets_store.set_secret("gemini_api_key", "kr-secret", fallback_file=fp)
                self.assertEqual(used, "keyring")
                self.assertEqual(secrets_store.get_secret("gemini_api_key", fallback_file=fp), "kr-secret")
                self.assertTrue(secrets_store.delete_secret("gemini_api_key", fallback_file=fp))
                self.assertEqual(secrets_store.get_secret("gemini_api_key", fallback_file=fp), "")


if __name__ == "__main__":
    unittest.main()
