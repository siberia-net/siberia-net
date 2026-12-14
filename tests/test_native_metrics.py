from __future__ import annotations

import time
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from kardon.core import imaging


def _photo(path: Path, size: tuple[int, int] = (1280, 960)) -> Path:
    width, height = size
    image = Image.new("RGB", size, (38, 64, 46))
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 64):
        draw.rectangle([x, 0, x + 26, height], fill=(96, 128, 84))
    for y in range(0, height, 90):
        draw.line([(0, y), (width, y + 24)], fill=(214, 186, 122), width=7)
    draw.ellipse([width * 0.3, height * 0.25, width * 0.7, height * 0.75], fill=(58, 86, 62))
    image.save(path, quality=90)
    return path


def test_native_analyze_matches_pil_summary(tmp_path: Path) -> None:
    if imaging.native_analyze(tmp_path / "missing.jpg") is not None:
        pytest.skip("native metrics library is not available")
    path = _photo(tmp_path / "field.jpg")
    native = imaging.native_analyze(path)
    if native is None:
        pytest.skip("WIC cannot decode this fixture")
    assert native["width"] == 1280 and native["height"] == 960
    assert len(native["phash"]) == 16
    with Image.open(path) as image:
        fallback = imaging.quality_metrics(image)
    report = imaging.inspect(path)
    assert report["phash"] == native["phash"]
    assert report["phash"] == imaging.native_dhash(path)
    assert report["width"] == 1280 and report["height"] == 960
    assert report["quality"]["status"] == fallback["status"]
    assert report["quality"]["mean"] == pytest.approx(fallback["mean"], abs=1.0)
    assert report["quality"]["contrast"] == pytest.approx(fallback["contrast"], abs=1.0)
    assert report["quality"]["sharpness"] == pytest.approx(fallback["sharpness"], rel=0.12)


def test_native_is_fast_on_large_jpeg(tmp_path: Path) -> None:
    path = _photo(tmp_path / "large.jpg", (3200, 2400))
    imaging.inspect(path)
    started = time.perf_counter()
    report = imaging.inspect(path)
    elapsed = time.perf_counter() - started
    assert len(report["phash"]) == 16
    # Старый путь с CopyPixels на каждый пиксель занимал секунды; быстрый — сотни мс.
    assert elapsed < 1.5


def test_webp_uses_python_fallback(tmp_path: Path) -> None:
    path = tmp_path / "frame.webp"
    Image.new("RGB", (320, 240), (60, 110, 70)).save(path, format="WEBP", quality=80)
    assert imaging.native_analyze(path) is None
    report = imaging.inspect(path)
    assert report["width"] == 320 and report["height"] == 240
    assert len(report["phash"]) == 16
    assert report["quality"]["status"] in {"ok", "soft", "dark", "bright", "flat"}
