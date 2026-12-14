from __future__ import annotations

import pytest

from kardon.core.schemas import Detection, FrameAnalysis, ModelInfo


def make(**overrides) -> FrameAnalysis:
    data = dict(
        analysis_id="SBN-20261126-1200-AAAA",
        created_at="2026-11-26T12:00:00+00:00",
        source_id="pytest",
        image_path="data/samples/x.jpg",
        image_sha256="a" * 64,
        width=640,
        height=480,
        category="wildfire",
        confidence=0.91,
        status="complete",
        model=ModelInfo(
            model_id="pyronear/rexnet1_0x",
            license="Apache-2.0",
            task="classification",
            localization="none",
            threshold=0.5,
        ),
        limitations=["limit"],
        warnings=["warn"],
    )
    data.update(overrides)
    return FrameAnalysis(**data)


def test_roundtrip_json() -> None:
    item = make()
    restored = FrameAnalysis.from_json(item.to_json())
    assert restored.to_dict() == item.to_dict()
    assert restored.model.task == "classification"


def test_invalid_category_and_status() -> None:
    with pytest.raises(ValueError):
        make(category="firestorm")
    with pytest.raises(ValueError):
        make(status="done")
    with pytest.raises(ValueError):
        make(confidence=1.5)
    for category in ("fire", "smoke", "fire_and_smoke", "uncertain"):
        assert make(category=category).category == category


def test_detections_allowed_with_separate_detector() -> None:
    det = Detection("fire", 0.8, 1, 2, 3, 4)
    item = make(detections=[det])
    assert item.detections[0].class_name == "fire"
    # координаты проверяются на уровне Detection
    with pytest.raises(ValueError):
        make(detections=[Detection("fire", 0.8, 10, 10, 5, 20)])
    item = make(
        detections=[det],
        model=ModelInfo(
            model_id="test-detector",
            license="Apache-2.0",
            task="detection",
            localization="bbox",
        ),
    )
    assert item.detections[0].class_name == "fire"


def test_defect_report_requires_real_coordinates() -> None:
    assert make().to_defect_report() is None
    report = make(lat=56.5, lon=84.9).to_defect_report()
    assert report is not None
    assert report.x == 56.5 and report.y == 84.9
    assert report.defect_found is True
    clear = make(category="clear", lat=56.5, lon=84.9).to_defect_report()
    assert clear is not None and clear.defect_found is False
