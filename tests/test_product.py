from __future__ import annotations

import sqlite3
import zipfile
from pathlib import Path

from kardon.core import culling
from kardon.core import diagnostics
from kardon.core import search
from kardon.core import storage
from kardon.core import workspace
from fastapi.testclient import TestClient

from kardon.api.server import app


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

def test_annotation_versions_roundtrip(tmp_path):
    from kardon.core import annotation_studio
    from PIL import Image

    db_path = tmp_path / "results.db"
    payload = annotation_studio.validate({
        "version": 1,
        "width": 640,
        "height": 480,
        "shapes": [
            {"type": "rect", "x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4, "color": "#f2b84b", "width": 4},
            {"type": "line", "x1": 0.1, "y1": 0.1, "x2": 0.8, "y2": 0.8, "color": "#7fc8a9", "width": 3},
            {"type": "text", "x": 0.2, "y": 0.3, "text": "Проверить дренаж", "color": "#ffffff", "font": 28},
        ],
    })
    saved = workspace.save_annotation("AN-1", payload, name="Кадр", note="первая версия", db_path=db_path)
    assert saved["payload"]["shapes"][2]["text"] == "Проверить дренаж"
    versions = workspace.list_annotation_versions("AN-1", db_path=db_path)
    assert len(versions) == 1
    assert versions[0]["texts"] == ["Проверить дренаж"]

    changed = {**payload, "shapes": payload["shapes"][:1]}
    workspace.save_annotation("AN-1", changed, name="Кадр", note="вторая версия", db_path=db_path)
    assert len(workspace.list_annotation_versions("AN-1", db_path=db_path)) == 2

    restored = workspace.restore_annotation_version(versions[0]["id"], db_path=db_path)
    assert len(restored["payload"]["shapes"]) == 3

    image_path = tmp_path / "frame.png"
    Image.new("RGB", (640, 480), "#2b2236").save(image_path)
    exported = annotation_studio.export(
        analysis_id="AN-1",
        image_path=image_path,
        payload=restored["payload"],
        output_dir=tmp_path / "exports",
        fmt="png",
    )
    assert Path(exported["path"]).exists()
    assert exported["bytes"] > 0


def test_annotation_validation_limits():
    from kardon.core import annotation_studio
    import pytest

    with pytest.raises(ValueError):
        annotation_studio.validate({"shapes": "not-a-list"})
    with pytest.raises(ValueError):
        annotation_studio.validate({"shapes": [{}] * (annotation_studio.MAX_SHAPES + 1)})
    clean = annotation_studio.validate({"shapes": [{"type": "text", "text": "  ", "x": -5, "y": 2}]})
    assert clean["shapes"] == []


def test_findings_csv_plugin(tmp_path):
    from kardon.core import plugins

    plugins.ensure_examples()
    db_path = tmp_path / "results.db"
    project = workspace.create_project("Экспорт", db_path=db_path)
    workspace.create_series(project["id"], "Серия", db_path=db_path)
    result = plugins.run("findings-csv", {"project_id": project["id"]}, db_path=db_path)
    assert result["content_type"].startswith("text/csv")
    assert "Analysis ID" in result["content"]
    assert result["rows"] == 0


def test_organization_profile_and_logo(tmp_path):
    import base64
    import io
    from kardon.core import organization
    from PIL import Image

    db_path = tmp_path / "results.db"
    buffer = io.BytesIO()
    Image.new("RGBA", (64, 64), "#d7c3ef").save(buffer, "PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    saved = organization.save(
        tmp_path,
        {"name": "ООО Север", "unit": "Экология", "footer": "Для внутреннего использования", "logo_data_url": data_url},
        db_path=db_path,
    )
    assert saved["name"] == "ООО Север"
    loaded = organization.load(tmp_path, db_path=db_path)
    assert loaded["logo"] == "logo.png"
    assert organization.logo_path(tmp_path).exists()


def test_support_bundle_excludes_secrets_and_database(tmp_path):
    import zipfile
    from pathlib import Path

    db_path = tmp_path / "results.db"
    storage.connect(db_path).close()
    (tmp_path / "desktop-server.log").write_text(
        "started\ntoken=super-secret-value\nAuthorization: Bearer abc123\n",
        encoding="utf-8",
    )
    result = diagnostics.support_bundle(
        version="test",
        data_dir=tmp_path,
        models_dir=tmp_path / "models",
        db_path=db_path,
    )
    assert Path(result["path"]).exists()
    with zipfile.ZipFile(result["path"]) as archive:
        names = archive.namelist()
        assert "results.db" not in names
        log = archive.read("server-log.txt").decode("utf-8")
        assert "super-secret-value" not in log
        assert "abc123" not in log
        assert "***" in log

def test_bulk_analysis_and_review_lookup(tmp_path):
    from tests.test_schema import make

    db_path = tmp_path / "results.db"
    first = make(analysis_id="BULK-1", source_id="one")
    second = make(analysis_id="BULK-2", source_id="two")
    storage.save(first, db_path=db_path)
    storage.save(second, db_path=db_path)
    found = storage.get_many(["BULK-1", "BULK-2", "missing"], db_path=db_path)
    assert set(found) == {"BULK-1", "BULK-2"}
    assert found["BULK-2"].source_id == "two"

    project = workspace.create_project("Bulk", db_path=db_path)
    series = workspace.create_series(project["id"], "Series", db_path=db_path)
    item = workspace.add_pending(series["id"], "one.jpg", "one.jpg", image_sha256="one", db_path=db_path)
    workspace.mark_ready(item["id"], "BULK-1", db_path=db_path)
    workspace.set_review("BULK-1", 0, "confirm", "ok", db_path=db_path)
    reviews = workspace.reviews_many(["BULK-1", "BULK-2"], db_path=db_path)
    assert reviews["BULK-1"]["0"]["decision"] == "confirm"
    assert reviews["BULK-2"] == {}

def test_annotation_response_includes_image_url(tmp_path, monkeypatch):
    from tests.test_schema import make
    from kardon.api.product_api import _decorate_annotation

    db_path = tmp_path / "results.db"
    storage.save(make(analysis_id="DECOR-1", source_id="frame.jpg"), db_path=db_path)
    monkeypatch.setattr(storage, "DEFAULT_DB", db_path)
    decorated = _decorate_annotation(
        "DECOR-1",
        {"analysis_id": "DECOR-1", "width": 0, "height": 0, "payload": {"shapes": []}},
    )
    assert decorated["image_url"] == "/api/analysis/DECOR-1/image"
    assert decorated["width"] == 640
    assert decorated["height"] == 480
    assert decorated["exists"] is True
