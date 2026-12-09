"""Гибридный поиск KARDON: FTS5 + локальные эмбеддинги.

Лексический поиск по `fts.py` и `documents.py` дополняется векторным поиском
через sqlite-vec и модель эмбеддингов Ollama (`qwen3-embedding:0.6b`).
Результаты объединяются Reciprocal Rank Fusion, поэтому при отказе Ollama
поиск продолжает работать в лексическом режиме.

Ничего не уходит в облако: только локальный Ollama по `KARDON_OLLAMA`.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MODEL = "qwen3-embedding:0.6b"
DEFAULT_DIMS = 1024
CHUNK_SIZE = 900
CHUNK_OVERLAP = 120

BASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS embeddings (
    key TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    dims INTEGER NOT NULL,
    vector BLOB NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class EmbeddingUnavailable(RuntimeError):
    """Локальная модель эмбеддингов недоступна."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def folder(data_dir: str | Path) -> Path:
    path = Path(data_dir) / "search"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ollama_url() -> str:
    return os.environ.get("KARDON_OLLAMA", "http://127.0.0.1:11434").rstrip("/")


def model_name() -> str:
    return os.environ.get("KARDON_EMBED_MODEL", DEFAULT_MODEL)


def _load_vectors(db: sqlite3.Connection) -> bool:
    try:
        import sqlite_vec

        db.enable_load_extension(True)
        sqlite_vec.load(db)
        return True
    except Exception:
        return False


def _vec_dims(db: sqlite3.Connection) -> int | None:
    row = db.execute("SELECT value FROM meta WHERE key = 'dims'").fetchone()
    return int(row["value"]) if row else None


def _ensure_vec(db: sqlite3.Connection, dims: int) -> bool:
    if not _load_vectors(db):
        return False
    current = _vec_dims(db)
    if current == dims:
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'vec_chunks'"
        ).fetchone()
        if exists:
            return True
    db.execute("DROP TABLE IF EXISTS vec_chunks")
    db.execute(f"CREATE VIRTUAL TABLE vec_chunks USING vec0(embedding float[{int(dims)}])")
    db.execute("DELETE FROM chunks")
    db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('dims', ?)", (str(dims),))
    db.commit()
    return True


