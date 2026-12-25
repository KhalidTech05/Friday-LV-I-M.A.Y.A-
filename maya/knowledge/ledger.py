"""Task-scoped evidence ledger with source provenance and contradiction tracking.

The ledger records what the research pipeline actually observed. It does not
turn a model assertion into a verified fact: quote_status is supplied by the
existing page-text verifier and remains visible to downstream consumers.
"""
from __future__ import annotations
import hashlib, json, re, sqlite3, unicodedata
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urldefrag, urlsplit, urlunsplit
from datetime import datetime, timezone

SCHEMA_VERSION = 1

def canonical_url(url: str) -> str:
    value = urldefrag(str(url or "").strip())[0]
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("source URL must be an absolute http(s) URL")
    host = parts.hostname.lower()
    netloc = host + (f":{parts.port}" if parts.port and parts.port not in (80,443) else "")
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, parts.query, ""))

def _claim_key(claim: str) -> str:
    value = unicodedata.normalize("NFKC", str(claim or "")).casefold()
    return " ".join(re.findall(r"\w+", value))

class KnowledgeLedger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sources(
                id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE, title TEXT NOT NULL DEFAULT '',
                fetched_at TEXT NOT NULL DEFAULT '', content_hash TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS findings(
                id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
                claim TEXT NOT NULL, claim_key TEXT NOT NULL, quote TEXT NOT NULL DEFAULT '',
                quote_status TEXT NOT NULL, stance TEXT NOT NULL, observed_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_findings_claim ON findings(claim_key);
            CREATE INDEX IF NOT EXISTS idx_findings_source ON findings(source_id);
            """)
            db.execute("INSERT OR IGNORE INTO metadata VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))

    @contextmanager
    def _db(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, *, url: str, title: str, claim: str, quote: str,
            quote_status: str, stance: str = "supports", observed_date: str = "",
            page_text: str = "") -> int:
        url = canonical_url(url)
        claim = " ".join(str(claim or "").split())[:700]
        if not claim:
            raise ValueError("claim is required")
        stance = stance if stance in {"supports", "contradicts", "context"} else "supports"
        allowed = {"exact", "partial", "missing", "unread", "no-quote"}
        quote_status = quote_status if quote_status in allowed else "unread"
        digest = hashlib.sha256(page_text.encode("utf-8", "replace")).hexdigest() if page_text else ""
        now = datetime.now(timezone.utc).isoformat()
        with self._db() as db:
            db.execute("INSERT INTO sources(url,title,fetched_at,content_hash) VALUES(?,?,?,?) "
                       "ON CONFLICT(url) DO UPDATE SET title=CASE WHEN excluded.title='' THEN title ELSE excluded.title END, "
                       "fetched_at=CASE WHEN excluded.fetched_at='' THEN fetched_at ELSE excluded.fetched_at END, "
                       "content_hash=CASE WHEN excluded.content_hash='' THEN content_hash ELSE excluded.content_hash END",
                       (url, str(title or "")[:300], now if page_text else "", digest))
            source_id = db.execute("SELECT id FROM sources WHERE url=?", (url,)).fetchone()[0]
            cur = db.execute("INSERT INTO findings(source_id,claim,claim_key,quote,quote_status,stance,observed_date,created_at) "
                             "VALUES(?,?,?,?,?,?,?,?)", (source_id, claim, _claim_key(claim),
                             str(quote or "")[:500], quote_status, stance, str(observed_date or "")[:40], now))
            return int(cur.lastrowid)

    def findings(self, *, verified_only: bool = False) -> list[dict]:
        query = "SELECT f.*,s.url,s.title AS source_title FROM findings f JOIN sources s ON s.id=f.source_id"
        args = ()
        if verified_only:
            query += " WHERE f.quote_status IN ('exact','partial')"
        query += " ORDER BY f.id"
        with self._db() as db:
            return [dict(r) for r in db.execute(query, args).fetchall()]

    def contradictions(self) -> list[dict]:
        rows = self.findings(verified_only=True)
        grouped = {}
        for row in rows:
            if row["stance"] in ("supports", "contradicts"):
                grouped.setdefault(row["claim_key"], []).append(row)
        return [{"claim_key": key, "findings": vals}
                for key, vals in grouped.items()
                if {v["stance"] for v in vals} == {"supports", "contradicts"}]

    def summary(self) -> dict:
        rows = self.findings()
        return {"sources": len({r["source_id"] for r in rows}), "findings": len(rows),
                "verified": sum(r["quote_status"] in ("exact", "partial") for r in rows),
                "unverified": sum(r["quote_status"] not in ("exact", "partial") for r in rows),
                "contradiction_groups": len(self.contradictions())}

    def export_json(self, path: str | Path) -> Path:
        target = Path(path)
        payload = {"summary": self.summary(), "findings": self.findings(),
                   "contradictions": self.contradictions()}
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return target
