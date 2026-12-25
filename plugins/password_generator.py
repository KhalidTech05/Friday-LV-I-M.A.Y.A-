"""
password_generator — makes a strong random password and puts it on the clipboard.

The password is NEVER spoken, logged or returned to the model: it goes straight to
the clipboard and is wiped from it after 45 seconds (if it is still there).
Uses Python's `secrets` module (cryptographically secure).
"""
from __future__ import annotations

import base64
import os
import platform
import secrets
import shutil
import string
import subprocess
import threading

PLUGIN = {
    "name": "password_generator",
    "description": (
        "Generates a strong random password and copies it to the clipboard without "
        "reading it aloud. Use for 'make me a password', 'generate a strong password "
        "of 20 characters'. Tell the user it is on the clipboard; never try to say it."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "length": {"type": "INTEGER", "description": "Length 8–64 (default 20)"},
            "symbols": {"type": "BOOLEAN", "description": "Include symbols like !@#$ (default true)"},
        },
        "required": [],
    },
    "tier": "extra",
}

_SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?"
_WIPE_AFTER = 45.0
_SYS = platform.system()
_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}


def _ps(script: str) -> str:
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, timeout=10, **_CNW)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "PowerShell failed").strip()[:200])
    return p.stdout


def _cmd(kind: str):
    """The clipboard command for this OS, or None. kind: 'copy' | 'paste'."""
    if _SYS == "Darwin":
        return ["pbcopy"] if kind == "copy" else ["pbpaste"]
    if shutil.which("wl-copy"):
        return ["wl-copy"] if kind == "copy" else ["wl-paste", "--no-newline"]
    if shutil.which("xclip"):
        return (["xclip", "-selection", "clipboard"] if kind == "copy"
                else ["xclip", "-selection", "clipboard", "-o"])
    if shutil.which("xsel"):
        return (["xsel", "--clipboard", "--input"] if kind == "copy"
                else ["xsel", "--clipboard", "--output"])
    return None


def _set(text: str) -> None:
    if _SYS == "Windows":
        b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
        _ps("Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString("
            f"[Convert]::FromBase64String('{b64}')))")
        return
    c = _cmd("copy")
    if not c:
        raise RuntimeError("no clipboard tool found (install wl-clipboard, xclip or xsel)")
    subprocess.run(c, input=text.encode("utf-8"), timeout=10, check=True,
                   env=dict(os.environ, LANG="en_US.UTF-8"))


def _get() -> str:
    if _SYS == "Windows":
        out = _ps("$t = Get-Clipboard -Raw; if ($null -eq $t) { $t = '' }; "
                  "[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($t))").strip()
        return base64.b64decode(out).decode("utf-8", "replace") if out else ""
    c = _cmd("paste")
    if not c:
        return ""
    p = subprocess.run(c, capture_output=True, timeout=10, env=dict(os.environ, LANG="en_US.UTF-8"))
    return p.stdout.decode("utf-8", "replace")


def _wipe_later(secret: str) -> None:
    def _wipe():
        try:
            if _get() == secret:      # only clear it if it is still OUR password
                _set("")
        except Exception:
            pass
    t = threading.Timer(_WIPE_AFTER, _wipe)
    t.daemon = True
    t.start()


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        length = max(8, min(64, int(parameters.get("length") or 20)))
    except (TypeError, ValueError):
        length = 20
    use_symbols = parameters.get("symbols")
    use_symbols = True if use_symbols is None else str(use_symbols).lower() not in ("false", "0", "no")

    pools = [string.ascii_lowercase, string.ascii_uppercase, string.digits] + ([_SYMBOLS] if use_symbols else [])
    alphabet = "".join(pools)
    chars = [secrets.choice(p) for p in pools]                       # one of each kind
    chars += [secrets.choice(alphabet) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    password = "".join(chars)

    try:
        _set(password)
    except Exception as e:
        return f"Sir, I made a password but could not copy it to the clipboard: {e}"
    _wipe_later(password)
    return (f"Generated a {length}-character password and copied it to the clipboard. "
            f"I will not read it out loud. It clears from the clipboard in 45 seconds — paste it now.")
