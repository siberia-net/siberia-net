from __future__ import annotations

import sqlite3
import zipfile
from pathlib import Path

import culling
import diagnostics
import search
import storage
import workspace
from fastapi.testclient import TestClient

from web.server import app


def test_parse_query_maps_russian_words_to_filters():
    filters = search.parse_query("покажи все кадры с дымом у дороги за июнь 2026")
    assert filters["category"] == "smoke"
    assert filters["date_from"].startswith("2026-06-01")
    assert filters["text"] == "road"


def test_parse_query_understands_empty_findings():
    filters = search.parse_query("кадры без находок")
    assert filters["no_findings"] is True


def test_backup_restore_roundtrip(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    db_path = data / "results.db"
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE marker(value TEXT)")
    db.execute("INSERT INTO marker VALUES ('before')")
    db.commit()
    db.close()

    result = diagnostics.backup(data_dir=data, db_path=db_path, note="test")
    assert Path(result["path"]).exists()
    assert zipfile.is_zipfile(result["path"])

    db = sqlite3.connect(db_path)
    db.execute("DELETE FROM marker")
    db.execute("INSERT INTO marker VALUES ('after')")
    db.commit()
    db.close()

    restored = diagnostics.restore(archive_path=Path(result["path"]), data_dir=data, db_path=db_path)
    assert restored["restored"] is True
    db = sqlite3.connect(db_path)
    assert db.execute("SELECT value FROM marker").fetchone()[0] == "before"
    db.close()


def test_culling_flags_duplicates_and_blur(tmp_path, monkeypatch):
    db_path = tmp_path / "results.db"
    monkeypatch.setattr(storage, "DEFAULT_DB", db_path)
    project = workspace.create_project("Culling", db_path=db_path)
    series = workspace.create_series(project["id"], "Серия", db_path=db_path)
    quality = {"score": 0.9, "status": "ok", "usable": True, "sharpness": 200, "mean": 120}
    first = workspace.add_pending(
        series["id"], "a.jpg", "a.jpg", image_sha256="a",
        meta={"phash": "ffffffffffffffff", "quality": quality}, db_path=db_path,
    )
    second = workspace.add_pending(
        series["id"], "b.jpg", "b.jpg", image_sha256="b",
        meta={"phash": "ffffffffffffffff", "quality": quality}, db_path=db_path,
    )
    workspace.add_pending(
        series["id"], "c.jpg", "c.jpg", image_sha256="c",
        meta={"quality": {"score": 0.2, "status": "soft", "usable": False, "sharpness": 40}},
        db_path=db_path,
    )
    result = culling.series_culling(series["id"], db_path=db_path)
    assert result["counts"]["keep"] == 1
    assert result["counts"]["reject"] == 2
    duplicate = next(row for row in result["items"] if row["id"] == second["id"])
    assert duplicate["duplicate_of"] == first["id"]


def test_diagnostics_snapshot_reports_real_files(tmp_path):
    db_path = tmp_path / "results.db"
    storage.connect(db_path).close()
    snapshot = diagnostics.snapshot(
        version="test",
        data_dir=tmp_path,
        models_dir=tmp_path / "models",
        db_path=db_path,
    )
    assert snapshot["app"]["version"] == "test"
    assert snapshot["database"]["quick_check"] == "ok"
    assert snapshot["database"]["analyses"] == 0
    assert snapshot["models"]["degraded"] is True


def test_restore_rejects_path_traversal():
    client = TestClient(app)
    response = client.post("/api/restore", json={"name": "../evil.zip"})
    assert response.status_code == 400
    assert response.json()["code"] == "bad_request"


def test_search_api_returns_structured_data():
    client = TestClient(app)
    response = client.get("/api/search", params={"q": "дым"})
    assert response.status_code == 200
    body = response.json()
    assert body["filters"]["category"] == "smoke"
    assert isinstance(body["frames"], list)
