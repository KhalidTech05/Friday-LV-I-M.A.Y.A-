"""
media_control — play/pause, next, previous and volume for whatever is playing
(Spotify, YouTube in the browser, VLC, ...).

Windows sends the real media keys, so it controls the app that currently owns
media. macOS drives Spotify or Music through AppleScript. Linux uses playerctl.
"""
from __future__ import annotations

import platform
import shutil
import subprocess

PLUGIN = {
    "name": "media_control",
    "description": (
        "Controls media playback and volume: play, pause, next track, previous "
        "track, volume up/down, mute. Use for 'pause the music', 'next song', "
        "'skip', 'louder', 'turn it down', 'mute'. It controls what is ALREADY "
        "playing; to start a specific YouTube video use the YouTube tools."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "play_pause, play, pause, next, previous, stop, volume_up, volume_down, mute"},
            "steps": {"type": "INTEGER", "description": "How many volume steps (each ≈2%), default 5, max 25"},
        },
        "required": ["action"],
    },
    "tier": "extra",
}

_SYS = platform.system()
_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}

_ALIASES = {
    "toggle": "play_pause", "playpause": "play_pause", "play/pause": "play_pause",
    "resume": "play", "skip": "next", "forward": "next", "back": "previous", "prev": "previous",
    "louder": "volume_up", "up": "volume_up", "quieter": "volume_down", "down": "volume_down",
    "softer": "volume_down", "unmute": "mute",
}

# Windows virtual-key codes
_VK = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2,
       "volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD}


def _win_key(vk: int, times: int = 1) -> None:
    import ctypes
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)          # key down
        user32.keybd_event(vk, 0, 2, 0)          # key up (KEYEVENTF_KEYUP)


def _osa(script: str) -> str:
    p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=8)
    return (p.stdout or "").strip()


def _mac_player() -> str:
    for app in ("Spotify", "Music"):
        if _osa(f'application "{app}" is running') == "true":
            return app
    return ""


def _run_cmd(cmd: list[str]) -> None:
    subprocess.run(cmd, capture_output=True, timeout=8, check=True)


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = (parameters.get("action") or "").strip().lower().replace(" ", "_")
    action = _ALIASES.get(action, action)
    try:
        steps = max(1, min(25, int(parameters.get("steps") or 5)))
    except (TypeError, ValueError):
        steps = 5
    valid = {"play_pause", "play", "pause", "next", "previous", "stop", "volume_up", "volume_down", "mute"}
    if action not in valid:
        return "Sir, I can play, pause, skip, go back, change the volume or mute."

    try:
        if _SYS == "Windows":
            # Windows has one toggle key; play and pause both use it.
            key = "play_pause" if action in ("play", "pause") else action
            vol = key in ("volume_up", "volume_down")
            _win_key(_VK[key], steps if vol else 1)
        elif _SYS == "Darwin":
            if action in ("volume_up", "volume_down"):
                delta = 2 * steps * (1 if action == "volume_up" else -1)
                _osa(f"set volume output volume (((output volume of (get volume settings)) + {delta}) as integer)")
            elif action == "mute":
                muted = _osa("output muted of (get volume settings)") == "true"
                _osa(f"set volume output muted {'false' if muted else 'true'}")
            else:
                app = _mac_player()
                if not app:
                    return "Sir, neither Spotify nor Music is open."
                verb = {"play_pause": "playpause", "play": "play", "pause": "pause",
                        "next": "next track", "previous": "previous track", "stop": "pause"}[action]
                _osa(f'tell application "{app}" to {verb}')
        else:
            if action in ("volume_up", "volume_down", "mute"):
                sign = "+" if action == "volume_up" else "-"
                if shutil.which("pactl"):
                    if action == "mute":
                        _run_cmd(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
                    else:
                        _run_cmd(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{sign}{2 * steps}%"])
                elif shutil.which("amixer"):
                    _run_cmd(["amixer", "set", "Master", "toggle"] if action == "mute"
                             else ["amixer", "set", "Master", f"{2 * steps}%{sign}"])
                else:
                    return "Sir, I need pactl or amixer installed to change the volume on Linux."
            else:
                if not shutil.which("playerctl"):
                    return "Sir, install 'playerctl' so I can control media on Linux."
                cmd = {"play_pause": "play-pause", "play": "play", "pause": "pause",
                       "next": "next", "previous": "previous", "stop": "stop"}[action]
                _run_cmd(["playerctl", cmd])
    except Exception as e:
        return f"Sir, the media command failed: {e}"

    said = {"play_pause": "Toggled play/pause.", "play": "Playing.", "pause": "Paused.",
            "next": "Next track.", "previous": "Previous track.", "stop": "Stopped.",
            "volume_up": "Volume up.", "volume_down": "Volume down.", "mute": "Mute toggled."}[action]
    return said + (" (Sent the media key; I cannot confirm what is playing.)"
                   if action in ("play_pause", "play", "pause", "next", "previous") and _SYS == "Windows" else "")