def _connect(data_dir: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(folder(data_dir) / "semantic.db")
    db.row_factory = sqlite3.Row
    db.executescript(BASE_SCHEMA)
    return db


def _post(url: str, payload: dict, timeout: float) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen(f"{ollama_url()}/api/tags", timeout=3) as response:
            return [item.get("name", "") for item in json.loads(response.read().decode()).get("models", [])]
    except Exception:
        return []


def status() -> dict:
    models = ollama_models()
    model = model_name()
    return {
        "ollama": bool(models),
        "model": model,
        "model_present": model in models,
        "sqlite_vec": _sqlite_vec_version(),
    }


def _sqlite_vec_version() -> str:
    try:
        import sqlite_vec

        db = sqlite3.connect(":memory:")
        db.enable_load_extension(True)
        sqlite_vec.load(db)
        return str(db.execute("SELECT vec_version()").fetchone()[0])
    except Exception:
        return ""


def _key(model: str, text: str) -> str:
    return hashlib.sha256(f"{model}\x00{text}".encode("utf-8")).hexdigest()


def _unpack(blob: bytes) -> list[float]:
    import sqlite_vec

    return sqlite_vec.deserialize_float32(blob)


def _pack(vector: list[float]) -> bytes:
    import sqlite_vec

    return sqlite_vec.serialize_float32(vector)


def embed_texts(data_dir: str | Path, texts: list[str], *, model: str | None = None,
                timeout: float = 180.0) -> list[list[float]]:
    """Эмбеддинги с кэшем в SQLite. Бросает EmbeddingUnavailable при отказе."""
    model = model or model_name()
    if not texts:
        return []
    db = _connect(data_dir)
    try:
        keys = [_key(model, text) for text in texts]
        cached: dict[str, list[float]] = {}
        for key in dict.fromkeys(keys):
            row = db.execute("SELECT vector FROM embeddings WHERE key = ?", (key,)).fetchone()
            if row:
                cached[key] = _unpack(row["vector"])
        missing = sorted({i for i, key in enumerate(keys) if key not in cached})
        if missing:
            batch = [texts[i] for i in missing]
            try:
                response = _post(
                    f"{ollama_url()}/api/embed",
                    {"model": model, "input": batch, "truncate": True},
                    timeout,
                )
            except Exception as exc:  # noqa: BLE001
                raise EmbeddingUnavailable(
                    f"Локальная модель эмбеддингов недоступна: {type(exc).__name__}"
                ) from exc
            vectors = response.get("embeddings") or []
            if len(vectors) != len(batch):
                raise EmbeddingUnavailable("Модель вернула неполный набор векторов.")
            with db:
                for index, vector in zip(missing, vectors):
                    cached[keys[index]] = vector
                    db.execute(
                        "INSERT OR REPLACE INTO embeddings(key, model, dims, vector, created_at) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (keys[index], model, len(vector), _pack(vector), _now()),
                    )
        return [cached[key] for key in keys]
    finally:
        db.close()


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = " ".join(str(text or "").split())
    if not text:
        return []
    if len(text) <= size:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            cut = text.rfind(". ", start, end)
            if cut > start + size // 2:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [chunk for chunk in chunks if chunk]


def index(data_dir: str | Path, documents: list[dict], *, limit: int = 400) -> dict:
    """Проиндексировать документы. Без Ollama возвращает degraded-результат."""
    documents = [item for item in documents if item.get("text")][:limit]
    if not documents:
        return {"indexed": 0, "degraded": "", "mode": "semantic"}
    chunks: list[dict] = []
    for item in documents:
        for part, text in enumerate(chunk_text(item["text"])):
            chunks.append(
                {
                    "doc_id": f"{item['doc_id']}#{part}" if part else item["doc_id"],
                    "kind": item.get("kind", ""),
                    "title": item.get("title", ""),
                    "text": text,
                    "url": item.get("url", ""),
                    "updated_at": item.get("updated_at", ""),
                }
            )
    try:
        vectors = embed_texts(data_dir, [chunk["text"] for chunk in chunks])
    except EmbeddingUnavailable as exc:
        return {"indexed": 0, "degraded": str(exc), "mode": "lexical", "pending": len(chunks)}

    dims = len(vectors[0]) if vectors else DEFAULT_DIMS
    db = _connect(data_dir)
    try:
        if not _ensure_vec(db, dims):
            return {"indexed": 0, "degraded": "sqlite-vec недоступен", "mode": "lexical"}
        with db:
            for chunk, vector in zip(chunks, vectors):
                db.execute(
                    "INSERT INTO chunks(doc_id, kind, title, text, url, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(doc_id) DO UPDATE SET kind=excluded.kind, title=excluded.title, "
                    "text=excluded.text, url=excluded.url, updated_at=excluded.updated_at",
                    (chunk["doc_id"], chunk["kind"], chunk["title"], chunk["text"], chunk["url"], chunk["updated_at"]),
                )
                row = db.execute("SELECT id FROM chunks WHERE doc_id = ?", (chunk["doc_id"],)).fetchone()
                db.execute("DELETE FROM vec_chunks WHERE rowid = ?", (row["id"],))
                db.execute(
                    "INSERT INTO vec_chunks(rowid, embedding) VALUES (?, ?)",
                    (row["id"], _pack(vector)),
                )
    finally:
        db.close()
    return {"indexed": len(chunks), "documents": len(documents), "dims": dims, "mode": "semantic", "degraded": ""}


def search(data_dir: str | Path, query: str, limit: int = 15) -> dict:
    """Семантический поиск. Возвращает `mode=lexical` при отказе модели."""
    query = str(query or "").strip()
    if not query:
        return {"query": query, "results": [], "mode": "semantic", "degraded": ""}
    try:
        vector = embed_texts(data_dir, [query])[0]
    except EmbeddingUnavailable as exc:
        return {"query": query, "results": [], "mode": "lexical", "degraded": str(exc)}
    db = _connect(data_dir)
    try:
        if not _load_vectors(db):
            return {"query": query, "results": [], "mode": "lexical", "degraded": "sqlite-vec недоступен"}
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'vec_chunks'"
        ).fetchone()
        if not exists:
            return {"query": query, "results": [], "mode": "semantic", "degraded": "индекс не построен"}
        distance = "distance" if _vec_dims(db) else "distance"
        rows = db.execute(
            f"SELECT c.doc_id, c.kind, c.title, c.text, c.url, v.{distance} AS distance "
            "FROM vec_chunks v JOIN chunks c ON c.id = v.rowid "
            "WHERE v.embedding MATCH ? AND k = ? ORDER BY v.distance",
            (_pack(vector), int(max(1, min(limit, 50)))),
        ).fetchall()
        return {
            "query": query,
            "mode": "semantic",
            "degraded": "",
            "results": [
                {
                    "doc_id": row["doc_id"],
                    "kind": row["kind"],
                    "title": row["title"],
                    "snippet": row["text"][:280],
                    "url": row["url"],
                    "score": round(1 / (1 + float(row["distance"])), 6),
                    "source": "semantic",
                }
                for row in rows
            ],
        }
    except sqlite3.OperationalError as exc:
        return {"query": query, "results": [], "mode": "lexical", "degraded": str(exc)[:200]}
    finally:
        db.close()


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict]], *, key: str = "doc_id", k: int = 60, limit: int = 20
) -> list[dict]:
    """Объединить ранжированные списки. Порядок внутри каждого списка важен."""
    scores: dict[str, float] = {}
    best: dict[str, dict] = {}
    for items in ranked_lists:
        for rank, item in enumerate(items):
            identity = str(item.get(key) or item.get("url") or item.get("title") or "")
            if not identity:
                continue
            scores[identity] = scores.get(identity, 0.0) + 1.0 / (k + rank + 1)
            if identity not in best or item.get("snippet"):
                merged = dict(best.get(identity, {}))
                merged.update({field: value for field, value in item.items() if value not in (None, "")})
                best[identity] = merged
    ordered = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:limit]
    return [
        {**best[identity], "fused_score": round(score, 6)}
        for identity, score in ordered
    ]


