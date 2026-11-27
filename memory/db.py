"""SQLite schema and connection helpers.

One database holds curated memory entries, the code index and checkpoints.
Every call opens a short-lived connection (WAL) so the MCP server is safe to
use from FastMCP's worker threads.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import sqlite_vec

from . import config

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entries (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL,
    title           TEXT NOT NULL,
    body            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PROPOSED',
    author          TEXT NOT NULL DEFAULT 'agent',
    tags            TEXT NOT NULL DEFAULT '',
    source_path     TEXT,
    source_lines    TEXT,
    git_commit      TEXT,
    content_hash    TEXT NOT NULL,
    embedding_model TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    meta            TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_entries_kind    ON entries(kind);
CREATE INDEX IF NOT EXISTS idx_entries_status  ON entries(status);
CREATE INDEX IF NOT EXISTS idx_entries_hash    ON entries(content_hash);
CREATE INDEX IF NOT EXISTS idx_entries_updated ON entries(updated_at DESC);

CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(
    title, body, tags,
    content='entries', content_rowid='rowid',
    tokenize="unicode61 remove_diacritics 2",
    prefix='2 3 4'
);

CREATE TRIGGER IF NOT EXISTS entries_ai AFTER INSERT ON entries BEGIN
    INSERT INTO entries_fts(rowid, title, body, tags)
    VALUES (new.rowid, new.title, new.body, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS entries_ad AFTER DELETE ON entries BEGIN
    INSERT INTO entries_fts(entries_fts, rowid, title, body, tags)
    VALUES ('delete', old.rowid, old.title, old.body, old.tags);
END;
CREATE TRIGGER IF NOT EXISTS entries_au AFTER UPDATE ON entries BEGIN
    INSERT INTO entries_fts(entries_fts, rowid, title, body, tags)
    VALUES ('delete', old.rowid, old.title, old.body, old.tags);
    INSERT INTO entries_fts(rowid, title, body, tags)
    VALUES (new.rowid, new.title, new.body, new.tags);
END;

CREATE TABLE IF NOT EXISTS code_files (
    path        TEXT PRIMARY KEY,
    size        INTEGER NOT NULL,
    mtime       REAL NOT NULL,
    sha         TEXT NOT NULL,
    lang        TEXT,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    indexed_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS code_chunks (
    id              INTEGER PRIMARY KEY,
    path            TEXT NOT NULL,
    symbol          TEXT NOT NULL DEFAULT '',
    kind            TEXT NOT NULL DEFAULT 'block',
    start_line      INTEGER NOT NULL DEFAULT 1,
    end_line        INTEGER NOT NULL DEFAULT 1,
    text            TEXT NOT NULL,
    content_hash    TEXT NOT NULL,
    lang            TEXT,
    embedding_model TEXT,
    updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_path ON code_chunks(path);

CREATE VIRTUAL TABLE IF NOT EXISTS code_chunks_fts USING fts5(
    path, symbol, text,
    content='code_chunks', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2",
    prefix='2 3 4'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON code_chunks BEGIN
    INSERT INTO code_chunks_fts(rowid, path, symbol, text)
    VALUES (new.id, new.path, new.symbol, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON code_chunks BEGIN
    INSERT INTO code_chunks_fts(code_chunks_fts, rowid, path, symbol, text)
    VALUES ('delete', old.id, old.path, old.symbol, old.text);
END;

CREATE TABLE IF NOT EXISTS checkpoints (
    id          INTEGER PRIMARY KEY,
    session     TEXT NOT NULL DEFAULT '',
    goal        TEXT NOT NULL,
    work_done   TEXT NOT NULL,
    files       TEXT NOT NULL DEFAULT '',
    decisions   TEXT NOT NULL DEFAULT '',
    verification TEXT NOT NULL DEFAULT '',
    issues      TEXT NOT NULL DEFAULT '',
    next_step   TEXT NOT NULL,
    git_commit  TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS embedding_cache (
    hash       TEXT NOT NULL,
    model      TEXT NOT NULL,
    dim        INTEGER NOT NULL,
    vector     BLOB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (hash, model)
);
"""


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git_commit(root: Path | None = None) -> str | None:
    """Short HEAD hash if the project is a git repo, else None."""
    import subprocess

    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root or config.ROOT),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if out.returncode == 0:
            return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _meta_get(db: sqlite3.Connection, key: str) -> str | None:
    row = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _meta_set(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def _create_vec_tables(db: sqlite3.Connection, dim: int) -> None:
    db.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS entries_vec USING vec0(embedding float[{dim}])"
    )
    db.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS code_chunks_vec USING vec0(embedding float[{dim}])"
    )


