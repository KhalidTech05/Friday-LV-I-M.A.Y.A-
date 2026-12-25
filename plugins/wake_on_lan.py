"""
wake_on_lan — switch on another computer (or NAS, server) on your network by
sending it a "magic packet".

Register devices in ⚙ → PLUGIN SETTINGS as  name=MAC  pairs separated by commas,
for example:   desktop=AA:BB:CC:DD:EE:FF, nas=11-22-33-44-55-66
The target machine must have Wake-on-LAN enabled in its BIOS and network adapter.
"""
from __future__ import annotations

import re
import socket

PLUGIN = {
    "name": "wake_on_lan",
    "description": (
        "Wakes up another computer on the local network using Wake-on-LAN. Use for "
        "'turn on my desktop', 'wake the NAS', 'start my other PC'. Pass the device "
        "name registered in settings, or a MAC address directly."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "device": {"type": "STRING", "description": "Registered device name, or a MAC address like AA:BB:CC:DD:EE:FF"},
        },
        "required": ["device"],
    },
    "tier": "extra",
}

PLUGIN_SETTINGS = {
    "namespace": "wake_on_lan",
    "title": "Wake-on-LAN devices",
    "fields": [
        {"key": "devices", "label": "Devices  (name=MAC, comma-separated)", "type": "text", "default": "",
         "placeholder": "desktop=AA:BB:CC:DD:EE:FF, nas=11:22:33:44:55:66"},
        {"key": "broadcast", "label": "Broadcast address (optional)", "type": "text", "default": "255.255.255.255"},
    ],
}

_MAC = re.compile(r"^([0-9a-fA-F]{2}[:\-]?){5}[0-9a-fA-F]{2}$")


def _clean_mac(mac: str) -> bytes | None:
    mac = mac.strip()
    if not _MAC.match(mac):
        return None
    return bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", mac))


def _devices(raw: str) -> dict[str, str]:
    out = {}
    for part in str(raw or "").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip():
                out[k.strip().lower()] = v.strip()
    return out


def run(parameters: dict, player=None, session_memory=None) -> str:
    target = (parameters.get("device") or "").strip()
    if not target:
        return "Sir, which device should I wake?"
    try:
        from memory.config_manager import get_plugin_config
        cfg = get_plugin_config("wake_on_lan")
    except Exception:
        cfg = {}
    devs = _devices(cfg.get("devices", ""))
    mac_text = devs.get(target.lower(), target)
    mac = _clean_mac(mac_text)
    if mac is None:
        known = ", ".join(devs) or "none yet"
        return (f"Sir, '{target}' is not a registered device or a valid MAC address. "
                f"Registered devices: {known}. Add them in plugin settings.")
    broadcast = str(cfg.get("broadcast") or "255.255.255.255").strip()
    packet = b"\xff" * 6 + mac * 16
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            for port in (9, 7):
                s.sendto(packet, (broadcast, port))
        return (f"Sent the wake-up signal to {target}. It can take up to a minute to boot "
                f"(I cannot confirm it woke; Wake-on-LAN must be enabled on that machine).")
    except Exception as e:
        return f"Sir, I could not send the wake-up packet: {e}"
