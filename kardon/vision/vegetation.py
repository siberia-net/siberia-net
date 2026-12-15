"""Deterministic RGB vegetation indices for offline agricultural frames.

These are vegetation-index estimates (ExG / VARI / GLI), not a trained
agronomic diagnosis. Quality metrics are produced by `vision.quality`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from kardon.vision.quality import quality_from_rgb

MAX_SIDE = 768


def _save_mask(img: Image.Image, mask: np.ndarray, path: Path) -> None:
    """Зелёная полупрозрачная маска поверх уменьшенного кадра (RGB-индекс)."""
    base = img.convert("RGB")
    if base.size != (mask.shape[1], mask.shape[0]):
        base = base.resize((mask.shape[1], mask.shape[0]), Image.Resampling.BILINEAR)
    overlay = Image.new("RGBA", base.size, (145, 170, 131, 0))
    alpha = Image.fromarray((mask.astype(np.uint8) * 120), mode="L")
    overlay.putalpha(alpha)
    out = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, quality=90)


def analyze_vegetation(
    img: Image.Image, grid: int = 3, mask_path: str | Path | None = None
) -> dict:
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    scale = min(1.0, MAX_SIDE / max(w, h))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    exg = 2.0 * g - r - b
    vari = (g - r) / (g + r - b + 1e-6)
    gli = (2.0 * g - r - b) / (2.0 * g + r + b + 1e-6)
    veg = exg > 0.05
    veg_fraction = float(veg.mean())
    if mask_path is not None:
        try:
            _save_mask(img, veg, Path(mask_path))
        except OSError:
            mask_path = None

    quality = quality_from_rgb(arr, grid_size=grid)

    grid_means: list[list[float | None]] = []
    for gy in range(grid):
        row: list[float | None] = []
        for gx in range(grid):
            cell = exg[
                gy * exg.shape[0] // grid : (gy + 1) * exg.shape[0] // grid,
                gx * exg.shape[1] // grid : (gx + 1) * exg.shape[1] // grid,
            ]
            row.append(round(float(cell.mean()), 4) if cell.size else None)
        grid_means.append(row)

    low_vigor = float((veg & (vari < 0.10)).mean())
    return {
        "method": "RGB vegetation indices (ExG, VARI, GLI)",
        "disclaimer": (
            "RGB-индексы ExG/VARI/GLI по одному кадру без калибровки камеры: это не NDVI и "
            "не мультиспектральное измерение. Оценка не является агрономическим диагнозом и "
            "не заменяет наземную проверку. Сравнивайте кадры только при сопоставимых освещении, камере и ракурсе."
        ),
        "vegetation_fraction": round(veg_fraction, 4),
        "exg_mean": round(float(exg.mean()), 4),
        "exg_mean_on_vegetation": round(float(exg[veg].mean()), 4) if veg.any() else None,
        "vari_mean": round(float(vari.mean()), 4),
        "gli_mean": round(float(gli.mean()), 4),
        "low_vigor_fraction": round(low_vigor, 4),
        "grid_exg_mean": grid_means,
        "quality": quality,
        "mask_path": str(mask_path) if mask_path is not None else None,
        "mask_note": (
            "Маска построена по RGB-индексу ExG. Это не NDVI, не семантическая "
            "сегментация и не диагноз состояния растений."
        ),
    }
