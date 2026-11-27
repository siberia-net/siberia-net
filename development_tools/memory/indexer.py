"""Incremental, secret-aware indexer for allowed project files."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from pathlib import Path

from . import config
from .chunking import Chunk, chunk_file, detect_lang
from .db import connect, git_commit, now_utc
from .embeddings import EmbeddingUnavailable, OllamaEmbedder

MAX_FILE_BYTES = 1_000_000

# High-confidence credential patterns. Chunks that match are not stored at all.
SECRET_RE = re.compile(
    r"(?x)"
    r"(sk-[A-Za-z0-9]{16,})"
    r"|(ghp_[A-Za-z0-9]{20,})"
    r"|(github_pat_[A-Za-z0-9_]{20,})"
    r"|(AKIA[0-9A-Z]{16})"
    r"|(-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----)"
    r"|((?:password|passwd|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*[\"'][^\"'\s]{8,}[\"'])",
    re.IGNORECASE,
)


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _is_secret_path(path: Path) -> bool:
    name = path.name.lower()
    return any(part in name for part in config.SECRET_FILE_PARTS)


def iter_project_files(root: Path, paths: list[str] | None = None) -> list[Path]:
    root = root.resolve()
    if paths:
        out: list[Path] = []
        for raw in paths:
            p = Path(raw)
            p = p if p.is_absolute() else root / p
            if p.is_file():
                out.append(p.resolve())
            elif p.is_dir():
                out.extend(_walk(p.resolve()))
        return sorted(set(out))
    return sorted(set(_walk(root)))


def _walk(root: Path) -> list[Path]:
    files: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel_parts = set(p.relative_to(root).parts[:-1])
        if rel_parts & config.SKIP_DIRS:
            continue
        if p.suffix.lower() not in config.ALLOWED_EXTENSIONS:
            continue
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        files.append(p)
    return files


def _embed_text(chunk: Chunk) -> str:
    head = f"{chunk.path} :: {chunk.symbol}" if chunk.symbol else chunk.path
    return f"{head}\n{chunk.text}"[:3600]


def _embed_chunks(
    db: sqlite3.Connection,
    embedder: OllamaEmbedder,
    rows: list[tuple[int, str]],
) -> tuple[int, str | None]:
    """Embed (chunk_id, text) rows. Returns (embedded_count, degradation_reason)."""
    if not rows:
        return 0, None
    try:
        texts = [t for _, t in rows]
        vectors = embedder.embed_cached(db, texts)
    except EmbeddingUnavailable as exc:
        return 0, str(exc)
    model = embedder.model
    for (chunk_id, _), vec in zip(rows, vectors):
        db.execute("DELETE FROM code_chunks_vec WHERE rowid = ?", (chunk_id,))
        db.execute(
            "INSERT INTO code_chunks_vec(rowid, embedding) VALUES (?, ?)",
            (chunk_id, sqlite_vec_serialize(vec)),
        )
        db.execute(
            "UPDATE code_chunks SET embedding_model = ? WHERE id = ?", (model, chunk_id)
        )
    db.commit()
    return len(rows), None


def sqlite_vec_serialize(vec: list[float]) -> bytes:
    import array

    return array.array("f", vec).tobytes()


def _delete_file_chunks(db: sqlite3.Connection, rel: str) -> int:
    ids = [r["id"] for r in db.execute("SELECT id FROM code_chunks WHERE path = ?", (rel,))]
    for chunk_id in ids:
        db.execute("DELETE FROM code_chunks_vec WHERE rowid = ?", (chunk_id,))
    db.execute("DELETE FROM code_chunks WHERE path = ?", (rel,))
    return len(ids)


def reindex(
    root: str | Path | None = None,
    *,
    force: bool = False,
    paths: list[str] | None = None,
    db_path: str | Path | None = None,
    embedder: OllamaEmbedder | None = None,
) -> dict:
    root = Path(root or config.ROOT).resolve()
    embedder = embedder or OllamaEmbedder()
    available, health = embedder.health()
    degraded_reason = None if available else health

    stats = {
        "root": str(root),
        "scanned": 0,
        "changed": 0,
        "unchanged": 0,
        "removed": 0,
        "chunks": 0,
        "embedded": 0,
        "secret_blocks": 0,
        "skipped_files": 0,
        "degraded": not available,
        "degrade_reason": degraded_reason,
        "embedding_model": embedder.model,
        "git_commit": git_commit(root),
        "finished_at": None,
    }
    db = connect(db_path)
    try:
        seen: set[str] = set()
        candidate_files = iter_project_files(root, paths)

        for path in candidate_files:
            if _is_secret_path(path):
                stats["skipped_files"] += 1
                continue
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                stats["skipped_files"] += 1
                continue
            if path.suffix.lower() not in config.ALLOWED_EXTENSIONS:
                stats["skipped_files"] += 1
                continue
            seen.add(rel)
            stats["scanned"] += 1

            try:
                stat = path.stat()
                sha = _sha_file(path)
            except OSError:
                stats["skipped_files"] += 1
                continue

            row = db.execute("SELECT sha FROM code_files WHERE path = ?", (rel,)).fetchone()
            if row and row["sha"] == sha and not force:
                stats["unchanged"] += 1
                continue

            raw_chunks = chunk_file(path, rel)
            if not raw_chunks:
                stats["skipped_files"] += 1
                continue

            safe_chunks: list[Chunk] = []
            for ch in raw_chunks:
                if SECRET_RE.search(ch.text):
                    stats["secret_blocks"] += 1
                    continue
                safe_chunks.append(ch)
            if not safe_chunks:
                stats["skipped_files"] += 1
                continue

            _delete_file_chunks(db, rel)
            now = now_utc()
            to_embed: list[tuple[int, str]] = []
            for ch in safe_chunks:
                cur = db.execute(
                    "INSERT INTO code_chunks(path, symbol, kind, start_line, end_line, text, "
                    "content_hash, lang, embedding_model, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
                    (
                        rel,
                        ch.symbol,
                        ch.kind,
                        ch.start_line,
                        ch.end_line,
                        ch.text,
                        _sha_text(ch.text),
                        ch.lang,
                        now,
                    ),
                )
                to_embed.append((int(cur.lastrowid), _embed_text(ch)))
            db.execute(
                "INSERT INTO code_files(path, size, mtime, sha, lang, chunk_count, indexed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(path) DO UPDATE SET size=excluded.size, mtime=excluded.mtime, "
                "sha=excluded.sha, lang=excluded.lang, chunk_count=excluded.chunk_count, "
                "indexed_at=excluded.indexed_at",
                (rel, stat.st_size, stat.st_mtime, sha, detect_lang(rel), len(safe_chunks), now),
            )
            db.commit()
            stats["changed"] += 1
            stats["chunks"] += len(safe_chunks)

            if to_embed and not stats["degraded"]:
                embedded, reason = _embed_chunks(db, embedder, to_embed)
                stats["embedded"] += embedded
                if reason:
                    stats["degraded"] = True
                    stats["degrade_reason"] = reason

        # Remove entries for files that no longer exist (only on a full scan).
        if not paths:
            known = [r["path"] for r in db.execute("SELECT path FROM code_files")]
            for rel in known:
                if rel not in seen:
                    _delete_file_chunks(db, rel)
                    db.execute("DELETE FROM code_files WHERE path = ?", (rel,))
                    stats["removed"] += 1
            db.commit()

        # Fill embeddings for chunks indexed while Ollama was unavailable.
        if not stats["degraded"]:
            pending_rows = _pending_rows(db)
            if pending_rows:
                embedded, reason = _embed_chunks(
                    db,
                    embedder,
                    [
                        (cid, _embed_text_for(path, symbol, text))
                        for cid, path, symbol, text in pending_rows
                    ],
                )
                stats["embedded"] += embedded
                if reason:
                    stats["degraded"] = True
                    stats["degrade_reason"] = reason

        stats["finished_at"] = now_utc()
        return stats
    finally:
        db.close()


def _pending_rows(db: sqlite3.Connection) -> list[tuple[int, str, str]]:
    rows = db.execute(
        "SELECT id, path, symbol, text FROM code_chunks WHERE embedding_model IS NULL LIMIT 200"
    ).fetchall()
    return [(r["id"], r["path"], r["symbol"], r["text"]) for r in rows]  # type: ignore[misc]


def _embed_text_for(path: str, symbol: str, text: str) -> str:
    head = f"{path} :: {symbol}" if symbol else path
    return f"{head}\n{text}"[:3600]
