"""Тесты опциональных компонентов: детектор, сегментация, ONNX-объекты."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image


def test_fire_detector_degrades_without_weights(tmp_path: Path) -> None:
    from kardon.vision.fire_detector import FireSmokeDetector, DetectorUnavailable

    with pytest.raises(DetectorUnavailable):
        FireSmokeDetector(model_path=tmp_path / "missing.onnx")


def test_segmenter_degrades_without_weights(tmp_path: Path) -> None:
    from kardon.vision.segmentation import SegmentationUnavailable, VegetationSegmenter

    with pytest.raises(SegmentationUnavailable):
        VegetationSegmenter(model_path=tmp_path / "missing.onnx")


def test_segmentation_module_contract() -> None:
    from kardon.vision.segmentation import GROUND_CLASSES, VEGETATION_CLASSES

    assert set(VEGETATION_CLASSES) == {4, 9, 17, 66, 72}
    assert "tree" in VEGETATION_CLASSES.values()
    assert "earth" not in VEGETATION_CLASSES.values()
    assert set(GROUND_CLASSES) == {13, 29}


def test_yolos_onnx_matches_torch_contract() -> None:
    pytest.importorskip("onnxruntime")
    from kardon.lab.detector import ONNX_PATH, TARGET_CLASSES

    if not ONNX_PATH.exists():
        pytest.skip("yolos ONNX not exported")
    from kardon.lab.detector import OnnxCocoDetector

    detector = OnnxCocoDetector("yolos-tiny", 0.5)
    img = Image.new("RGB", (640, 480), (120, 140, 110))
    result = detector.predict(img)
    assert set(result["counts"]) == set(TARGET_CLASSES)
    assert result["width"] == 640 and result["height"] == 480
    for det in result["detections"]:
        assert det.class_name in TARGET_CLASSES
        assert 0 <= det.confidence <= 1
        assert det.x1 <= det.x2 and det.y1 <= det.y2


def test_vegetation_mask_saved(tmp_path: Path) -> None:
    from kardon.vision.vegetation import analyze_vegetation

    img = Image.new("RGB", (300, 200), (30, 140, 40))
    mask = tmp_path / "mask.png"
    result = analyze_vegetation(img, mask_path=mask)
    assert mask.exists()
    assert result["vegetation_fraction"] > 0.9
    assert result["mask_path"] == str(mask)
    assert "не NDVI" in result["mask_note"]
