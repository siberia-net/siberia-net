from __future__ import annotations

import json
from pathlib import Path

import pytest

from memory import api
from memory.embeddings import EmbeddingUnavailable, OllamaEmbedder
from memory.search import search


class DeadEmbedder:
    """Simulates Ollama being unavailable."""

    model = "dead-test"

    def health(self):
        return False, "ollama down (test)"

    def embed_cached(self, db, texts):
        raise EmbeddingUnavailable("ollama down (test)")

    def embed_query(self, text):
        raise EmbeddingUnavailable("ollama down (test)")


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return tmp_path / "memory.db"


def test_save_read_and_dedupe(db: Path) -> None:
    kw = dict(
        kind="decision",
        title="RRF для гибридного поиска",
        body="Объединяем FTS5 и векторы через Reciprocal Rank Fusion.",
        status="APPROVED",
        tags=["search", "rrf"],
        source_path="docs/DECISIONS.md",
        source_lines="1-20",
        db_path=db,
        embedder=DeadEmbedder(),
    )
    first = api.save(**kw)
    second = api.save(**kw)
    assert first["id"] == second["id"]
    assert second["deduplicated"] is True
    assert first["degraded"] is True  # no vectors, FTS only

    entry = api.read(first["id"], db_path=db)
    assert entry["found"] is True
    assert entry["status"] == "APPROVED"
    assert entry["source_path"] == "docs/DECISIONS.md"
    assert "rrf" in entry["tags"]


def test_verified_requires_evidence(db: Path) -> None:
    r = api.save(
        kind="task",
        title="Задача без проверки",
        body="Нельзя объявлять VERIFIED без факта.",
        status="VERIFIED",
        db_path=db,
        embedder=DeadEmbedder(),
    )
    assert r["status"] == "IMPLEMENTED"
    assert any("VERIFIED" in w for w in r["warnings"])

    ok = api.save(
        kind="task",
        title="Задача с проверкой",
        body="Проверено запуском команды.",
        status="VERIFIED",
        verification="pytest прошёл, команда вывела PASS",
        db_path=db,
        embedder=DeadEmbedder(),
    )
    assert ok["status"] == "VERIFIED"


def test_invalid_status_rejected(db: Path) -> None:
    with pytest.raises(api.MemoryError):
        api.save(
            kind="task",
            title="x",
            body="y",
            status="DONE",
            db_path=db,
            embedder=DeadEmbedder(),
        )


def test_fts_search_survives_without_ollama(db: Path) -> None:
    api.save(
        kind="research",
        title="Инкрементальная индексация",
        body="Файл пропускается, если sha256 не изменился.",
        tags=["index"],
        db_path=db,
        embedder=DeadEmbedder(),
    )
    res = search("sha256 изменился", db_path=db, embedder=DeadEmbedder())
    assert res["degraded"] is True
    assert res["mode"] == "fts"
    assert res["results"], res
    assert res["results"][0]["type"] == "memory"


def test_checkpoint_dedupe(db: Path) -> None:
    kw = dict(
        goal="bootstrap",
        work_done="memory core",
        next_step="wire MCP",
        verification="pytest",
        db_path=db,
        embedder=DeadEmbedder(),
    )
    a = api.checkpoint(**kw)
    b = api.checkpoint(**kw)
    assert a["checkpoint_id"] == b["checkpoint_id"]
    assert b["deduplicated"] is True
    st = api.status(db_path=db)
    assert st["checkpoints"] == 1


def test_status_shape(db: Path) -> None:
    st = api.status(db_path=db)
    assert st["embed_dim"] == 1024
    assert isinstance(st["by_status"], dict)
    assert "ollama" in st


@pytest.mark.skipif(
    not OllamaEmbedder().health()[0], reason="Ollama embeddings not available"
)
def test_semantic_paraphrase(tmp_path: Path) -> None:
    db = tmp_path / "semantic.db"
    api.save(
        kind="note",
        title="Калибровка датчика",
        body="Датчик влажности почвы поверяют раз в две недели в полдень.",
        db_path=db,
    )
    res = search("как часто проверяют сенсор почвы", db_path=db, limit=5)
    assert res["degraded"] is False
    assert any("Калибровка" in r["title"] for r in res["results"]), json.dumps(
        res, ensure_ascii=False
    )
