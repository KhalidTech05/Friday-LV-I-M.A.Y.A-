"""maya/response_cache.py — Lightweight SQLite response cache & API usage tracker (Phase 14).

Zero external dependencies (stdlib sqlite3 + hashlib). Built for slow connections:
caches repeated non-sensitive queries locally with TTL expiration and tracks hits,
misses, and estimated calls saved.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from pathlib import Path

_DEFAULT_DB = Path(__file__).resolve().parent.parent / "memory" / "response_cache.sqlite3"


def _normalize_key(namespace: str, prompt: str) -> str:
    norm = " ".join(str(prompt or "").strip().lower().split())
    raw = f"{str(namespace or 'default').strip().lower()}::{norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ResponseCache:
    """Thread-safe local SQLite cache with TTL and basic usage telemetry."""

    def __init__(self, db_path: Path | str | None = None, default_ttl_secs: int = 86400):
        self._db_path = Path(db_path) if db_path is not None else _DEFAULT_DB
        self._default_ttl = max(1, int(default_ttl_secs))
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._db_path), timeout=5.0)

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_entries (
                    key TEXT PRIMARY KEY,
                    namespace TEXT NOT NULL,
                    value TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    hits INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage_stats (
                    metric TEXT PRIMARY KEY,
                    count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            for m in ("hits", "misses", "api_calls", "api_errors"):
                conn.execute(
                    "INSERT OR IGNORE INTO usage_stats (metric, count) VALUES (?, 0)", (m,)
                )
            conn.commit()

    def _inc(self, conn: sqlite3.Connection, metric: str, delta: int = 1) -> None:
        conn.execute(
            "INSERT INTO usage_stats (metric, count) VALUES (?, ?) "
            "ON CONFLICT(metric) DO UPDATE SET count = count + excluded.count",
            (metric, int(delta)),
        )

    def get(self, namespace: str, prompt: str, *, now: float | None = None) -> str | None:
        key = _normalize_key(namespace, prompt)
        ts = time.time() if now is None else float(now)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value, expires_at FROM cache_entries WHERE key = ?", (key,)
            ).fetchone()
            if row is None:
                self._inc(conn, "misses")
                conn.commit()
                return None
            val, exp = row
            if ts >= exp:
                conn.execute("DELETE FROM cache_entries WHERE key = ?", (key,))
                self._inc(conn, "misses")
                conn.commit()
                return None
            conn.execute("UPDATE cache_entries SET hits = hits + 1 WHERE key = ?", (key,))
            self._inc(conn, "hits")
            conn.commit()
            return str(val)

    def set(
        self,
        namespace: str,
        prompt: str,
        value: str,
        *,
        ttl_secs: int | None = None,
        now: float | None = None,
    ) -> None:
        key = _normalize_key(namespace, prompt)
        ts = time.time() if now is None else float(now)
        ttl = self._default_ttl if ttl_secs is None else max(1, int(ttl_secs))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cache_entries (key, namespace, value, created_at, expires_at, hits)
                VALUES (?, ?, ?, ?, ?, 0)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (key, str(namespace or "default"), str(value), ts, ts + ttl),
            )
            conn.commit()

    def record_api_call(self, *, ok: bool = True) -> None:
        with self._lock, self._connect() as conn:
            self._inc(conn, "api_calls")
            if not ok:
                self._inc(conn, "api_errors")
            conn.commit()

    def prune_expired(self, *, now: float | None = None) -> int:
        ts = time.time() if now is None else float(now)
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM cache_entries WHERE expires_at <= ?", (ts,))
            conn.commit()
            return int(cur.rowcount or 0)

    def stats(self) -> dict:
        with self._lock, self._connect() as conn:
            entries = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
            rows = dict(conn.execute("SELECT metric, count FROM usage_stats").fetchall())
        hits = int(rows.get("hits", 0))
        misses = int(rows.get("misses", 0))
        total = hits + misses
        hit_rate = round((hits / total) * 100.0, 1) if total > 0 else 0.0
        return {
            "entries": int(entries),
            "hits": hits,
            "misses": misses,
            "hit_rate_pct": hit_rate,
            "api_calls": int(rows.get("api_calls", 0)),
            "api_errors": int(rows.get("api_errors", 0)),
        }
