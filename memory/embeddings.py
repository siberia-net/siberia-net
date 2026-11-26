"""Ollama embeddings with an on-disk cache and graceful degradation."""

from __future__ import annotations

import hashlib
import math
import sqlite3
from typing import Sequence

import requests

from . import config
from .db import now_utc


class EmbeddingUnavailable(RuntimeError):
    """Raised when Ollama cannot serve embeddings; callers fall back to FTS5."""


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize(vec: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0:
        return list(vec)
    return [x / norm for x in vec]


class OllamaEmbedder:
    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.model = model or config.EMBED_MODEL
        self.base_url = (base_url or config.OLLAMA_URL).rstrip("/")
        self.timeout = timeout or config.EMBED_TIMEOUT

    # --- health -------------------------------------------------------
    def health(self) -> tuple[bool, str]:
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=3)
            r.raise_for_status()
            names = [m.get("name", "") for m in r.json().get("models", [])]
        except requests.RequestException as exc:
            return False, f"Ollama unreachable at {self.base_url}: {exc.__class__.__name__}"
        if self.model not in names:
            return False, f"model '{self.model}' not pulled (ollama pull {self.model})"
        return True, f"{self.model} via {self.base_url}"

    # --- raw API ------------------------------------------------------
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = {"model": self.model, "input": list(texts), "truncate": True}
        try:
            r = requests.post(f"{self.base_url}/api/embed", json=payload, timeout=self.timeout)
            r.raise_for_status()
            vectors = r.json().get("embeddings") or []
        except (requests.RequestException, ValueError) as exc:
            raise EmbeddingUnavailable(
                f"embedding request failed: {exc.__class__.__name__}: {exc}"
            ) from exc
        if len(vectors) != len(texts) or not vectors:
            raise EmbeddingUnavailable(
                f"embedding count mismatch: got {len(vectors)} for {len(texts)} inputs"
            )
        return [_normalize(v) for v in vectors]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    # --- cached -------------------------------------------------------
    def embed_cached(self, db: sqlite3.Connection, texts: Sequence[str]) -> list[list[float]]:
        """Embed with a persistent cache keyed by (content hash, model)."""
        if not texts:
            return []
        hashes = [_sha(t) for t in texts]
        found: dict[str, list[float]] = {}
        for h in sorted(set(hashes)):
            row = db.execute(
                "SELECT vector FROM embedding_cache WHERE hash = ? AND model = ?",
                (h, self.model),
            ).fetchone()
            if row is None:
                continue
            import array

            arr = array.array("f")
            arr.frombytes(row["vector"])
            found[h] = list(arr)

        missing = [t for t, h in zip(texts, hashes) if h not in found]
        if missing:
            fresh: list[list[float]] = []
            batch = 16
            for i in range(0, len(missing), batch):
                fresh.extend(self.embed(missing[i : i + batch]))
            batch_ts = now_utc()
            import array

            for text, vec in zip(missing, fresh):
                h = _sha(text)
                arr = array.array("f", vec)
                db.execute(
                    "INSERT OR REPLACE INTO embedding_cache(hash, model, dim, vector, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (h, self.model, len(vec), arr.tobytes(), batch_ts),
                )
                found[h] = vec
            db.commit()
        return [found[h] for h in hashes]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_one(text)
