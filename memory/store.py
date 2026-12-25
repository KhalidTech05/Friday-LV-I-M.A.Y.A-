"""SQLite-backed memory repository for MAYA.

The repository stores structured JSON payloads while maintaining an FTS5 index
for fast lexical retrieval. It deliberately uses only Python's standard library.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1
DEFAULT_SCOPE = "personal"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class MemoryStore:
    def __init__(self, db_path: Path | str, legacy_path: Path | str | None = None):
        self.db_path = Path(db_path)
        self.legacy_path = Path(legacy_path) if legacy_path else None
        self._lock = threading.RLock()
        self.fts_available = False
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    @staticmethod
    def _validate_scope(scope: str) -> str:
        scope = str(scope)
        if scope not in {"personal", "shared"} and not re.fullmatch(r"agent:[a-z0-9_-]{1,48}", scope):
            raise ValueError(f"invalid memory scope: {scope!r}")
        return scope

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    @contextmanager
    def _connection(self):
        conn = self._connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _initialise(self) -> None:
        with self._lock, self._connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scope TEXT NOT NULL DEFAULT 'personal',
                    category TEXT NOT NULL,
                    entry_key TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    searchable_text TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    UNIQUE(scope, category, entry_key)
                );
                CREATE INDEX IF NOT EXISTS idx_memory_scope_category
                    ON memory_entries(scope, category);
                CREATE INDEX IF NOT EXISTS idx_memory_updated
                    ON memory_entries(updated_at DESC);
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    summary TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
            """)
            try:
                conn.executescript("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                        searchable_text,
                        content='memory_entries', content_rowid='id',
                        tokenize='unicode61 remove_diacritics 2'
                    );
                    CREATE TRIGGER IF NOT EXISTS memory_entries_ai AFTER INSERT ON memory_entries BEGIN
                        INSERT INTO memory_fts(rowid, searchable_text)
                        VALUES (new.id, new.searchable_text);
                    END;
                    CREATE TRIGGER IF NOT EXISTS memory_entries_ad AFTER DELETE ON memory_entries BEGIN
                        INSERT INTO memory_fts(memory_fts, rowid, searchable_text)
                        VALUES ('delete', old.id, old.searchable_text);
                    END;
                    CREATE TRIGGER IF NOT EXISTS memory_entries_au AFTER UPDATE ON memory_entries BEGIN
                        INSERT INTO memory_fts(memory_fts, rowid, searchable_text)
                        VALUES ('delete', old.id, old.searchable_text);
                        INSERT INTO memory_fts(rowid, searchable_text)
                        VALUES (new.id, new.searchable_text);
                    END;
                """)
                self.fts_available = True
            except sqlite3.OperationalError:
                # Some vendor SQLite builds omit FTS5. Keep the structured
                # store usable and use the bounded LIKE fallback for retrieval.
                self.fts_available = False
                conn.executescript("""
                    DROP TRIGGER IF EXISTS memory_entries_ai;
                    DROP TRIGGER IF EXISTS memory_entries_ad;
                    DROP TRIGGER IF EXISTS memory_entries_au;
                """)
            conn.execute("INSERT OR IGNORE INTO metadata(key, value) VALUES('schema_version', ?)",
                         (str(SCHEMA_VERSION),))
            version_row = conn.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
            if version_row and int(version_row[0]) > SCHEMA_VERSION:
                raise RuntimeError("memory database schema is newer than this MAYA build")
            conn.commit()
        self._migrate_legacy_json()

    @staticmethod
    def _entry_text(value: Any) -> str:
        if isinstance(value, dict):
            return str(value.get("value", "") or "")
        if isinstance(value, (str, int, float, bool)):
            return str(value)
        return ""

    def _migrate_legacy_json(self) -> None:
        if not self.legacy_path or not self.legacy_path.exists():
            return
        with self._lock, self._connection() as conn:
            done = conn.execute("SELECT value FROM metadata WHERE key='legacy_json_imported'").fetchone()
            if done:
                return
            try:
                legacy = json.loads(self.legacy_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                # Keep the source untouched; a malformed file must not be
                # silently marked as imported or overwritten.
                return
            if isinstance(legacy, dict):
                for category, entries in legacy.items():
                    if not isinstance(entries, dict):
                        continue
                    for key, payload in entries.items():
                        text = self._entry_text(payload)
                        updated = (payload.get("updated", "") if isinstance(payload, dict) else "") or _now()
                        conn.execute("""INSERT OR IGNORE INTO memory_entries
                            (scope, category, entry_key, payload_json, searchable_text, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?)""",
                            (DEFAULT_SCOPE, str(category), str(key),
                             json.dumps(payload, ensure_ascii=False),
                             f"{category} {key} {text}", str(updated)))
                sessions = legacy.get("sessions", [])
                if isinstance(sessions, list):
                    for item in sessions:
                        if isinstance(item, dict) and str(item.get("summary", "")).strip():
                            conn.execute("INSERT INTO sessions(summary, language, created_at) VALUES(?,?,?)",
                                         (str(item["summary"]), str(item.get("language", "")),
                                          str(item.get("date", _now()))))
            conn.execute("INSERT OR REPLACE INTO metadata(key, value) VALUES('legacy_json_imported', ?)",
                         (_now(),))
            conn.commit()

    def load(self, scopes: Iterable[str] = (DEFAULT_SCOPE, "shared")) -> dict:
        result: dict[str, Any] = {}
        scope_list = tuple(dict.fromkeys(self._validate_scope(s) for s in scopes if str(s)))
        if not scope_list:
            return result
        placeholders = ",".join("?" for _ in scope_list)
        with self._lock, self._connection() as conn:
            rows = conn.execute(
                f"SELECT category, entry_key, payload_json FROM memory_entries WHERE scope IN ({placeholders}) ORDER BY id",
                scope_list).fetchall()
            for row in rows:
                result.setdefault(row["category"], {})[row["entry_key"]] = json.loads(row["payload_json"])
            sessions = (conn.execute("SELECT summary, language, created_at FROM sessions ORDER BY id DESC LIMIT 3").fetchall()
                        if DEFAULT_SCOPE in scope_list else [])
            if sessions:
                result["sessions"] = [
                    {"date": r["created_at"][:10], "summary": r["summary"], **({"language": r["language"]} if r["language"] else {})}
                    for r in reversed(sessions)
                ]
        return result

    def save(self, memory: dict, scope: str = DEFAULT_SCOPE) -> None:
        scope = self._validate_scope(scope)
        if not isinstance(memory, dict):
            return
        with self._lock, self._connection() as conn:
            conn.execute("DELETE FROM memory_entries WHERE scope=?", (scope,))
            for category, entries in memory.items():
                if category == "sessions" or not isinstance(entries, dict):
                    continue
                for key, payload in entries.items():
                    text = self._entry_text(payload)
                    updated = (payload.get("updated", "") if isinstance(payload, dict) else "") or _now()
                    conn.execute("""INSERT INTO memory_entries
                        (scope, category, entry_key, payload_json, searchable_text, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)""",
                        (scope, str(category), str(key), json.dumps(payload, ensure_ascii=False),
                         f"{category} {key} {text}", str(updated)))
            if scope == DEFAULT_SCOPE and isinstance(memory.get("sessions"), list):
                conn.execute("DELETE FROM sessions")
                for item in memory["sessions"][-3:]:
                    if isinstance(item, dict) and str(item.get("summary", "")).strip():
                        conn.execute("INSERT INTO sessions(summary, language, created_at) VALUES(?,?,?)",
                                     (str(item["summary"]), str(item.get("language", "")),
                                      str(item.get("date", _now()))))
            conn.commit()

    def upsert(self, category: str, key: str, payload: Any, scope: str = DEFAULT_SCOPE) -> None:
        scope = self._validate_scope(scope)
        if not str(category).strip() or not str(key).strip():
            raise ValueError("memory category and key must be non-empty")
        text = self._entry_text(payload)
        updated = (payload.get("updated", "") if isinstance(payload, dict) else "") or _now()
        with self._lock, self._connection() as conn:
            conn.execute("""INSERT INTO memory_entries
                (scope, category, entry_key, payload_json, searchable_text, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(scope, category, entry_key) DO UPDATE SET
                    payload_json=excluded.payload_json,
                    searchable_text=excluded.searchable_text,
                    updated_at=excluded.updated_at""",
                (scope, category, key, json.dumps(payload, ensure_ascii=False),
                 f"{category} {key} {text}", str(updated)))
            conn.commit()

    def delete(self, category: str, key: str, scope: str = DEFAULT_SCOPE) -> bool:
        scope = self._validate_scope(scope)
        with self._lock, self._connection() as conn:
            cur = conn.execute("DELETE FROM memory_entries WHERE scope=? AND category=? AND entry_key=?",
                               (scope, category, key))
            conn.commit()
            return cur.rowcount > 0

    def search(self, query: str, limit: int = 8, scopes: Iterable[str] = (DEFAULT_SCOPE, "shared")) -> list[dict]:
        terms = [x for x in query.strip().split() if x]
        scope_list = tuple(dict.fromkeys(self._validate_scope(s) for s in scopes if str(s)))
        if not scope_list:
            return []
        placeholders = ",".join("?" for _ in scope_list)
        with self._lock, self._connection() as conn:
            rows = []
            if terms and self.fts_available:
                # Quote tokens so user text is data, never FTS query syntax.
                match = " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)
                try:
                    rows = conn.execute(f"""SELECT e.category, e.entry_key, e.payload_json,
                        bm25(memory_fts) AS rank FROM memory_fts
                        JOIN memory_entries e ON e.id=memory_fts.rowid
                        WHERE memory_fts MATCH ? AND e.scope IN ({placeholders})
                        ORDER BY rank LIMIT ?""", (match, *scope_list, max(1, limit))).fetchall()
                except sqlite3.OperationalError:
                    rows = []
            else:
                rows = conn.execute(f"""SELECT category, entry_key, payload_json, 0 AS rank
                    FROM memory_entries WHERE scope IN ({placeholders})
                    ORDER BY updated_at DESC LIMIT ?""", (*scope_list, max(1, limit))).fetchall()
            if not rows and terms:
                pattern = "%" + "%".join(terms) + "%"
                rows = conn.execute(f"""SELECT category, entry_key, payload_json, 0 AS rank
                    FROM memory_entries WHERE scope IN ({placeholders})
                    AND searchable_text LIKE ? ORDER BY updated_at DESC LIMIT ?""",
                    (*scope_list, pattern, max(1, limit))).fetchall()
        return [{"category": r["category"], "key": r["entry_key"],
                 "payload": json.loads(r["payload_json"]), "rank": r["rank"]} for r in rows]

    def add_session(self, summary: str, language: str = "", keep: int = 3) -> None:
        with self._lock, self._connection() as conn:
            conn.execute("INSERT INTO sessions(summary, language, created_at) VALUES(?,?,?)",
                         (summary, language, _now()))
            conn.execute("DELETE FROM sessions WHERE id NOT IN (SELECT id FROM sessions ORDER BY id DESC LIMIT ?)",
                         (max(1, keep),))
            conn.commit()

    def pop_session(self) -> dict | None:
        with self._lock, self._connection() as conn:
            row = conn.execute("SELECT id, summary, language, created_at FROM sessions ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM sessions WHERE id=?", (row["id"],))
            conn.commit()
            return {"date": row["created_at"][:10], "summary": row["summary"],
                    **({"language": row["language"]} if row["language"] else {})}

    def integrity_check(self) -> str:
        """Return SQLite's integrity result (normally exactly 'ok')."""
        with self._lock, self._connection() as conn:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            return str(row[0]) if row else "unknown"

    def backup_to(self, destination: Path | str) -> Path:
        """Create a consistent SQLite backup, including committed WAL data."""
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, self._connection() as source:
            backup = sqlite3.connect(str(target))
            try:
                source.backup(backup)
                backup.commit()
            finally:
                backup.close()
        return target

    def checkpoint(self) -> None:
        with self._lock, self._connection() as conn:
            conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
