"""Deterministic RGB vegetation indices for offline agricultural frames.

These are vegetation-index estimates (ExG / VARI / GLI), not a trained
agronomic diagnosis. They give a reproducible baseline that works fully
offline and without any model download.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 768


def analyze_vegetation(img: Image.Image, grid: int = 3) -> dict:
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

    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lap = (
        -4.0 * lum
        + np.roll(lum, 1, axis=0)
        + np.roll(lum, -1, axis=0)
        + np.roll(lum, 1, axis=1)
        + np.roll(lum, -1, axis=1)
    )
    sharpness = float(lap[1:-1, 1:-1].var()) if min(lum.shape) > 2 else 0.0
    brightness = float(lum.mean())
    contrast = float(lum.std())
    overexposed = float((lum > 0.95).mean())
    underexposed = float((lum < 0.05).mean())

    quality = 0.0
    quality += 0.4 * min(1.0, sharpness / 0.004)
    quality += 0.3 * min(1.0, contrast / 0.16)
    quality += 0.3 * (1.0 - min(1.0, abs(brightness - 0.5) / 0.5))
    quality -= 0.5 * overexposed + 0.5 * underexposed
    quality = round(max(0.0, min(1.0, quality)), 3)

    grid_means: list[list[float | None]] = []
    gh = max(1, h // grid)
    gw = max(1, w // grid)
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
            "Индексная оценка по одному RGB-кадру без калибровки камеры. "
            "Не является агрономическим диагнозом, не заменяет наземную проверку."
        ),
        "vegetation_fraction": round(veg_fraction, 4),
        "exg_mean": round(float(exg.mean()), 4),
        "exg_mean_on_vegetation": round(float(exg[veg].mean()), 4) if veg.any() else None,
        "vari_mean": round(float(vari.mean()), 4),
        "gli_mean": round(float(gli.mean()), 4),
        "low_vigor_fraction": round(low_vigor, 4),
        "grid_exg_mean": grid_means,
        "quality": {
            "score": quality,
            "brightness": round(brightness, 4),
            "contrast": round(contrast, 4),
            "sharpness": round(sharpness, 5),
            "overexposed_fraction": round(overexposed, 4),
            "underexposed_fraction": round(underexposed, 4),
            "grid_size": grid,
        },
    }
