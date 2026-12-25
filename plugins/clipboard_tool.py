"""
clipboard_tool — read, write or clear the system clipboard by voice.

Windows uses PowerShell (text travels as base64, so Arabic/French accents survive),
macOS uses pbcopy/pbpaste, Linux uses wl-clipboard, xclip or xsel (whichever exists).
"""
from __future__ import annotations

import base64
import os
import platform
import shutil
import subprocess

PLUGIN = {
    "name": "clipboard_tool",
    "description": (
        "Reads, writes or clears the computer's clipboard. Use for 'read what I "
        "copied', 'what's in my clipboard', 'put this text in the clipboard', "
        "'copy this', 'clear the clipboard'. To act on copied text (translate, "
        "summarise, fix) read it first, then use the other tools."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "read, write or clear"},
            "text": {"type": "STRING", "description": "Text to place on the clipboard (write only)"},
        },
        "required": ["action"],
    },
    "tier": "extra",
}

_SYS = platform.system()
_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}
_MAX_WRITE = 18_000     # base64 of this still fits a Windows command line
_MAX_READ = 3_000       # what is handed back to the model


def _ps(script: str, timeout: int = 10) -> str:
    p = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=timeout, **_CNW)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "PowerShell failed").strip()[:200])
    return p.stdout


def get_text() -> str:
    if _SYS == "Windows":
        out = _ps("$t = Get-Clipboard -Raw; if ($null -eq $t) { $t = '' }; "
                  "[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($t))").strip()
        return base64.b64decode(out).decode("utf-8", "replace") if out else ""
    env = dict(os.environ, LANG="en_US.UTF-8")
    if _SYS == "Darwin":
        cmd = ["pbpaste"]
    elif shutil.which("wl-paste"):
        cmd = ["wl-paste", "--no-newline"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard", "-o"]
    elif shutil.which("xsel"):
        cmd = ["xsel", "--clipboard", "--output"]
    else:
        raise RuntimeError("no clipboard tool found (install wl-clipboard, xclip or xsel)")
    p = subprocess.run(cmd, capture_output=True, timeout=10, env=env)
    return p.stdout.decode("utf-8", "replace")


def set_text(text: str) -> None:
    if _SYS == "Windows":
        b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
        _ps("Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString("
            f"[Convert]::FromBase64String('{b64}')))")
        return
    env = dict(os.environ, LANG="en_US.UTF-8")
    if _SYS == "Darwin":
        cmd = ["pbcopy"]
    elif shutil.which("wl-copy"):
        cmd = ["wl-copy"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard"]
    elif shutil.which("xsel"):
        cmd = ["xsel", "--clipboard", "--input"]
    else:
        raise RuntimeError("no clipboard tool found (install wl-clipboard, xclip or xsel)")
    subprocess.run(cmd, input=text.encode("utf-8"), timeout=10, env=env, check=True)


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = (parameters.get("action") or "").strip().lower()
    try:
        if action in ("read", "get", "paste", "show"):
            text = get_text()
            if not text.strip():
                return "The clipboard is empty, or holds something that is not text (an image or a file)."
            if len(text) > _MAX_READ:
                return (f"The clipboard holds {len(text)} characters. The first part: "
                        f"{text[:_MAX_READ]} … (cut off)")
            return f"The clipboard says: {text}"
        if action in ("write", "set", "copy"):
            text = parameters.get("text")
            if not text:
                return "Sir, tell me what text to put on the clipboard."
            text = str(text)
            if len(text) > _MAX_WRITE:
                return f"Sir, that is too long for me to copy safely ({len(text)} characters)."
            set_text(text)
            return f"Copied {len(text)} characters to the clipboard."
        if action in ("clear", "empty"):
            set_text("")
            return "Clipboard cleared."
        return "Sir, I can read, write or clear the clipboard."
    except Exception as e:
        return f"Sir, the clipboard failed: {e}"
