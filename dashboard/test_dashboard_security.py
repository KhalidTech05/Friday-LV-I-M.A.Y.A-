"""Integration & unit tests for Dashboard authentication, security_mode, and encryption."""
from __future__ import annotations

import base64
import os
import time
import unittest
from unittest.mock import patch

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    _HAS_CRYPTO = True
except ImportError:
    _HAS_CRYPTO = False

try:
    from fastapi.testclient import TestClient
    _HAS_TESTCLIENT = True
except ImportError:
    _HAS_TESTCLIENT = False

from dashboard import server as ds


def _encrypt_gcm(aes_key: bytes, text: str) -> str:
    nonce = os.urandom(12)
    ct = AESGCM(aes_key).encrypt(nonce, text.encode("utf-8"), None)
    return base64.b64encode(nonce + ct).decode("ascii")


class TestDashboardSecurityUnit(unittest.TestCase):
    """Always-run tests covering explicit security_mode, length limits, and AES-GCM."""

    def setUp(self):
        self.srv = ds.DashboardServer()
        self.token = "tok_test_123"
        self.session_key = "TESTKEY1"
        self.srv._tokens[self.token] = time.time()
        self.srv._token_keys[self.token] = self.session_key

    def test_security_mode_env_encrypted(self):
        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "encrypted"}):
            self.assertEqual(self.srv._security_mode(), "encrypted")
            text, err, status = self.srv._decrypt_or_validate_command(
                self.token, enc="", plain="hello world"
            )
            self.assertIsNone(text)
            self.assertEqual(status, 400)
            self.assertIn("Encrypted", err or "")

    def test_security_mode_env_compat_allows_plaintext(self):
        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "compat"}):
            self.assertEqual(self.srv._security_mode(), "compat")
            text, err, status = self.srv._decrypt_or_validate_command(
                self.token, enc="", plain="  hello maya  "
            )
            self.assertEqual(text, "hello maya")
            self.assertIsNone(err)
            self.assertEqual(status, 200)

    def test_max_command_length_enforced(self):
        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "compat"}):
            oversized = "a" * (ds.MAX_COMMAND_LENGTH + 1)
            text, err, status = self.srv._decrypt_or_validate_command(
                self.token, enc="", plain=oversized
            )
            self.assertIsNone(text)
            self.assertEqual(status, 413)
            self.assertIn("max_command_length", err or "")

    @unittest.skipUnless(_HAS_CRYPTO, "cryptography package not installed")
    def test_encrypted_command_roundtrip_and_tamper_rejected(self):
        aes_key = self.srv._aes_key(self.session_key)
        enc = _encrypt_gcm(aes_key, "turn on dark mode")

        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "encrypted"}):
            text, err, status = self.srv._decrypt_or_validate_command(
                self.token, enc=enc, plain=""
            )
            self.assertEqual(text, "turn on dark mode")
            self.assertIsNone(err)
            self.assertEqual(status, 200)

            # Tamper with ciphertext byte
            raw = bytearray(base64.b64decode(enc))
            raw[-1] ^= 0xFF
            bad_enc = base64.b64encode(bytes(raw)).decode("ascii")
            text2, err2, status2 = self.srv._decrypt_or_validate_command(
                self.token, enc=bad_enc, plain=""
            )
            self.assertIsNone(text2)
            self.assertEqual(status2, 400)
            self.assertIn("Decryption failed", err2 or "")


@unittest.skipUnless(_HAS_TESTCLIENT, "fastapi TestClient/httpx not installed")
class TestDashboardAuthIntegration(unittest.TestCase):
    """End-to-end HTTP tests for /api/gateway/capabilities and /api/command."""

    def setUp(self):
        self.srv = ds.DashboardServer()
        self.token = "tok_int_456"
        self.session_key = "INTKEY99"
        self.srv._tokens[self.token] = time.time()
        self.srv._token_keys[self.token] = self.session_key
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.client = TestClient(self.srv.app)

    def test_unauthenticated_requests_rejected(self):
        self.assertEqual(self.client.get("/api/gateway/capabilities").status_code, 401)
        self.assertEqual(
            self.client.post("/api/command", json={"text": "hi"}).status_code, 401
        )

    def test_capabilities_expose_security_mode(self):
        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "encrypted"}):
            r = self.client.get("/api/gateway/capabilities", headers=self.headers)
            self.assertEqual(r.status_code, 200)
            data = r.json()
            self.assertEqual(data["security_mode"], "encrypted")
            self.assertTrue(data["encryption_required"])
            self.assertEqual(data["max_command_length"], ds.MAX_COMMAND_LENGTH)

    def test_command_encrypted_vs_plaintext_http(self):
        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "encrypted"}):
            r_plain = self.client.post(
                "/api/command", headers=self.headers, json={"text": "hi"}
            )
            self.assertEqual(r_plain.status_code, 400)
            if _HAS_CRYPTO:
                enc = _encrypt_gcm(self.srv._aes_key(self.session_key), "status")
                r_enc = self.client.post(
                    "/api/command", headers=self.headers, json={"enc": enc}
                )
                self.assertEqual(r_enc.status_code, 200)
                self.assertTrue(r_enc.json().get("ok"))

        with patch.dict(os.environ, {"MAYA_DASHBOARD_SECURITY_MODE": "compat"}):
            r_compat = self.client.post(
                "/api/command", headers=self.headers, json={"text": "hello"}
            )
            self.assertEqual(r_compat.status_code, 200)
            r_big = self.client.post(
                "/api/command",
                headers=self.headers,
                json={"text": "x" * (ds.MAX_COMMAND_LENGTH + 5)},
            )
            self.assertEqual(r_big.status_code, 413)


if __name__ == "__main__":
    unittest.main()
