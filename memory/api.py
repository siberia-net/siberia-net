"""Curated project memory: save, read, status, checkpoints."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .db import connect, db_size_bytes, git_commit, now_utc, summarize
from .embeddings import EmbeddingUnavailable, OllamaEmbedder
from .indexer import sqlite_vec_serialize


class MemoryError(ValueError):
    pass


def _hash(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()


def _new_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"mem_{stamp}_{uuid.uuid4().hex[:6]}"


def _embed_entry(
    db, entry_id: str, title: str, body: str, embedder: OllamaEmbedder
) -> tuple[bool, str | None]:
    row = db.execute("SELECT rowid FROM entries WHERE id = ?", (entry_id,)).fetchone()
    if row is None:
        return False, "entry not found"
    try:
        vec = embedder.embed_cached(db, [f"{title}\n{body}"[:3000]])[0]
    except EmbeddingUnavailable as exc:
        return False, str(exc)
    db.execute("DELETE FROM entries_vec WHERE rowid = ?", (row["rowid"],))
    db.execute(
        "INSERT INTO entries_vec(rowid, embedding) VALUES (?, ?)",
        (row["rowid"], sqlite_vec_serialize(vec)),
    )
    db.execute(
        "UPDATE entries SET embedding_model = ? WHERE id = ?", (embedder.model, entry_id)
    )
    db.commit()
    return True, None


def save(
    *,
    kind: str,
    title: str,
    body: str,
    status: str = "PROPOSED",
    tags: list[str] | None = None,
    source_path: str | None = None,
    source_lines: str | None = None,
    author: str = "agent",
    verification: str | None = None,
    meta: dict | None = None,
    entry_id: str | None = None,
    db_path: str | Path | None = None,
    embedder: OllamaEmbedder | None = None,
) -> dict:
    kind = (kind or "").strip().lower()
    status = (status or "PROPOSED").strip().upper()
    title = (title or "").strip()
    body = (body or "").strip()
    if kind not in config.KINDS:
        raise MemoryError(f"unknown kind '{kind}'; allowed: {', '.join(config.KINDS)}")
    if status not in config.STATUSES:
        raise MemoryError(f"unknown status '{status}'; allowed: {', '.join(config.STATUSES)}")
    if not title or not body:
        raise MemoryError("title and body are required")

    warnings: list[str] = []
    meta = dict(meta or {})
    if verification:
        meta["verification"] = verification
    if status == "VERIFIED" and not str(meta.get("verification", "")).strip():
        status = "IMPLEMENTED"
        warnings.append(
            "VERIFIED requires recorded verification evidence; saved as IMPLEMENTED"
        )
    if source_path:
        candidate = Path(source_path)
        if not candidate.is_absolute():
            candidate = config.ROOT / candidate
        if not candidate.exists():
            warnings.append(f"source_path does not exist yet: {source_path}")

    tags_s = ",".join(t.strip() for t in (tags or []) if t.strip())
    content_hash = _hash(kind, title, body)
    commit = git_commit()
    now = now_utc()
    db = connect(db_path)
    embedder = embedder or OllamaEmbedder()
    degraded = False
    try:
        if entry_id is None:
            dup = db.execute(
                "SELECT id FROM entries WHERE content_hash = ? AND kind = ? LIMIT 1",
                (content_hash, kind),
            ).fetchone()
            if dup:
                entry_id = dup["id"]
                if status and db.execute(
                    "SELECT status FROM entries WHERE id = ?", (entry_id,)
                ).fetchone()["status"] != status:
                    db.execute(
                        "UPDATE entries SET status = ?, updated_at = ? WHERE id = ?",
                        (status, now, entry_id),
                    )
                    db.commit()
                return {
                    "id": entry_id,
                    "deduplicated": True,
                    "status": status,
                    "degraded": False,
                    "warnings": warnings,
                }
            entry_id = _new_id()
            db.execute(
                "INSERT INTO entries(id, kind, title, body, status, author, tags, source_path, "
                "source_lines, git_commit, content_hash, embedding_model, created_at, updated_at, meta) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)",
                (
                    entry_id,
                    kind,
                    title,
                    body,
                    status,
                    author,
                    tags_s,
                    source_path,
                    source_lines,
                    commit,
                    content_hash,
                    now,
                    now,
                    json.dumps(meta, ensure_ascii=False),
                ),
            )
            db.commit()
        else:
            row = db.execute("SELECT id FROM entries WHERE id = ?", (entry_id,)).fetchone()
            if row is None:
                raise MemoryError(f"entry not found: {entry_id}")
            db.execute(
                "UPDATE entries SET kind=?, title=?, body=?, status=?, author=?, tags=?, "
                "source_path=?, source_lines=?, git_commit=?, content_hash=?, updated_at=?, meta=? "
                "WHERE id=?",
                (
                    kind,
                    title,
                    body,
                    status,
                    author,
                    tags_s,
                    source_path,
                    source_lines,
                    commit,
                    content_hash,
                    now,
                    json.dumps(meta, ensure_ascii=False),
                    entry_id,
                ),
            )
            db.commit()

        embedded, reason = _embed_entry(db, entry_id, title, body, embedder)
        if not embedded:
            degraded = True
            warnings.append(f"stored without vector (FTS only): {reason}")
        return {
            "id": entry_id,
            "deduplicated": False,
            "status": status,
            "degraded": degraded,
            "warnings": warnings,
        }
    finally:
        db.close()


def read(entry_id: str, *, db_path: str | Path | None = None, with_related: bool = True) -> dict:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            return {"found": False, "id": entry_id}
        entry = _entry_dict(row)
        related = []
        if with_related and row["tags"]:
            tags = [t for t in row["tags"].split(",") if t]
            placeholders = " OR ".join("tags LIKE ?" for _ in tags)
            rows = db.execute(
                f"SELECT id, title, kind, status FROM entries WHERE ({placeholders}) "
                "AND id != ? ORDER BY updated_at DESC LIMIT 5",
                [f"%{t}%" for t in tags] + [entry_id],
            ).fetchall()
            related = [dict(r) for r in rows]
        return {"found": True, **entry, "related": related}
    finally:
        db.close()


def update_status(
    entry_id: str,
    status: str,
    *,
    verification: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    status = status.strip().upper()
    if status not in config.STATUSES:
        raise MemoryError(f"unknown status '{status}'")
    db = connect(db_path)
    try:
        row = db.execute("SELECT meta FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise MemoryError(f"entry not found: {entry_id}")
        meta = json.loads(row["meta"] or "{}")
        if verification:
            meta["verification"] = verification
        warnings = []
        if status == "VERIFIED" and not str(meta.get("verification", "")).strip():
            raise MemoryError("VERIFIED requires verification evidence")
        db.execute(
            "UPDATE entries SET status = ?, meta = ?, updated_at = ? WHERE id = ?",
            (status, json.dumps(meta, ensure_ascii=False), now_utc(), entry_id),
        )
        db.commit()
        return {"id": entry_id, "status": status, "warnings": warnings}
    finally:
        db.close()


def checkpoint(
    *,
    goal: str,
    work_done: str,
    files: str | list[str] = "",
    decisions: str = "",
    verification: str = "",
    issues: str = "",
    next_step: str,
    session: str = "",
    status: str = "IN_PROGRESS",
    db_path: str | Path | None = None,
    embedder: OllamaEmbedder | None = None,
) -> dict:
    if isinstance(files, list):
        files = ", ".join(files)
    goal = goal.strip()
    next_step = next_step.strip()
    if not goal or not next_step:
        raise MemoryError("goal and next_step are required")
    body = (
        f"**Цель:** {goal}\n\n"
        f"**Сделано:** {work_done or '—'}\n\n"
        f"**Изменённые файлы:** {files or '—'}\n\n"
        f"**Решения:** {decisions or '—'}\n\n"
        f"**Проверка:** {verification or '—'}\n\n"
        f"**Проблемы:** {issues or '—'}\n\n"
        f"**Следующий шаг:** {next_step}"
    )
    cp_hash = _hash(goal, work_done, files if isinstance(files, str) else "", verification, next_step)
    db = connect(db_path)
    try:
        last = db.execute(
            "SELECT id, created_at FROM checkpoints ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if last:
            last_hash = _hash(
                *db.execute(
                    "SELECT goal, work_done, files, verification, next_step FROM checkpoints "
                    "WHERE id = ?",
                    (last["id"],),
                ).fetchone()
            )
            if last_hash == cp_hash:
                return {
                    "checkpoint_id": last["id"],
                    "entry_id": None,
                    "deduplicated": True,
                    "created_at": last["created_at"],
                }
        created = now_utc()
        commit = git_commit()
        cur = db.execute(
            "INSERT INTO checkpoints(session, goal, work_done, files, decisions, verification, "
            "issues, next_step, git_commit, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (session, goal, work_done, files, decisions, verification, issues, next_step, commit, created),
        )
        cp_id = int(cur.lastrowid)
        db.commit()
    finally:
        db.close()

    saved = None
    try:
        saved = save(
            kind="checkpoint",
            title=f"Checkpoint: {goal}",
            body=body,
            status=status,
            tags=["checkpoint"],
            author="agent",
            verification=verification or None,
            meta={"checkpoint_id": cp_id, "session": session},
            db_path=db_path,
            embedder=embedder,
        )
    except Exception:
        cleanup = connect(db_path)
        try:
            cleanup.execute("DELETE FROM checkpoints WHERE id = ?", (cp_id,))
            cleanup.commit()
        finally:
            cleanup.close()
        raise
    return {
        "checkpoint_id": cp_id,
        "entry_id": saved["id"],
        "deduplicated": False,
        "created_at": created,
        "degraded": saved["degraded"],
        "warnings": saved["warnings"],
    }


def status(*, db_path: str | Path | None = None) -> dict:
    db = connect(db_path)
    try:
        data = summarize(db)
    finally:
        db.close()
    reachable, detail = OllamaEmbedder().health()
    return {
        "db_path": str(Path(db_path or config.DB_PATH)),
        "db_size_bytes": db_size_bytes(db_path),
        "git_commit": git_commit(),
        "project_root": str(config.ROOT),
        "ollama": {
            "healthy": reachable,
            "detail": detail,
            "model": config.EMBED_MODEL,
            "degraded": not reachable,
        },
        **data,
    }


def list_entries(
    *,
    kind: str | None = None,
    status: str | None = None,
    limit: int = 20,
    db_path: str | Path | None = None,
) -> list[dict]:
    db = connect(db_path)
    try:
        clauses, params = [], []
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = db.execute(
            "SELECT id, kind, title, status, source_path, source_lines, updated_at "
            f"FROM entries{where} ORDER BY updated_at DESC LIMIT ?",
            [*params, limit],
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        db.close()


def _entry_dict(row) -> dict:
    return {
        "id": row["id"],
        "kind": row["kind"],
        "title": row["title"],
        "body": row["body"],
        "status": row["status"],
        "author": row["author"],
        "tags": [t for t in (row["tags"] or "").split(",") if t],
        "source_path": row["source_path"],
        "source_lines": row["source_lines"],
        "git_commit": row["git_commit"],
        "embedding_model": row["embedding_model"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "meta": json.loads(row["meta"] or "{}"),
    }
