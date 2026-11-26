"""Оценка качества кадра без ML: резкость, контраст, экспозиция.

Эвристика нужна как независимый сигнал: плохой кадр повышает неопределённость
классификации и попадает в ограничения результата.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 768


def quality_from_rgb(arr: np.ndarray, grid_size: int = 3) -> dict:
    """arr: float RGB [0,1], HxWx3. Возвращает метрики и score 0..1."""
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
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

    score = 0.0
    score += 0.4 * min(1.0, sharpness / 0.004)
    score += 0.3 * min(1.0, contrast / 0.16)
    score += 0.3 * (1.0 - min(1.0, abs(brightness - 0.5) / 0.5))
    score -= 0.5 * overexposed + 0.5 * underexposed
    score = round(max(0.0, min(1.0, score)), 3)

    return {
        "score": score,
        "brightness": round(brightness, 4),
        "contrast": round(contrast, 4),
        "sharpness": round(sharpness, 5),
        "overexposed_fraction": round(overexposed, 4),
        "underexposed_fraction": round(underexposed, 4),
        "grid_size": grid_size,
        "method": "sharpness/contrast/exposure heuristic",
    }


def assess_quality(img: Image.Image, grid_size: int = 3) -> dict:
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    scale = min(1.0, MAX_SIDE / max(w, h))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    return quality_from_rgb(arr, grid_size=grid_size)
