"""
network_check — quick one-shot check of internet latency, DNS, local Ollama, and ClamAV.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import time
import urllib.request
from pathlib import Path

PLUGIN = {
    "name": "network_check",
    "description": (
        "Checks internet connectivity, TCP latency, Gemini API DNS reachability, local Ollama "
        "server status/models, and ClamAV installation/database readiness. Use for 'check internet', "
        "'check ping', 'network status', 'is ollama running', or 'is clamav ready'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": [],
    },
    "tier": "extra",
}


def _tcp_ms(host: str, port: int, timeout: float = 2.5) -> float | None:
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return (time.perf_counter() - t0) * 1000.0
    except Exception:
        return None


def _check_dns(host: str) -> bool:
    try:
        socket.gethostbyname(host)
        return True
    except Exception:
        return False


def _check_ollama() -> str:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2.5) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
        models = [m.get("name", "?") for m in (data.get("models") or [])]
        if models:
            return f"ONLINE ({len(models)} models: {', '.join(models[:4])})"
        return "ONLINE (0 models pulled)"
    except Exception:
        return "OFFLINE (127.0.0.1:11434 unreachable)"


def _check_clamav() -> str:
    candidates = [shutil.which("clamscan")]
    if platform.system() == "Windows":
        candidates.append(r"C:\Program Files\ClamAV\clamscan.exe")
    exe = next((c for c in candidates if c and Path(c).is_file()), None)
    if not exe:
        return "NOT FOUND"
    db_dir = Path(exe).parent / "database"
    cvds = list(db_dir.glob("*.cvd")) + list(db_dir.glob("*.cld")) if db_dir.is_dir() else []
    if cvds:
        return f"READY ({len(cvds)} DB files)"
    return "INSTALLED (database missing — run freshclam)"


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        cf_ms = _tcp_ms("1.1.1.1", 443)
        gg_ms = _tcp_ms("8.8.8.8", 53)
        gemini_dns = _check_dns("generativelanguage.googleapis.com")
        ollama_status = _check_ollama()
        clam_status = _check_clamav()

        net_line = (
            f"Internet: ONLINE (1.1.1.1: {cf_ms:.0f} ms)"
            if cf_ms is not None
            else (
                f"Internet: ONLINE (8.8.8.8: {gg_ms:.0f} ms)"
                if gg_ms is not None
                else "Internet: OFFLINE"
            )
        )
        lines = [
            net_line,
            f"Gemini API DNS: {'OK' if gemini_dns else 'FAILED'}",
            f"Ollama Local: {ollama_status}",
            f"ClamAV: {clam_status}",
        ]
        res = "\n".join(lines)
    except Exception as exc:
        res = f"network_check failed: {exc}"
    if player:
        try:
            player.write_log(f"MAYA: {res}")
        except Exception:
            pass
    return res
