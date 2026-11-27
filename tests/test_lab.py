from __future__ import annotations

from lab.detector import MODELS, TARGET_CLASSES


def test_lab_scope_and_models() -> None:
    assert TARGET_CLASSES == ("person", "car", "truck", "bus", "motorcycle", "bicycle")
    assert set(MODELS) == {"yolos-tiny", "yolos-small"}
    assert all(v.startswith("hustvl/") for v in MODELS.values())


def test_lab_has_no_persistence_contract() -> None:
    import lab.detector as detector

    assert not hasattr(detector, "save")
    assert not hasattr(detector, "DefectReport")
