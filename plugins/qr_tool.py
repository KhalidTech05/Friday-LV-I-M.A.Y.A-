"""
qr_tool — offline QR code generator for URLs, plain text, or Wi-Fi credentials.

Security:
  - Always generates locally/offline (never sends Wi-Fi passwords to any online API).
  - Uses `qrcode` (with Pillow) or `segno` if installed.
  - Saves PNGs to memory/qr_codes/ and opens the image on Windows for instant phone scanning.
"""
from __future__ import annotations

import os
import platform
import time
from pathlib import Path

PLUGIN = {
    "name": "qr_tool",
    "description": (
        "Generates a scannable offline QR code image (PNG) for any URL, plain text, "
        "or Wi-Fi network credentials (SSID + password) and opens it so you can scan it "
        "with your phone. Use for 'make a QR code for ...', 'generate Wi-Fi QR code', "
        "or 'QR code for this link'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "content": {
                "type": "STRING",
                "description": "URL or text to encode (leave empty when generating a Wi-Fi QR).",
            },
            "ssid": {
                "type": "STRING",
                "description": "Wi-Fi network name (for Wi-Fi QR codes).",
            },
            "password": {
                "type": "STRING",
                "description": "Wi-Fi password (for Wi-Fi QR codes).",
            },
            "encryption": {
                "type": "STRING",
                "description": "Wi-Fi encryption: WPA (default), WEP, or nopass.",
            },
            "hidden": {
                "type": "BOOLEAN",
                "description": "Whether the Wi-Fi network is hidden (default false).",
            },
            "open_image": {
                "type": "BOOLEAN",
                "description": "Open the generated PNG immediately for phone scanning (default true).",
            },
        },
        "required": [],
    },
    "tier": "extra",
}


def _escape_wifi(val: str) -> str:
    return (
        val.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace(":", "\\:")
        .replace('"', '\\"')
    )


def _build_payload(parameters: dict) -> tuple[str, str]:
    ssid = str(parameters.get("ssid") or "").strip()
    if ssid:
        pw = str(parameters.get("password") or "")
        enc = str(parameters.get("encryption") or "WPA").strip().upper()
        if enc not in ("WPA", "WEP", "NOPASS"):
            enc = "WPA"
        enc_val = "nopass" if enc == "NOPASS" else enc
        hidden = str(parameters.get("hidden") or "").lower() in ("true", "1", "yes")
        h_flag = "true" if hidden else "false"
        payload = f"WIFI:T:{enc_val};S:{_escape_wifi(ssid)};P:{_escape_wifi(pw)};H:{h_flag};;"
        return payload, "wifi"
    content = str(parameters.get("content") or "").strip()
    if not content:
        raise ValueError("Provide either 'content' (URL/text) or 'ssid' (for a Wi-Fi QR code).")
    return content, "qr"


def _save_qr_png(payload: str, out_path: Path) -> str:
    try:
        import qrcode  # type: ignore
        img = qrcode.make(payload)
        img.save(out_path)
        return "qrcode"
    except ImportError:
        pass
    try:
        import segno  # type: ignore
        qr = segno.make(payload, micro=False)
        qr.save(str(out_path), scale=8, border=3)
        return "segno"
    except ImportError:
        pass
    raise RuntimeError(
        "No offline QR library installed. Run: pip install qrcode[pil] (or pip install segno)"
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        payload, kind = _build_payload(parameters)
        out_dir = Path(__file__).resolve().parent.parent / "memory" / "qr_codes"
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        out_path = out_dir / f"{kind}_{stamp}.png"
        backend = _save_qr_png(payload, out_path)

        open_img = parameters.get("open_image")
        should_open = True if open_img is None else str(open_img).lower() not in ("false", "0", "no")
        opened = False
        if should_open and platform.system() == "Windows":
            try:
                os.startfile(str(out_path))  # type: ignore[attr-defined]
                opened = True
            except Exception:
                pass

        label = "Wi-Fi QR code" if kind == "wifi" else "QR code"
        open_note = " and opened it on screen" if opened else ""
        res = f"Generated offline {label} ({backend}){open_note}: {out_path}"
    except Exception as exc:
        res = f"qr_tool: {exc}"
    if player:
        try:
            player.write_log(f"MAYA: {res}")
        except Exception:
            pass
    return res
