from __future__ import annotations

import sqlite3
from pathlib import Path

from kardon.core import storage
from kardon.core.schemas import ModelInfo
from tests.test_schema import make


def test_save_get_query_stats(tmp_path: Path) -> None:
    db = tmp_path / "results.db"
    wildfire = make(analysis_id="SBN-1", category="wildfire", confidence=0.9, source_id="alpha")
    clear = make(analysis_id="SBN-2", category="clear", confidence=0.1, source_id="beta")
    storage.save(wildfire, db_path=db)
    storage.save(clear, db_path=db)

    assert storage.get("SBN-1", db_path=db).category == "wildfire"  # type: ignore[union-attr]
    assert [i.analysis_id for i in storage.query(db_path=db)] == ["SBN-2", "SBN-1"]
    assert [i.analysis_id for i in storage.query(category="wildfire", db_path=db)] == ["SBN-1"]
    assert [i.analysis_id for i in storage.query(search="alpha", db_path=db)] == ["SBN-1"]
    assert [i.analysis_id for i in storage.query(sort="confidence", db_path=db)] == ["SBN-1", "SBN-2"]

    stats = storage.stats(db_path=db)
    assert stats["analyses"] == 2
    assert stats["wildfire"] == 1 and stats["clear"] == 1
    assert stats["avg_confidence"] == 0.5


def test_legacy_database_is_migrated(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE analyses (
            id TEXT PRIMARY KEY, created_at TEXT NOT NULL, image_path TEXT NOT NULL,
            image_sha256 TEXT NOT NULL, source_id TEXT NOT NULL DEFAULT '',
            lat REAL, lon REAL, model TEXT, detector_available INTEGER NOT NULL DEFAULT 0,
            classification_json TEXT NOT NULL DEFAULT '{}',
            detections INTEGER NOT NULL DEFAULT 0, max_confidence REAL, annotation_path TEXT,
            vegetation_json TEXT NOT NULL DEFAULT '{}', quality_json TEXT NOT NULL DEFAULT '{}',
            limitations_json TEXT NOT NULL DEFAULT '[]', warnings_json TEXT NOT NULL DEFAULT '[]'
        );
        """
    )
    con.execute(
        "INSERT INTO analyses(id, created_at, image_path, image_sha256, source_id, model, "
        "detector_available, max_confidence, classification_json) "
        "VALUES ('OLD-1', '2026-11-20T10:00:00+00:00', 'old.jpg', 'x', 'legacy', "
        "'pyronear/rexnet1_0x', 1, 0.42, '{\"label\": \"clear\", \"probability\": 0.42}')"
    )
    con.commit()
    con.close()

    item = storage.get("OLD-1", db_path=db_path)
    assert item is not None
    assert item.category == "clear"
    assert item.status == "complete"
    assert item.confidence == 0.42
    assert item.model.model_id == "pyronear/rexnet1_0x"
    assert item.model.task == "classification"
    assert item.origin == "inference"


def test_unknown_filter_rejected(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(ValueError):
        storage.query(category="firestorm", db_path=tmp_path / "x.db")


def test_default_db_is_inside_project(monkeypatch) -> None:
    for key in ("KARDON_DATA_DIR", "KARDON_RESULTS_DB", "SIBERIA_RESULTS_DB"):
        monkeypatch.delenv(key, raising=False)
    assert storage.results_path() == storage.ROOT / "data" / "results.db"


def test_data_directory_isolates_results(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("KARDON_RESULTS_DB", raising=False)
    monkeypatch.delenv("SIBERIA_RESULTS_DB", raising=False)
    monkeypatch.setenv("KARDON_DATA_DIR", str(tmp_path))
    assert storage.results_path() == tmp_path / "results.db"
    monkeypatch.setenv("SIBERIA_RESULTS_DB", str(tmp_path / "legacy.db"))
    assert storage.results_path() == tmp_path / "legacy.db"
    monkeypatch.setenv("KARDON_RESULTS_DB", str(tmp_path / "custom.db"))
    assert storage.results_path() == tmp_path / "custom.db"


def test_dedupe_is_model_and_fingerprint_aware(tmp_path: Path) -> None:
    db = tmp_path / "dedupe.db"
    item = make(
        analysis_id="SBN-MODEL-A",
        image_sha256="same-image-hash",
        confidence=0.8,
        model=ModelInfo(
            model_id="model-a",
            version="v1",
            fingerprint="fp-a",
            license="Apache-2.0",
            task="classification",
            localization="none",
            threshold=0.5,
        ),
    )
    item.meta["analysis_key"] = "config-key-a"
    storage.save(item, db_path=db)

    found = storage.find_by_sha(
        "same-image-hash",
        model_id="model-a",
        model_fingerprint="fp-a",
        threshold=0.5,
        analysis_key="config-key-a",
        db_path=db,
    )
    assert found is not None and found.analysis_id == "SBN-MODEL-A"
    assert (
        storage.find_by_sha(
            "same-image-hash", analysis_key="config-key-b", db_path=db
        )
        is None
    )

    assert (
        storage.find_by_sha(
            "same-image-hash",
            model_id="model-b",
            model_fingerprint="fp-b",
            threshold=0.5,
            db_path=db,
        )
        is None
    )
    assert (
        storage.find_by_sha(
            "same-image-hash",
            model_id="model-a",
            model_fingerprint="other-weights",
            threshold=0.5,
            db_path=db,
        )
        is None
    )
    assert (
        storage.find_by_sha(
            "same-image-hash",
            model_id="model-a",
            model_fingerprint="fp-a",
            threshold=0.7,
            db_path=db,
        )
        is None
    )


def test_detection_rows_saved(tmp_path: Path) -> None:
    from kardon.core.schemas import Detection

    db = tmp_path / "det.db"
    item = make(
        analysis_id="SBN-DET",
        model=ModelInfo(
            model_id="det",
            license="AGPL-3.0",
            task="detection",
            localization="bbox",
        ),
        detections=[Detection("fire", 0.77, 1, 2, 30, 40)],
    )
    storage.save(item, db_path=db)
    stored = storage.get("SBN-DET", db_path=db)
    assert stored is not None
    assert stored.detections[0].class_name == "fire"
    assert storage.detections_for("SBN-DET", db_path=db)[0]["class_name"] == "fire"
