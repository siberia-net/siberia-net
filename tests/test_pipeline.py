from __future__ import annotations

from pathlib import Path

from kardon.core import storage
from kardon.reports import build_report
from kardon.core.schemas import ALLOWED_DEFECT_TYPES, EXCLUDED_MODEL_CLASSES, FrameAnalysis
from kardon.vision.detector import ALLOWED_CLASSES, load_detector
from kardon.vision.pipeline import analyze_image


def test_scope_filter_constants() -> None:
    assert ALLOWED_CLASSES == {"fire", "smoke"}
    assert set(ALLOWED_DEFECT_TYPES) == {"fire", "smoke"}
    assert {"person", "vehicle", "timber_truck", "elephant"} <= set(EXCLUDED_MODEL_CLASSES)


def test_rejected_bbox_model_is_optional() -> None:
    detector, reason = load_detector()
    if detector is None:
        assert reason
    else:
        assert detector.info()["allowed_classes"] == ["fire", "smoke"]


def test_pipeline_store_and_pdf(tmp_path: Path) -> None:
    from PIL import Image

    img_path = tmp_path / "field.jpg"
    Image.new("RGB", (220, 160), (40, 130, 55)).save(img_path, quality=90)
    db = tmp_path / "results.db"

    result = analyze_image(img_path, source_id="pytest", db_path=db)
    assert isinstance(result, FrameAnalysis)
    assert result.analysis_id.startswith("SBN-")
    assert (result.width, result.height) == (220, 160)
    assert result.limitations
    assert result.detections == []
    assert result.model.task in {"classification", "none"}
    assert result.model.localization == "none"
    assert "schema" in result.components or result.status == "partial"
    if result.status == "complete":
        assert 0.0 <= result.confidence <= 1.0
        assert result.category in {
            "wildfire",
            "fire",
            "smoke",
            "fire_and_smoke",
            "clear",
            "uncertain",
        }
        assert result.model.license == "Apache-2.0"
        assert result.model.architecture
        assert len(result.model.fingerprint) == 64
        assert 0.0 <= result.uncertainty["score"] <= 1.0
        assert result.components["schema"].startswith("components/")
        assert "fire_smoke" in result.components
        assert "decision" in result.components
    else:
        assert result.category == "unavailable"
        assert any("недоступна" in w for w in result.warnings)

    listed = storage.query(db_path=db)
    assert [item.analysis_id for item in listed] == [result.analysis_id]
    record = storage.get(result.analysis_id, db_path=db)
    assert record is not None and record.image_sha256 == result.image_sha256
    assert record.to_dict() == result.to_dict()

    filtered = storage.query(category=result.category, status=result.status, db_path=db)
    assert filtered

    pdf = build_report(result, tmp_path / "report.pdf")
    assert Path(pdf).stat().st_size > 5_000
