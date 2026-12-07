"""Ручные пометки на кадрах: проверка, отрисовка и экспорт.

Координаты хранятся нормализованными (0..1), поэтому разметка не зависит от
разрешения предпросмотра. Модуль не готовит наборы для наблюдения за людьми:
это редактор комментариев и областей для отчётов и служебных материалов.
"""

from __future__ import annotations

import math
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

MAX_SHAPES = 600
MAX_TEXT = 500
COLOR = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _number(value, fallback: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(result):
        return fallback
    return result


def _clamp(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 6)


def empty_payload(width: int = 0, height: int = 0) -> dict:
    return {"version": 1, "width": int(width or 0), "height": int(height or 0), "shapes": []}


def validate(payload: dict, *, width: int = 0, height: int = 0) -> dict:
    """Проверить и нормализовать разметку из браузера."""
    if not isinstance(payload, dict):
        raise ValueError("Разметка должна быть объектом.")
    shapes = payload.get("shapes")
    if not isinstance(shapes, list):
        raise ValueError("Поле shapes должно быть списком.")
    if len(shapes) > MAX_SHAPES:
        raise ValueError(f"Слишком много пометок: максимум {MAX_SHAPES}.")
    clean: list[dict] = []
    for raw in shapes:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("type") or "")
        color = str(raw.get("color") or "#f2b84b")
        if not COLOR.match(color):
            color = "#f2b84b"
        line_width = max(1, min(14, int(_number(raw.get("width"), 3))))
        if kind == "rect":
            clean.append(
                {
                    "id": str(raw.get("id") or uuid.uuid4().hex[:10])[:32],
                    "type": "rect",
                    "x": _clamp(_number(raw.get("x"))),
                    "y": _clamp(_number(raw.get("y"))),
                    "w": _clamp(_number(raw.get("w"))),
                    "h": _clamp(_number(raw.get("h"))),
                    "color": color,
                    "width": line_width,
                }
            )
        elif kind == "line":
            clean.append(
                {
                    "id": str(raw.get("id") or uuid.uuid4().hex[:10])[:32],
                    "type": "line",
                    "x1": _clamp(_number(raw.get("x1"))),
                    "y1": _clamp(_number(raw.get("y1"))),
                    "x2": _clamp(_number(raw.get("x2"))),
                    "y2": _clamp(_number(raw.get("y2"))),
                    "color": color,
                    "width": line_width,
                }
            )
        elif kind == "text":
            text = " ".join(str(raw.get("text") or "").split())[:MAX_TEXT]
            if not text:
                continue
            clean.append(
                {
                    "id": str(raw.get("id") or uuid.uuid4().hex[:10])[:32],
                    "type": "text",
                    "x": _clamp(_number(raw.get("x"))),
                    "y": _clamp(_number(raw.get("y"))),
                    "text": text,
                    "color": color,
                    "font": max(10, min(80, int(_number(raw.get("font"), 24)))),
                }
            )
    return {
        "version": 1,
        "width": int(_number(payload.get("width"), width) or width or 0),
        "height": int(_number(payload.get("height"), height) or height or 0),
        "shapes": clean,
    }


def _font(size: int):
    for name in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(image_path: str | Path, payload: dict, target: Path, *, fmt: str = "png") -> Path:
    """Отрисовать изображение с пометками. Возвращает путь к результату."""
    source = Path(image_path)
    if not source.exists():
        raise FileNotFoundError("Исходный кадр не найден.")
    with Image.open(source) as opened:
        picture = ImageOps.exif_transpose(opened).convert("RGB")
    draw = ImageDraw.Draw(picture)
    scale_x = picture.width / 1000.0
    scale_y = picture.height / 1000.0
    for shape in payload.get("shapes", []):
        color = shape.get("color") or "#f2b84b"
        if shape.get("type") == "rect":
            x = shape["x"] * picture.width
            y = shape["y"] * picture.height
            x2 = (shape["x"] + shape["w"]) * picture.width
            y2 = (shape["y"] + shape["h"]) * picture.height
            draw.rectangle((x, y, x2, y2), outline=color, width=max(2, int(shape["width"] * scale_x)))
        elif shape.get("type") == "line":
            draw.line(
                (
                    shape["x1"] * picture.width,
                    shape["y1"] * picture.height,
                    shape["x2"] * picture.width,
                    shape["y2"] * picture.height,
                ),
                fill=color,
                width=max(2, int(shape["width"] * scale_x)),
            )
        elif shape.get("type") == "text":
            font = _font(max(10, int(shape["font"] * picture.height / 1000.0)))
            draw.text(
                (shape["x"] * picture.width, shape["y"] * picture.height),
                shape["text"],
                fill=color,
                font=font,
                stroke_width=max(1, int(2 * scale_x)),
                stroke_fill="#101014",
            )
    target.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "pdf":
        picture.save(target, "PDF", resolution=150.0)
    else:
        picture.save(target, "PNG", optimize=True)
    return target


def export(
    *,
    analysis_id: str,
    image_path: str | Path,
    payload: dict,
    output_dir: Path,
    fmt: str = "png",
) -> dict:
    fmt = "pdf" if fmt == "pdf" else "png"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", analysis_id)[:80]
    target = output_dir / f"{safe_id}-{stamp}-{uuid.uuid4().hex[:4]}.{fmt}"
    render(image_path, payload, target, fmt=fmt)
    return {
        "path": str(target),
        "name": target.name,
        "format": fmt,
        "bytes": target.stat().st_size,
        "created_at": _now(),
    }
