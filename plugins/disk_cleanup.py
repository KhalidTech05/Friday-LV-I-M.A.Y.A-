"""
disk_cleanup — check drive free space and safely clean Temp, __pycache__, or Recycle Bin.

Safety:
  - report mode is read-only.
  - clean_temp and empty_recycle_bin require confirm=true.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

PLUGIN = {
    "name": "disk_cleanup",
    "description": (
        "Checks free/used space on drives (C:, F:, etc.) and size of temporary files, "
        "and safely clears Temp, Maya __pycache__, or the Recycle Bin when confirmed. "
        "Use for 'disk space', 'clean temp files', 'empty recycle bin', or 'free up storage'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "One of: report (default), clean_temp, clean_pycache, empty_recycle_bin",
            },
            "confirm": {
                "type": "BOOLEAN",
                "description": "Must be true to delete Temp files or empty the Recycle Bin.",
            },
        },
        "required": [],
    },
    "tier": "extra",
}

_SYS = platform.system()
_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}


def _dir_size_mb(path: Path) -> float:
    total = 0
    if not path.is_dir():
        return 0.0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += (Path(root) / f).stat().st_size
            except Exception:
                pass
    return total / (1024 * 1024)


def _drive_lines() -> list[str]:
    lines: list[str] = []
    if _SYS == "Windows":
        for letter in "CDEFGH":
            p = Path(f"{letter}:\\")
            if p.exists():
                try:
                    u = shutil.disk_usage(p)
                    lines.append(
                        f"- {letter}:\\  {u.free / (1024**3):.1f} GB free / {u.total / (1024**3):.1f} GB total"
                    )
                except Exception:
                    pass
    else:
        u = shutil.disk_usage("/")
        lines.append(f"- /  {u.free / (1024**3):.1f} GB free / {u.total / (1024**3):.1f} GB total")
    return lines


def _report() -> str:
    tmp_dir = Path(tempfile.gettempdir())
    proj_root = Path(__file__).resolve().parent.parent
    pycaches = [p for p in proj_root.rglob("__pycache__") if p.is_dir()]
    cache_mb = sum(_dir_size_mb(p) for p in pycaches)
    lines = ["Disk space:"] + _drive_lines()
    lines.append(f"- Temp folder ({tmp_dir}): {_dir_size_mb(tmp_dir):.1f} MB")
    lines.append(f"- Maya __pycache__ ({len(pycaches)} folders): {cache_mb:.1f} MB")
    return "\n".join(lines)


def _clean_temp(confirm: bool) -> str:
    tmp_dir = Path(tempfile.gettempdir())
    if not confirm:
        return (
            f"Safety check: Temp folder is {_dir_size_mb(tmp_dir):.1f} MB. "
            "Call disk_cleanup with action='clean_temp', confirm=true to remove unlocked temp files."
        )
    removed_files = 0
    freed_bytes = 0
    skipped = 0
    for item in tmp_dir.iterdir():
        try:
            if item.is_file() or item.is_symlink():
                sz = item.stat().st_size
                item.unlink()
                removed_files += 1
                freed_bytes += sz
            elif item.is_dir():
                sz = int(_dir_size_mb(item) * 1024 * 1024)
                shutil.rmtree(item)
                removed_files += 1
                freed_bytes += sz
        except Exception:
            skipped += 1
    return (
        f"Cleaned {removed_files} temp items (~{freed_bytes / (1024*1024):.1f} MB freed; "
        f"{skipped} locked/in-use items skipped)."
    )


def _clean_pycache() -> str:
    proj_root = Path(__file__).resolve().parent.parent
    pycaches = [p for p in proj_root.rglob("__pycache__") if p.is_dir()]
    removed = 0
    for d in pycaches:
        try:
            shutil.rmtree(d)
            removed += 1
        except Exception:
            pass
    return f"Removed {removed} Maya __pycache__ folders."


def _empty_recycle_bin(confirm: bool) -> str:
    if _SYS != "Windows":
        return "Recycle Bin cleanup is only supported on Windows."
    if not confirm:
        return "Safety check: call disk_cleanup with action='empty_recycle_bin', confirm=true to empty it."
    p = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
        capture_output=True, text=True, timeout=20, **_CNW,
    )
    if p.returncode == 0:
        return "Recycle Bin emptied."
    return f"Could not empty Recycle Bin: {(p.stderr or '').strip()[:140]}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str(parameters.get("action") or "report").strip().lower()
    confirm = str(parameters.get("confirm") or "").lower() in ("true", "1", "yes")
    try:
        if action == "clean_temp":
            res = _clean_temp(confirm)
        elif action == "clean_pycache":
            res = _clean_pycache()
        elif action == "empty_recycle_bin":
            res = _empty_recycle_bin(confirm)
        else:
            res = _report()
    except Exception as exc:
        res = f"disk_cleanup failed: {exc}"
    if player:
        try:
            player.write_log(f"MAYA: {res}")
        except Exception:
            pass
    return res
