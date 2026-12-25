"""maya/health_check.py — Fast, zero-network startup health check for MAYA (Phase 13)."""
from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def run_health_check(base_dir: Path | None = None) -> dict:
    """Return a lightweight local readiness snapshot without network calls."""
    root = Path(base_dir) if base_dir is not None else BASE_DIR

    # API key presence (never exposes the key itself)
    api_status = "MISSING"
    api_file = root / "config" / "api_keys.json"
    if api_file.exists():
        try:
            cfg = json.loads(api_file.read_text(encoding="utf-8"))
            if cfg.get("gemini_api_key"):
                api_status = "OK"
            elif cfg.get("local_only"):
                api_status = "LOCAL"
        except Exception:
            api_status = "ERR"

    # Memory store presence
    mem_db = root / "memory" / "maya_memory.sqlite3"
    mem_json = root / "memory" / "long_term.json"
    mem_status = "OK" if (mem_db.exists() or mem_json.exists()) else "EMPTY"

    # Plugin count
    plug_dir = root / "plugins"
    plugins_count = 0
    if plug_dir.exists():
        plugins_count = sum(
            1 for p in plug_dir.glob("*.py") if not p.name.startswith("_")
        )

    # Proactive availability
    proactive_status = "ON" if (root / "actions" / "proactive.py").exists() else "OFF"

    # Self-evolution mode
    evo_status = "OFF"
    evo_flag = root / "memory" / "evolution" / "enabled.flag"
    evo_cfg = root / "memory" / "evolution" / "config.json"
    if evo_flag.exists():
        evo_status = "DRAFT"
        if evo_cfg.exists():
            try:
                ec = json.loads(evo_cfg.read_text(encoding="utf-8"))
                evo_status = str(ec.get("auto_mode", "draft")).upper()
            except Exception:
                evo_status = "DRAFT"

    return {
        "api_key": api_status,
        "memory": mem_status,
        "plugins": plugins_count,
        "proactive": proactive_status,
        "evolution": evo_status,
    }


def format_health_line(base_dir: Path | None = None) -> str:
    """Single-line status string formatted for COMMUNICATIONS // LOG."""
    h = run_health_check(base_dir)
    return (
        f"SYS: HEALTH CHECK — KEY={h['api_key']} | MEM={h['memory']} | "
        f"PLUGINS={h['plugins']} | PROACTIVE={h['proactive']} | EVO={h['evolution']}"
    )
