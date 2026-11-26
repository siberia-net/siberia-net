from __future__ import annotations

from pathlib import Path

import storage
from report import build_report
from schemas import ALLOWED_DEFECT_TYPES, EXCLUDED_MODEL_CLASSES
from vision.detector import ALLOWED_CLASSES, load_detector
from vision.pipeline import analyze_image


def test_scope_filter_constants() -> None:
    assert ALLOWED_CLASSES == {"fire", "smoke"}
    assert set(ALLOWED_DEFECT_TYPES) == {"fire", "smoke"}
    assert {"person", "vehicle", "timber_truck", "elephant"} <= set(EXCLUDED_MODEL_CLASSES)


def test_rejected_bbox_model_is_optional() -> None:
    detector, reason = load_detector()
    # The brief's model is intentionally not shipped; absence must degrade, not crash.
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
    assert result["analysis_id"].startswith("img_")
    assert result["width"] == 220 and result["height"] == 160
    assert "limitations" in result and result["limitations"]
    assert "classification" in result
    clf = result["classification"]
    if result["model_available"]:
        assert 0.0 <= clf["probability"] <= 1.0
        assert clf["label"] in {"wildfire", "clear"}
        assert clf["license"] == "Apache-2.0"
    else:
        assert any("недоступна" in w for w in result["warnings"])

    listed = storage.list_analyses(db_path=db)
    assert any(r["id"] == result["analysis_id"] for r in listed)
    record = storage.get(result["analysis_id"], db_path=db)
    assert record is not None and record["image_sha256"] == result["image_sha256"]

    pdf = build_report(result, tmp_path / "report.pdf")
    assert Path(pdf).stat().st_size > 20_000
