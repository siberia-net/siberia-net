"""Hybrid retrieval: FTS5 BM25 + sqlite-vec KNN + path/symbol match, fused by RRF."""

from __future__ import annotations

import re
import time
from pathlib import Path

from . import config
from .db import connect
from .embeddings import EmbeddingUnavailable, OllamaEmbedder
from .indexer import sqlite_vec_serialize

TOKEN_RE = re.compile(r"[\w\-]{2,}", re.UNICODE)


def _fts_query(query: str) -> str | None:
    tokens = TOKEN_RE.findall(query)
    if not tokens:
        return None
    # Prefix terms catch Russian inflection without a stemmer.
    return " OR ".join(f'"{t.replace(chr(34), "")}"*' for t in tokens[:12])


def _snippet(text: str, size: int = 340) -> str:
    flat = re.sub(r"\s+", " ", text or "").strip()
    return flat[:size] + ("…" if len(flat) > size else "")


def _rrf(rank_lists: list[list[tuple]], k: int = config.RRF_K) -> dict[tuple, float]:
    scores: dict[tuple, float] = {}
    for ranked in rank_lists:
        for rank, key in enumerate(ranked, start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
    return scores


def _entry_where(kind: str | None, status: str | None, alias: str = "e") -> tuple[str, list]:
    clauses, params = [], []
    if kind:
        clauses.append(f"{alias}.kind = ?")
        params.append(kind)
    if status:
        clauses.append(f"{alias}.status = ?")
        params.append(status)
    return (" AND " + " AND ".join(clauses) if clauses else ""), params


def search(
    query: str,
    *,
    limit: int = config.DEFAULT_LIMIT,
    kind: str | None = None,
    status: str | None = None,
    lang: str | None = None,
    db_path: str | Path | None = None,
    embedder: OllamaEmbedder | None = None,
    include_code: bool = True,
    include_memory: bool = True,
) -> dict:
    started = time.perf_counter()
    db = connect(db_path)
    warnings: list[str] = []
    degraded = False
    try:
        limit = max(1, min(int(limit), 50))
        q = (query or "").strip()
        payload: dict[str, dict] = {}
        lists: list[list[tuple]] = []

        if not q:
            rows = db.execute(
                "SELECT id, title, kind, status, source_path, source_lines, body, updated_at "
                "FROM entries ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            items = [
                {
                    "type": "memory",
                    "id": r["id"],
                    "title": r["title"],
                    "kind": r["kind"],
                    "status": r["status"],
                    "source": _source(r["source_path"], r["source_lines"]),
                    "snippet": _snippet(r["body"]),
                    "updated_at": r["updated_at"],
                    "score": 1.0 / (i + 1),
                }
                for i, r in enumerate(rows)
            ]
            return {
                "query": q,
                "results": items,
                "count": len(items),
                "degraded": False,
                "warnings": [],
                "took_ms": round((time.perf_counter() - started) * 1000, 1),
                "mode": "recent",
            }

        fts = _fts_query(q)
        fts_done = False

        if include_memory and fts:
            where, params = _entry_where(kind, status)
            sql = (
                "SELECT e.id, e.title, e.kind, e.status, e.source_path, e.source_lines, e.body, "
                "e.updated_at, bm25(entries_fts, 8.0, 1.0, 3.0) AS bm "
                "FROM entries_fts JOIN entries e ON e.rowid = entries_fts.rowid "
                f"WHERE entries_fts MATCH ?{where} ORDER BY bm LIMIT ?"
            )
            try:
                rows = db.execute(sql, [fts, *params, limit * 3]).fetchall()
                ranked: list[tuple] = []
                for r in rows:
                    key = ("memory", r["id"])
                    payload[key] = {
                        "type": "memory",
                        "id": r["id"],
                        "title": r["title"],
                        "kind": r["kind"],
                        "status": r["status"],
                        "source": _source(r["source_path"], r["source_lines"]),
                        "snippet": _snippet(r["body"]),
                        "updated_at": r["updated_at"],
                        "bm25": round(float(r["bm"]), 4),
                    }
                    ranked.append(key)
                if ranked:
                    lists.append(ranked)
                fts_done = True
            except Exception as exc:  # malformed FTS expression must not kill search
                warnings.append(f"FTS query failed: {exc.__class__.__name__}: {exc}")

        if include_code and fts:
            lang_clause = " AND c.lang = ?" if lang else ""
            params = [fts] + ([lang] if lang else [])
            sql = (
                "SELECT c.id, c.path, c.symbol, c.kind, c.start_line, c.end_line, c.text, c.lang, "
                "bm25(code_chunks_fts, 4.0, 6.0, 1.0) AS bm "
                "FROM code_chunks_fts JOIN code_chunks c ON c.id = code_chunks_fts.rowid "
                f"WHERE code_chunks_fts MATCH ?{lang_clause} ORDER BY bm LIMIT ?"
            )
            try:
                rows = db.execute(sql, [*params, limit * 3]).fetchall()
                ranked = []
                for r in rows:
                    key = ("code", r["id"])
                    payload[key] = _code_item(r)
                    payload[key]["bm25"] = round(float(r["bm"]), 4)
                    ranked.append(key)
                if ranked:
                    lists.append(ranked)
            except Exception as exc:
                warnings.append(f"code FTS failed: {exc.__class__.__name__}: {exc}")

        # Path and symbol matches (exact text need).
        if include_code:
            like = f"%{q}%"
            lang_clause = " AND lang = ?" if lang else ""
            params = [like, like] + ([lang] if lang else [])
            rows = db.execute(
                "SELECT id, path, symbol, kind, start_line, end_line, text, lang FROM code_chunks "
                f"WHERE (path LIKE ? OR symbol LIKE ?){lang_clause} LIMIT ?",
                [*params, limit * 3],
            ).fetchall()
            ranked = []
            for r in rows:
                key = ("code", r["id"])
                payload.setdefault(key, _code_item(r))
                ranked.append(key)
            if ranked:
                lists.append(ranked)

        # Semantic search.
        embedder = embedder or OllamaEmbedder()
        try:
            qvec = embedder.embed_query(q)
            blob = sqlite_vec_serialize(qvec)
            if include_memory:
                where, params = _entry_where(kind, status, alias="e")
                rows = db.execute(
                    "WITH knn AS (SELECT rowid, distance FROM entries_vec "
                    "WHERE embedding MATCH ? ORDER BY distance LIMIT ?) "
                    "SELECT e.id, e.title, e.kind, e.status, e.source_path, e.source_lines, "
                    "e.body, e.updated_at, knn.distance AS dist "
                    "FROM knn JOIN entries e ON e.rowid = knn.rowid "
                    f"WHERE 1=1{where} ORDER BY dist LIMIT ?",
                    [blob, limit * 4, *params, limit * 2],
                ).fetchall()
                ranked = []
                for r in rows:
                    key = ("memory", r["id"])
                    payload.setdefault(
                        key,
                        {
                            "type": "memory",
                            "id": r["id"],
                            "title": r["title"],
                            "kind": r["kind"],
                            "status": r["status"],
                            "source": _source(r["source_path"], r["source_lines"]),
                            "snippet": _snippet(r["body"]),
                            "updated_at": r["updated_at"],
                        },
                    )
                    payload[key]["distance"] = round(float(r["dist"]), 4)
                    ranked.append(key)
                if ranked:
                    lists.append(ranked)

            if include_code:
                lang_clause = " AND c.lang = ?" if lang else ""
                params = [blob, limit * 4] + ([lang] if lang else [])
                rows = db.execute(
                    "WITH knn AS (SELECT rowid, distance FROM code_chunks_vec "
                    "WHERE embedding MATCH ? ORDER BY distance LIMIT ?) "
                    "SELECT c.id, c.path, c.symbol, c.kind, c.start_line, c.end_line, c.text, "
                    "c.lang, knn.distance AS dist FROM knn JOIN code_chunks c ON c.id = knn.rowid "
                    f"WHERE 1=1{lang_clause} ORDER BY dist LIMIT ?",
                    [*params, limit * 2],
                ).fetchall()
                ranked = []
                for r in rows:
                    key = ("code", r["id"])
                    payload.setdefault(key, _code_item(r))
                    payload[key]["distance"] = round(float(r["dist"]), 4)
                    ranked.append(key)
                if ranked:
                    lists.append(ranked)
        except EmbeddingUnavailable as exc:
            degraded = True
            warnings.append(f"semantic search unavailable, FTS only: {exc}")
        except Exception as exc:
            degraded = True
            warnings.append(f"semantic search failed, FTS only: {exc.__class__.__name__}: {exc}")

        if not fts_done and not lists:
            warnings.append("no searchable tokens in query")

        scores = _rrf(lists)
        ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        results = []
        for key, score in ordered:
            item = dict(payload[key])
            item["score"] = round(score, 6)
            results.append(item)

        return {
            "query": q,
            "results": results,
            "count": len(results),
            "degraded": degraded,
            "warnings": warnings,
            "took_ms": round((time.perf_counter() - started) * 1000, 1),
            "mode": "hybrid" if not degraded else "fts",
            "channels": len(lists),
        }
    finally:
        db.close()


def _source(path: str | None, lines: str | None) -> str | None:
    if not path:
        return None
    return f"{path}:{lines}" if lines else path


def _code_item(r) -> dict:
    return {
        "type": "code",
        "path": r["path"],
        "symbol": r["symbol"],
        "kind": r["kind"],
        "lines": f"{r['start_line']}-{r['end_line']}",
        "lang": r["lang"],
        "snippet": _snippet(r["text"]),
    }
