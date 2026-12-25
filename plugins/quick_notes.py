"""
quick_notes — voice notes and a to-do list, stored locally in ~/.maya/notes.json.

Nothing leaves the machine. Items are either "note" or "todo". Deleting everything
at once is deliberately NOT offered; only finished to-dos can be cleared in bulk.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path

PLUGIN = {
    "name": "quick_notes",
    "description": (
        "Saves quick notes and manages a to-do list. Use for 'note that…', 'write "
        "this down', 'add buy bread to my to-do', 'what's on my list', 'mark X as "
        "done', 'delete that note', 'search my notes for…'. Actions: add, list, "
        "done, remove, search, clear_done. For one-off timed alerts use the "
        "reminder tool instead."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "add, list, done, remove, search or clear_done"},
            "kind": {"type": "STRING", "description": "note or todo (default: todo for tasks, note otherwise)"},
            "text": {"type": "STRING", "description": "Content to add, or words identifying an item for done/remove/search"},
            "id": {"type": "INTEGER", "description": "Item number, when the user says 'number 3'"},
        },
        "required": ["action"],
    },
    "tier": "extra",
}

_LOCK = threading.Lock()
_PATH = Path.home() / ".maya" / "notes.json"


def _load() -> dict:
    try:
        d = json.loads(_PATH.read_text(encoding="utf-8"))
        if isinstance(d.get("items"), list):
            return d
    except Exception:
        pass
    return {"next_id": 1, "items": []}


def _save(d: dict) -> None:
    _PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=_PATH.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _PATH)          # atomic: a crash cannot leave half a file


def _pick(items: list, ident, text: str):
    """Find one item by number or by words. Returns (item, error)."""
    if ident not in (None, ""):
        try:
            ident = int(ident)
        except (TypeError, ValueError):
            return None, "Sir, that is not a valid item number."
        for it in items:
            if it["id"] == ident:
                return it, ""
        return None, f"I have no item number {ident}."
    t = (text or "").strip().lower()
    if not t:
        return None, "Tell me which item — its number or a few of its words."
    hits = [it for it in items if t in it["text"].lower()]
    if len(hits) == 1:
        return hits[0], ""
    if not hits:
        return None, f"Nothing matches '{text}'."
    return None, "More than one item matches: " + "; ".join(f"#{h['id']} {h['text']}" for h in hits[:5])


def _line(it: dict) -> str:
    mark = "[x] " if it.get("done") else ""
    return f"#{it['id']} ({it['kind']}) {mark}{it['text']}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = (parameters.get("action") or "").strip().lower()
    kind = (parameters.get("kind") or "").strip().lower()
    text = (parameters.get("text") or "").strip()
    ident = parameters.get("id")
    try:
        with _LOCK:
            d = _load()
            items = d["items"]

            if action == "add":
                if not text:
                    return "Sir, what should I write down?"
                kind = kind if kind in ("note", "todo") else "note"
                it = {"id": d["next_id"], "kind": kind, "text": text[:2000], "done": False,
                      "created": datetime.now().isoformat(timespec="minutes")}
                d["next_id"] += 1
                items.append(it)
                _save(d)
                return f"Saved as {kind} number {it['id']}: {it['text']}"

            if action == "list":
                sel = [i for i in items if kind in ("", i["kind"])]
                if kind == "todo":
                    open_ = [i for i in sel if not i["done"]]
                    done_n = len(sel) - len(open_)
                    if not open_:
                        return "Your to-do list is empty." + (f" ({done_n} finished.)" if done_n else "")
                    return (f"{len(open_)} to-do item(s): " + "; ".join(_line(i) for i in open_)
                            + (f". {done_n} finished." if done_n else ""))
                if not sel:
                    return "Nothing saved yet."
                return f"{len(sel)} item(s): " + "; ".join(_line(i) for i in sel[-25:])

            if action == "search":
                if not text:
                    return "Sir, what should I search for?"
                hits = [i for i in items if text.lower() in i["text"].lower()]
                return ("; ".join(_line(i) for i in hits[:15]) if hits else f"Nothing matches '{text}'.")

            if action in ("done", "complete", "check"):
                it, err = _pick([i for i in items if i["kind"] == "todo" and not i["done"]], ident, text)
                if err:
                    return err
                it["done"] = True
                _save(d)
                return f"Marked done: {it['text']}"

            if action in ("remove", "delete"):
                it, err = _pick(items, ident, text)
                if err:
                    return err
                items.remove(it)
                _save(d)
                return f"Deleted #{it['id']}: {it['text']}"

            if action == "clear_done":
                n = sum(1 for i in items if i["kind"] == "todo" and i["done"])
                d["items"] = [i for i in items if not (i["kind"] == "todo" and i["done"])]
                _save(d)
                return f"Cleared {n} finished to-do item(s)." if n else "No finished items to clear."

        return "Sir, I can add, list, search, mark done, remove or clear finished items."
    except Exception as e:
        return f"Sir, the notes tool failed: {e}"
