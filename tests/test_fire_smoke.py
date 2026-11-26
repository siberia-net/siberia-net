from __future__ import annotations

from pathlib import Path

import pytest

from schemas import ModelInfo
from tests.test_schema import make
from vision import model_registry
from vision.fire_smoke import CLASSES, load_fire_smoke


def test_fire_smoke_model_registered() -> None:
    entry = model_registry.get_model(
        model_registry.load_registry()["default_fire_smoke_model_id"]
    )
    assert entry["task"] == "fire_smoke_classification"
    assert entry["classes"] == list(CLASSES)
    assert entry["weights_license"] == "Apache-2.0"


def test_fire_smoke_inference() -> None:
    classifier, err = load_fire_smoke()
    if classifier is None:
        pytest.skip(err or "fire/smoke weights not downloaded")
    from PIL import Image

    img = Image.new("RGB", (320, 240), (40, 120, 50))
    result = classifier.predict(img)
    assert result["class"] in CLASSES
    assert 0.0 <= result["confidence"] <= 1.0
    assert abs(sum(result["probabilities"].values()) - 1.0) < 1e-3
    assert result["localization"] is False
    assert len(result["fingerprint"]) == 64
    assert classifier.info()["temperature"] > 0
