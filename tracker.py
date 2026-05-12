"""
db/tracker.py
-------------
SQLite tracker for all PDF URLs.
Stores url, hash, status, last_checked, remarks.
"""

import sqlite3, hashlib, os, requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DB_PATH = os.path.join(os.path.dirname(__file__), "tracker.db")

# ── Schema ────────────────────────────────────────────────────────────────────
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS pdfs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            site         TEXT,
            title        TEXT,
            url          TEXT UNIQUE,
            hash         TEXT,
            status       TEXT,
            file_path    TEXT,
            last_checked TEXT,
            remarks      TEXT
        )
    """)
    con.commit()
    con.close()


def get_connection():
    return sqlite3.connect(DB_PATH)


# ── Hash ──────────────────────────────────────────────────────────────────────
def compute_hash(url: str, session=None) -> str | None:
    """Download URL content and return MD5 hex digest, or None on error."""
    try:
        getter = session or requests
        r = getter.get(url, timeout=60, stream=True, verify=False)
        r.raise_for_status()
        h = hashlib.md5()
        for chunk in r.iter_content(8192):
            h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        return None


# ── Check if changed ──────────────────────────────────────────────────────────
def has_changed(url: str, new_hash: str, con: sqlite3.Connection) -> bool:
    """Return True if URL is new or hash differs from stored value."""
    row = con.execute(
        "SELECT hash FROM pdfs WHERE url = ?", (url,)
    ).fetchone()
    if row is None:
        return True                  # new URL never seen before
    return row[0] != new_hash        # existing URL -- compare hash


# ── Upsert record ─────────────────────────────────────────────────────────────
def upsert(con: sqlite3.Connection, site: str, title: str, url: str,
           new_hash: str, status: str, file_path: str, remarks: str = ""):
    con.execute("""
        INSERT INTO pdfs (site, title, url, hash, status, file_path, last_checked, remarks)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'), ?)
        ON CONFLICT(url) DO UPDATE SET
            hash         = excluded.hash,
            status       = excluded.status,
            file_path    = excluded.file_path,
            last_checked = excluded.last_checked,
            remarks      = excluded.remarks
    """, (site, title, url, new_hash, status, file_path, remarks))
    con.commit()


# ── Fetch all rows for report ─────────────────────────────────────────────────
def fetch_all(con: sqlite3.Connection) -> list[dict]:
    rows = con.execute("""
        SELECT site, title, url, status, file_path, last_checked, remarks
        FROM pdfs ORDER BY site, title
    """).fetchall()
    keys = ["site", "title", "url", "status", "file_path", "last_checked", "remarks"]
    return [dict(zip(keys, r)) for r in rows]