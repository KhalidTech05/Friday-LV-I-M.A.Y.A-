"""maya/secrets_store.py — Safe API key storage with OS Keyring + JSON fallback (Phase 14).

Uses Windows Credential Manager / macOS Keychain / Secret Service via the optional
`keyring` package when available, and gracefully falls back to `config/api_keys.json`
when `keyring` is not installed. Never logs or returns secret values in error strings.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

SERVICE_NAME = "MAYA_Assistant"
_DEFAULT_FILE = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"


def _load_keyring():
    try:
        import keyring  # type: ignore
        return keyring
    except Exception:
        return None


def backend_name() -> str:
    kr = _load_keyring()
    if kr is not None:
        return "keyring"
    return "json_file"


def get_secret(key: str, *, fallback_file: Path | None = None) -> str:
    """Read a secret from OS keyring first, then fall back to api_keys.json."""
    name = str(key or "").strip()
    if not name:
        return ""
    kr = _load_keyring()
    if kr is not None:
        try:
            val = kr.get_password(SERVICE_NAME, name)
            if val:
                return str(val)
        except Exception:
            pass
    fp = Path(fallback_file) if fallback_file is not None else _DEFAULT_FILE
    if fp.exists():
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return str(data.get(name) or "")
        except Exception:
            return ""
    return ""


def set_secret(key: str, value: str, *, fallback_file: Path | None = None) -> str:
    """Store a secret in OS keyring if available, otherwise in api_keys.json.
    Returns the backend used ('keyring' or 'json_file')."""
    name = str(key or "").strip()
    if not name:
        raise ValueError("secret key name cannot be empty")
    val = str(value or "")
    kr = _load_keyring()
    if kr is not None:
        try:
            kr.set_password(SERVICE_NAME, name, val)
            return "keyring"
        except Exception:
            pass
    fp = Path(fallback_file) if fallback_file is not None else _DEFAULT_FILE
    fp.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if fp.exists():
        try:
            loaded = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    data[name] = val
    fp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "json_file"


def delete_secret(key: str, *, fallback_file: Path | None = None) -> bool:
    """Delete a secret from keyring and/or fallback JSON file."""
    name = str(key or "").strip()
    removed = False
    kr = _load_keyring()
    if kr is not None:
        try:
            kr.delete_password(SERVICE_NAME, name)
            removed = True
        except Exception:
            pass
    fp = Path(fallback_file) if fallback_file is not None else _DEFAULT_FILE
    if fp.exists():
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(data, dict) and name in data:
                del data[name]
                fp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
                removed = True
        except Exception:
            pass
    return removed


def get_api_key(
    key: str = "gemini_api_key",
    default: str = "",
    *,
    env_var: str | None = None,
    fallback_file: Path | None = None,
) -> str:
    """Unified API key lookup: OS keyring -> config/api_keys.json -> optional env var.

    Use this instead of reading config/api_keys.json directly in modules.
    """
    val = get_secret(key, fallback_file=fallback_file)
    if val:
        return val
    if env_var:
        env_val = os.getenv(env_var, "").strip()
        if env_val:
            return env_val
    return default
