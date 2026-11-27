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


def test_analysis_key_is_configuration_sensitive() -> None:
    from vision.pipeline import analysis_config_key

    base = analysis_config_key(threshold=0.5, use_fire_smoke=True)
    assert len(base) == 64
    assert base != analysis_config_key(threshold=0.7, use_fire_smoke=True)
    assert base != analysis_config_key(
        threshold=0.5, use_fire_smoke=True, model_id="pyronear/resnet18"
    )
    # ключ детерминирован
    assert base == analysis_config_key(threshold=0.5, use_fire_smoke=True)
    registry = model_registry.load_registry()
    entry = model_registry.get_model(registry["default_fire_smoke_model_id"])
    if not model_registry.weights_present(entry):
        pytest.skip("fire/smoke weights not downloaded")
    assert base != analysis_config_key(threshold=0.5, use_fire_smoke=False)
