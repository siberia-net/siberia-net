from __future__ import annotations

from pathlib import Path

import pytest

from vision import model_registry


def test_registry_loads_all_models() -> None:
    registry = model_registry.load_registry()
    assert registry["schema_version"] == 1
    assert len(registry["models"]) == 8
    ids = {m["model_id"] for m in registry["models"]}
    assert "pyronear/rexnet1_0x" in ids
    assert "pyronear/resnet34" in ids
    assert "shawnmichael/vit-base-fire-smoke-detection-v6" in ids
    assert registry["default_model_id"] in ids
    assert registry["default_fire_smoke_model_id"] in ids
    assert sum(1 for m in registry["models"] if m.get("selected")) == 1
    for model in registry["models"]:
        assert model["task"] in ("binary_image_classification", "fire_smoke_classification")
        assert model["weights_license"] == "Apache-2.0"
        assert len(model["weights_sha256"]) == 64
    classifiers = [m for m in registry["models"] if m["task"] == "binary_image_classification"]
    assert len(classifiers) >= 7
    # available_models зависит от скачанных весов; в CI весов нет.
    available = model_registry.available_models(task="binary_image_classification")
    assert all(model_registry.weights_present(m) for m in available)
    fire_smoke = [m for m in registry["models"] if m["task"] == "fire_smoke_classification"]
    assert len(fire_smoke) == 1


def test_unknown_model_raises() -> None:
    with pytest.raises(model_registry.RegistryError):
        model_registry.get_model("pyronear/does-not-exist")


def test_baseline_weights_verify() -> None:
    entry = model_registry.get_model("pyronear/rexnet1_0x")
    if not model_registry.weights_present(entry):
        pytest.skip("baseline weights not downloaded")
    assert model_registry.verify_weights(entry) == entry["weights_sha256"]
    assert any(m["model_id"] == entry["model_id"] for m in model_registry.available_models())


def test_registry_paths_inside_project() -> None:
    entry = model_registry.get_model()
    path = model_registry.model_path(entry)
    assert str(path).startswith(str(model_registry.ROOT))
