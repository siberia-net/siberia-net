from __future__ import annotations

import sqlite3
from pathlib import Path

from memory.embeddings import EmbeddingUnavailable
from memory.indexer import reindex
from memory.search import search


class DeadEmbedder:
    model = "dead-test"

    def health(self):
        return False, "ollama down (test)"

    def embed_cached(self, db, texts):
        raise EmbeddingUnavailable("ollama down (test)")

    def embed_query(self, text):
        raise EmbeddingUnavailable("ollama down (test)")


def _make_tree(root: Path) -> None:
    (root / "docs").mkdir(parents=True)
    (root / "pkg").mkdir(parents=True)
    (root / "docs" / "guide.md").write_text(
        "# Руководство\n\n## Индексация\n\nФайлы переиндексируются по хешу.\n",
        encoding="utf-8",
    )
    (root / "pkg" / "calc.py").write_text(
        "def compute_total(items):\n"
        "    return sum(items)\n\n"
        "class Box:\n"
        "    def volume(self):\n"
        "        return 1\n",
        encoding="utf-8",
    )
    (root / ".env").write_text("SECRET=should-never-be-indexed\n", encoding="utf-8")
    (root / "leaky.py").write_text(
        'api_key = "sk-abcdefghijklmnopqrstuvwxyz"\n\ndef ok():\n    return 1\n',
        encoding="utf-8",
    )


def test_incremental_and_secret_safety(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    _make_tree(root)
    db = tmp_path / "mem.db"

    first = reindex(root=root, db_path=db, embedder=DeadEmbedder())
    assert first["degraded"] is True
    assert first["changed"] >= 2
    assert first["secret_blocks"] == 1

    # .env content and the leaked key must not be in the database text.
    con = sqlite3.connect(db)
    try:
        dump = "\n".join(
            row[0] for row in con.execute("SELECT text FROM code_chunks")
        )
    finally:
        con.close()
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in dump
    assert "should-never-be-indexed" not in dump
    assert "compute_total" in dump

    second = reindex(root=root, db_path=db, embedder=DeadEmbedder())
    assert second["changed"] == 0
    assert second["unchanged"] >= 2

    (root / "pkg" / "calc.py").unlink()
    third = reindex(root=root, db_path=db, embedder=DeadEmbedder())
    assert third["removed"] == 1

    found = search("compute_total", db_path=db, embedder=DeadEmbedder())
    assert all(r.get("path") != "pkg/calc.py" for r in found["results"])


def test_symbol_search_after_edit(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    (root / "pkg").mkdir(parents=True)
    target = root / "pkg" / "mod.py"
    target.write_text("def alpha_one():\n    return 1\n", encoding="utf-8")
    db = tmp_path / "mem.db"
    reindex(root=root, db_path=db, embedder=DeadEmbedder())

    res = search("alpha_one", db_path=db, embedder=DeadEmbedder())
    assert any(r.get("symbol") == "alpha_one" for r in res["results"]), res

    target.write_text("def beta_two():\n    return 2\n", encoding="utf-8")
    reindex(root=root, db_path=db, embedder=DeadEmbedder())
    res2 = search("alpha_one", db_path=db, embedder=DeadEmbedder())
    assert all(r.get("symbol") != "alpha_one" for r in res2["results"])
