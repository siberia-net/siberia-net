"""Draw detection boxes onto a copy of the analyzed frame."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from kardon.core.schemas import Detection

COLORS = {
    "fire": (214, 48, 49),
    "smoke": (230, 126, 34),
}
LABELS = {"fire": "огонь", "smoke": "дым"}


def _font(size: int = 16):
    candidates = [
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
    return ImageFont.load_default()


def annotate(img: Image.Image, detections: list[Detection], out_path: str | Path) -> str:
    canvas = img.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    font = _font(max(14, min(canvas.size) // 40))
    line_width = max(2, min(canvas.size) // 300)
    for det in detections:
        color = COLORS.get(det.class_name, (52, 152, 219))
        box = [det.x1, det.y1, det.x2, det.y2]
        draw.rectangle(box, outline=color, width=line_width)
        label = f"{LABELS.get(det.class_name, det.class_name)} {det.confidence:.0%}"
        try:
            left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
            tw, th = right - left, bottom - top
        except Exception:
            tw, th = 8 * len(label), 14
        ty = max(0, det.y1 - th - 6)
        draw.rectangle([det.x1, ty, det.x1 + tw + 8, ty + th + 6], fill=color)
        draw.text((det.x1 + 4, ty + 3), label, fill=(255, 255, 255), font=font)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=90)
    return str(out_path)