def combine(data_dir: str | Path, query: str, lexical: list[dict], *, limit: int = 20) -> dict:
    """Гибридный ответ API: лексика + семантика через RRF."""
    semantic = search(data_dir, query, limit=limit)
    fused = reciprocal_rank_fusion([lexical, semantic["results"]], limit=limit)
    return {
        "query": query,
        "mode": "hybrid" if semantic["mode"] == "semantic" and semantic["results"] else "lexical",
        "degraded": semantic["degraded"],
        "lexical": len(lexical),
        "semantic": len(semantic["results"]),
        "results": fused,
    }


def stats(data_dir: str | Path) -> dict:
    db = _connect(data_dir)
    try:
        chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        vectors = 0
        try:
            vectors = db.execute("SELECT COUNT(*) FROM vec_chunks").fetchone()[0]
        except sqlite3.OperationalError:
            pass
        return {
            "chunks": chunks,
            "vectors": vectors,
            "dims": _vec_dims(db) or 0,
            "model": model_name(),
            "sqlite_vec": _sqlite_vec_version(),
        }
    finally:
        db.close()


def clear(data_dir: str | Path) -> dict:
    db = _connect(data_dir)
    try:
        db.execute("DELETE FROM chunks")
        try:
            db.execute("DELETE FROM vec_chunks")
        except sqlite3.OperationalError:
            pass
        db.execute("DELETE FROM embeddings")
        db.commit()
        return {"cleared": True}
    finally:
        db.close()
