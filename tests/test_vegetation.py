from __future__ import annotations

from PIL import Image

from kardon.vision.vegetation import analyze_vegetation


def test_green_field_is_vegetation() -> None:
    img = Image.new("RGB", (160, 120), (30, 140, 50))
    res = analyze_vegetation(img)
    assert res["vegetation_fraction"] > 0.95
    assert res["exg_mean"] > 0
    assert res["grid_exg_mean"] and len(res["grid_exg_mean"]) == 3
    assert 0.0 <= res["quality"]["score"] <= 1.0
    assert "disclaimer" in res


def test_gray_scene_is_not_vegetation() -> None:
    img = Image.new("RGB", (160, 120), (128, 128, 128))
    res = analyze_vegetation(img)
    assert res["vegetation_fraction"] < 0.05


def test_vegetation_shape_and_disclaimer() -> None:
    img = Image.new("RGB", (64, 64), (40, 110, 60))
    res = analyze_vegetation(img, grid=3)
    for key in (
        "vegetation_fraction",
        "exg_mean",
        "vari_mean",
        "gli_mean",
        "low_vigor_fraction",
        "quality",
    ):
        assert key in res
    assert "агрономическим" in res["disclaimer"]
