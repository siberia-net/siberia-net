"""Local image metadata, capture-quality preflight and perceptual hashes.

Everything is offline: Pillow/NumPy plus an optional native helper. The native
DLL is only a fast path for the same metrics; its absence never blocks import.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
_NATIVE = None
_NATIVE_TRIED = False


def _native_lib():
    global _NATIVE, _NATIVE_TRIED
    if _NATIVE_TRIED:
        return _NATIVE
    _NATIVE_TRIED = True
    candidates = (
        Path(__file__).resolve().parents[1] / "native" / "bin" / "kardon_metrics.dll",
        Path(__file__).resolve().parents[1] / "native" / "kardon_metrics.dll",
    )
    if os.environ.get("KARDON_NATIVE_DIR"):
        candidates = (
            Path(os.environ["KARDON_NATIVE_DIR"]) / "bin" / "kardon_metrics.dll",
            Path(os.environ["KARDON_NATIVE_DIR"]) / "kardon_metrics.dll",
        ) + candidates
    for path in candidates:
        if not path.exists():
            continue
        try:
            lib = ctypes.CDLL(str(path))
            lib.kardon_dhash.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
            lib.kardon_dhash.restype = ctypes.c_int
            _NATIVE = lib
            break
        except OSError:
            continue
    return _NATIVE


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _gps(value):
    try:
        degrees, minutes, seconds = (float(part) for part in value)
        return degrees + minutes / 60 + seconds / 3600
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def exif_meta(image: Image.Image) -> dict:
    exif = image.getexif()
    if not exif:
        return {}
    data = {}
    try:
        taken = exif.get(36867) or exif.get(306)
        if taken:
            data["taken_at"] = str(taken)[:40]
        make = exif.get(271)
        model = exif.get(272)
        if make or model:
            data["camera"] = " ".join(str(part) for part in (make, model) if part)[:120]
        gps = exif.get_ifd(34853) or {}
        if gps:
            lat = _gps(gps.get(2))
            lon = _gps(gps.get(4))
            if lat is not None:
                data["lat"] = -lat if str(gps.get(1, "N")).upper().startswith("S") else lat
            if lon is not None:
                data["lon"] = -lon if str(gps.get(3, "E")).upper().startswith("W") else lon
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return data


def dhash(image: Image.Image, size: int = 8) -> str:
    gray = ImageOps.grayscale(image).resize((size + 1, size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    bits = (pixels[:, 1:] > pixels[:, :-1]).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bool(bit))
    return f"{value:016x}"


def native_dhash(path: str | Path) -> str:
    lib = _native_lib()
    if lib is None:
        return ""
    buffer = ctypes.create_string_buffer(17)
    try:
        if lib.kardon_dhash(str(path).encode("utf-8"), buffer, 17):
            return buffer.value.decode("ascii", "ignore")
    except Exception:  # noqa: BLE001
        return ""
    return ""


def hamming(a: str, b: str) -> int:
    try:
        return (int(a, 16) ^ int(b, 16)).bit_count()
    except (TypeError, ValueError):
        return 64


def quality_metrics(image: Image.Image) -> dict:
    rgb = image.convert("RGB")
    gray = ImageOps.grayscale(rgb)
    sample = gray.copy()
    sample.thumbnail((512, 512))
    pixels = np.asarray(sample, dtype=np.float32)
    mean = float(pixels.mean())
    std = float(pixels.std())
    edges = np.asarray(sample.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    sharpness = float(edges.var())
    dark = float((pixels < 18).mean())
    bright = float((pixels > 242).mean())
    score = 1.0
    if mean < 42:
        score -= min(0.45, (42 - mean) / 80)
    if mean > 218:
        score -= min(0.4, (mean - 218) / 80)
    if std < 18:
        score -= min(0.35, (18 - std) / 50)
    if sharpness < 90:
        score -= min(0.5, (90 - sharpness) / 220)
    if dark > 0.5 or bright > 0.5:
        score -= 0.2
    score = max(0.0, min(1.0, score))
    if sharpness < 75:
        status, advice = "soft", "Кадр выглядит размытым — лучше переснять."
    elif mean < 45:
        status, advice = "dark", "Кадр слишком тёмный — проверьте освещение."
    elif mean > 215:
        status, advice = "bright", "Кадр пересвечен — уменьшите экспозицию."
    elif std < 20:
        status, advice = "flat", "Мало контраста — область может быть неразличима."
    else:
        status, advice = "ok", "Кадр пригоден для анализа."
    return {
        "score": round(score, 3),
        "status": status,
        "mean": round(mean, 1),
        "contrast": round(std, 1),
        "sharpness": round(sharpness, 1),
        "dark_fraction": round(dark, 3),
        "bright_fraction": round(bright, 3),
        "advice": advice,
        "usable": score >= 0.35,
        "width": rgb.width,
        "height": rgb.height,
    }


def inspect(path: str | Path) -> dict:
    path = Path(path)
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        meta = exif_meta(image)
        quality = quality_metrics(image)
        phash = native_dhash(path) or dhash(image)
    return {
        "path": str(path),
        "name": path.name,
        "sha256": sha256_file(path),
        "width": quality.pop("width"),
        "height": quality.pop("height"),
        "quality": quality,
        "phash": phash,
        "taken_at": meta.get("taken_at", ""),
        "lat": meta.get("lat"),
        "lon": meta.get("lon"),
        "meta": meta,
    }


def scan_folder(root: str | Path, limit: int = 5000) -> list[str]:
    root = Path(root)
    if not root.exists() or not root.is_dir():
        return []
    found: list[str] = []
    for path in sorted(root.rglob("*")):
        if len(found) >= limit:
            break
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        if path.is_file() and path.suffix.lower() in SUPPORTED:
            found.append(str(path))
    return found


def series_quality(items: list[dict]) -> dict:
    qualities = []
    for item in items:
        try:
            data = json.loads(item.get("quality_json") or "{}")
        except ValueError:
            data = {}
        if data:
            qualities.append(data)
    if not qualities:
        return {"ready": False, "count": len(items), "usable": 0, "average": None, "advice": []}
    usable = sum(1 for q in qualities if q.get("usable", True))
    average = sum(float(q.get("score", 0)) for q in qualities) / len(qualities)
    advice = sorted({q.get("advice", "") for q in qualities if q.get("status") not in ("ok", "")})
    return {
        "ready": True,
        "count": len(qualities),
        "usable": usable,
        "average": round(average, 3),
        "suitable": usable >= max(1, math.ceil(len(qualities) * 0.6)),
        "advice": [line for line in advice if line][:6],
    }
