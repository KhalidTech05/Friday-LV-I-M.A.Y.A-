"""
process_manager — inspect top RAM/CPU hogs, check/stop Ollama models, or safely close a process.

Safety:
  - Critical Windows system processes are strictly protected from termination.
  - Stopping/killing a process requires confirm=true (except ollama_stop which safely unloads RAM).
"""
from __future__ import annotations

import json
import platform
import subprocess
import urllib.request

PLUGIN = {
    "name": "process_manager",
    "description": (
        "Inspect top RAM/CPU processes, check or unload local Ollama models to free RAM, "
        "or safely close a heavy app. Use for 'what is eating my RAM', 'top processes', "
        "'free RAM', 'stop ollama', 'unload qwen', or 'close chrome'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "One of: top (default), ollama_ps, ollama_stop, kill",
            },
            "target": {
                "type": "STRING",
                "description": "Process name/PID to close, or Ollama model name (optional for ollama_stop).",
            },
            "limit": {
                "type": "INTEGER",
                "description": "How many top processes to show (default 8, max 20).",
            },
            "confirm": {
                "type": "BOOLEAN",
                "description": "Must be true to actually kill a process.",
            },
        },
        "required": [],
    },
    "tier": "extra",
}

_SYS = platform.system()
_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}
_PROTECTED = {
    "system", "idle", "smss", "csrss", "wininit", "services", "lsass",
    "svchost", "winlogon", "dwm", "explorer", "fontdrvhost", "registry",
    "memory compression", "msmpeng", "securityhealthservice",
}


def _ollama_loaded() -> list[dict]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=3) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
        return data.get("models") or []
    except Exception:
        return []


def _top_processes(limit: int) -> str:
    limit = max(3, min(20, int(limit or 8)))
    lines: list[str] = []
    try:
        import psutil  # type: ignore
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                mi = p.info.get("memory_info")
                mb = (mi.rss / (1024 * 1024)) if mi else 0.0
                procs.append((mb, p.info.get("name") or "?", p.info.get("pid")))
            except Exception:
                continue
        procs.sort(key=lambda x: x[0], reverse=True)
        vm = psutil.virtual_memory()
        lines.append(
            f"RAM: {vm.percent:.0f}% used ({vm.used / (1024**3):.1f} / {vm.total / (1024**3):.1f} GB)."
        )
        for mb, name, pid in procs[:limit]:
            lines.append(f"- {name} (PID {pid}): {mb:.0f} MB")
    except Exception:
        if _SYS == "Windows":
            cmd = (
                f"Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First {limit} "
                "Name, Id, @{Name='MB';Expression={[math]::Round($_.WorkingSet64/1MB,0)}} | "
                "ConvertTo-Json -Compress"
            )
            p = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                capture_output=True, text=True, timeout=10, **_CNW,
            )
            if p.returncode == 0 and p.stdout.strip():
                rows = json.loads(p.stdout)
                if isinstance(rows, dict):
                    rows = [rows]
                lines.append("Top RAM processes:")
                for r in rows:
                    lines.append(f"- {r.get('Name')} (PID {r.get('Id')}): {r.get('MB')} MB")
            else:
                return f"Could not inspect processes: {(p.stderr or '').strip()[:160]}"
        else:
            return "psutil is not installed and PowerShell is unavailable."

    loaded = _ollama_loaded()
    if loaded:
        names = ", ".join(m.get("name", "?") for m in loaded)
        lines.append(f"Ollama loaded in memory: {names} (say 'stop ollama' to free RAM).")
    return "\n".join(lines)


def _ollama_ps() -> str:
    loaded = _ollama_loaded()
    if not loaded:
        return "No Ollama models are currently loaded in memory."
    out = ["Ollama loaded models:"]
    for m in loaded:
        sz_gb = float(m.get("size", 0) or 0) / (1024 ** 3)
        out.append(f"- {m.get('name', '?')} ({sz_gb:.2f} GB)")
    return "\n".join(out)


def _ollama_stop(target: str) -> str:
    models = [target.strip()] if target.strip() else [m.get("name", "") for m in _ollama_loaded()]
    models = [m for m in models if m]
    if not models:
        return "No running Ollama model to stop."
    stopped: list[str] = []
    errors: list[str] = []
    for m in models:
        try:
            p = subprocess.run(
                ["ollama", "stop", m],
                capture_output=True, text=True, timeout=15, **_CNW,
            )
            if p.returncode == 0:
                stopped.append(m)
            else:
                errors.append(f"{m}: {(p.stderr or 'failed').strip()[:80]}")
        except Exception as exc:
            errors.append(f"{m}: {exc}")
    parts = []
    if stopped:
        parts.append("Unloaded from RAM: " + ", ".join(stopped))
    if errors:
        parts.append("Errors: " + "; ".join(errors))
    return ". ".join(parts)


def _kill_process(target: str, confirm: bool) -> str:
    name = (target or "").strip()
    if not name:
        return "Tell me which process name or PID to close."
    clean = name.lower().removesuffix(".exe")
    if clean in _PROTECTED:
        return f"Refused: '{name}' is a protected Windows system process."
    if not confirm:
        return f"Safety check: call process_manager with action='kill', target='{name}', confirm=true to close it."
    try:
        if name.isdigit():
            pid = int(name)
            import psutil  # type: ignore
            proc = psutil.Process(pid)
            pname = proc.name().lower().removesuffix(".exe")
            if pname in _PROTECTED:
                return f"Refused: PID {pid} ({proc.name()}) is protected."
            proc.terminate()
            return f"Sent close request to {proc.name()} (PID {pid})."
        if _SYS == "Windows":
            exe = name if name.lower().endswith(".exe") else f"{name}.exe"
            p = subprocess.run(
                ["taskkill", "/IM", exe, "/F"],
                capture_output=True, text=True, timeout=10, **_CNW,
            )
            if p.returncode == 0:
                return f"Closed {exe}."
            return f"Could not close {exe}: {(p.stderr or p.stdout).strip()[:140]}"
        return "Non-Windows name kill requires psutil with a PID."
    except Exception as exc:
        return f"Failed to close '{name}': {exc}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str(parameters.get("action") or "top").strip().lower()
    target = str(parameters.get("target") or "").strip()
    limit = parameters.get("limit") or 8
    confirm = str(parameters.get("confirm") or "").lower() in ("true", "1", "yes")
    try:
        if action == "ollama_ps":
            res = _ollama_ps()
        elif action == "ollama_stop":
            res = _ollama_stop(target)
        elif action == "kill":
            res = _kill_process(target, confirm)
        else:
            res = _top_processes(int(limit))
    except Exception as exc:
        res = f"process_manager failed: {exc}"
    if player:
        try:
            player.write_log(f"MAYA: {res}")
        except Exception:
            pass
    return res