def connect(db_path: str | Path | None = None, init: bool = True) -> sqlite3.Connection:
    path = Path(db_path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=30.0, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=15000")
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    if init:
        init_schema(db)
    return db


def init_schema(db: sqlite3.Connection) -> int:
    """Create tables if missing. Returns the embedding dimension in use."""
    db.executescript(SCHEMA_SQL)
    stored = _meta_get(db, "embed_dim")
    if stored is None:
        dim = config.EMBED_DIM
        _meta_set(db, "embed_dim", str(dim))
        _meta_set(db, "schema_version", "1")
        _meta_set(db, "embed_model", config.EMBED_MODEL)
    else:
        dim = int(stored)
    _create_vec_tables(db, dim)
    db.commit()
    return dim


def db_dim(db: sqlite3.Connection) -> int:
    stored = _meta_get(db, "embed_dim")
    return int(stored) if stored else config.EMBED_DIM


def set_embed_model(db: sqlite3.Connection, model: str, dim: int) -> None:
    _meta_set(db, "embed_model", model)
    if _meta_get(db, "embed_dim") != str(dim):
        # A different embedding dimension requires rebuilt vector tables.
        db.execute("DROP TABLE IF EXISTS entries_vec")
        db.execute("DROP TABLE IF EXISTS code_chunks_vec")
        _meta_set(db, "embed_dim", str(dim))
        _create_vec_tables(db, dim)
    db.commit()


def db_size_bytes(path: str | Path | None = None) -> int:
    p = Path(path or config.DB_PATH)
    total = 0
    for suffix in ("", "-wal", "-shm"):
        f = Path(str(p) + suffix)
        if f.exists():
            total += f.stat().st_size
    return total


def summarize(db: sqlite3.Connection) -> dict:
    def scalar(sql: str, params: tuple = ()) -> int:
        row = db.execute(sql, params).fetchone()
        return int(row[0] or 0) if row else 0

    by_status = {
        row["status"]: row["n"]
        for row in db.execute(
            "SELECT status, COUNT(*) AS n FROM entries GROUP BY status ORDER BY n DESC"
        )
    }
    by_kind = {
        row["kind"]: row["n"]
        for row in db.execute(
            "SELECT kind, COUNT(*) AS n FROM entries GROUP BY kind ORDER BY n DESC"
        )
    }
    last_cp = db.execute(
        "SELECT created_at, next_step FROM checkpoints ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return {
        "entries": scalar("SELECT COUNT(*) FROM entries"),
        "by_status": by_status,
        "by_kind": by_kind,
        "files": scalar("SELECT COUNT(*) FROM code_files"),
        "chunks": scalar("SELECT COUNT(*) FROM code_chunks"),
        "chunks_without_embedding": scalar(
            "SELECT COUNT(*) FROM code_chunks WHERE embedding_model IS NULL"
        ),
        "checkpoints": scalar("SELECT COUNT(*) FROM checkpoints"),
        "last_checkpoint": dict(last_cp) if last_cp else None,
        "embed_dim": db_dim(db),
        "embed_model": _meta_get(db, "embed_model"),
        "schema_version": _meta_get(db, "schema_version"),
        "db_size_bytes": db_size_bytes(),
    }
