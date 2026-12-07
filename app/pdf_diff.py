"""Визуальное сравнение двух PDF-отчётов.

Используется PDFium (pypdfium2, BSD-3-Clause) для рендеринга страниц и
pypdf (BSD-3-Clause) для текста. PyMuPDF с AGPL-лицензией не требуется.

Сравнение только читает исходные PDF. Результаты (страницы A/B и карта
различий) складываются в отдельный каталог data/exports/report-diff.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageOps
from pypdf import PdfReader

MAX_PAGES = 80
SCALE = 1.6
THRESHOLD = 28
ID = re.compile(r"^[a-f0-9]{16}$")
KINDS = {"left", "right", "diff"}


def _digest(*paths: Path) -> str:
    hasher = hashlib.sha256()
    for path in paths:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(chunk)
        hasher.update(path.name.encode("utf-8"))
    return hasher.hexdigest()[:16]


def _render(path: Path, limit: int) -> list[Image.Image]:
    document = pdfium.PdfDocument(path)
    pages = []
    try:
        for index in range(min(len(document), limit)):
            page = document[index]
            try:
                image = page.render(scale=SCALE).to_pil().convert("RGB")
            finally:
                page.close()
            pages.append(image)
    finally:
        document.close()
    return pages


def _text(path: Path) -> list[str]:
    try:
        reader = PdfReader(str(path))
        return [(page.extract_text() or "").strip() for page in reader.pages]
    except Exception:
        return []


def _changed_boxes(diff: Image.Image, limit: int = 24) -> list[dict]:
    """Крупные области изменений без тяжёлой сегментации."""
    mask = diff.point(lambda value: 255 if value > THRESHOLD else 0)
    boxes = mask.getbbox()
    if not boxes:
        return []
    # Разбиваем изображение на сетку и оставляем заметно изменённые ячейки.
    width, height = mask.size
    columns, rows = 6, 8
    cell_w, cell_h = width / columns, height / rows
    result = []
    pixels = mask.load()
    for row in range(rows):
        for column in range(columns):
            left = int(column * cell_w)
            top = int(row * cell_h)
            right = int((column + 1) * cell_w)
            bottom = int((row + 1) * cell_h)
            changed = 0
            for y in range(top, bottom, 4):
                for x in range(left, right, 4):
                    if pixels[x, y]:
                        changed += 1
            total = max(1, ((right - left) // 4) * ((bottom - top) // 4))
            ratio = changed / total
            if ratio >= 0.08:
                result.append(
                    {
                        "x": round(column / columns, 4),
                        "y": round(row / rows, 4),
                        "w": round(1 / columns, 4),
                        "h": round(1 / rows, 4),
                        "ratio": round(ratio, 4),
                    }
                )
            if len(result) >= limit:
                return result
    return result


def _overlay(left: Image.Image, right: Image.Image, diff: Image.Image) -> Image.Image:
    canvas = ImageOps.grayscale(left).convert("RGB")
    canvas = Image.blend(canvas, Image.new("RGB", canvas.size, "white"), 0.35)
    red = Image.new("RGB", canvas.size, "#d94841")
    mask = diff.point(lambda value: 92 if value > THRESHOLD else 0)
    canvas.paste(red, (0, 0), mask)
    draw = ImageDraw.Draw(canvas)
    for box in _changed_boxes(diff):
        x, y = box["x"] * canvas.width, box["y"] * canvas.height
        w, h = box["w"] * canvas.width, box["h"] * canvas.height
        draw.rectangle((x, y, x + w, y + h), outline="#ff6b5e", width=2)
    return canvas


def _text_changes(left: str, right: str) -> dict:
    words_a = left.split()
    words_b = right.split()
    matcher = difflib.SequenceMatcher(a=words_a, b=words_b)
    added, removed = [], []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "delete"):
            removed.extend(words_a[i1:i2])
        if tag in ("replace", "insert"):
            added.extend(words_b[j1:j2])
    return {
        "changed": left != right,
        "added": " ".join(added[:60]),
        "removed": " ".join(removed[:60]),
    }


def compare(
    *,
    left_id: str,
    right_id: str,
    left_pdf: Path,
    right_pdf: Path,
    output_root: Path,
    limit: int = MAX_PAGES,
) -> dict:
    left_pdf, right_pdf = Path(left_pdf), Path(right_pdf)
    for path in (left_pdf, right_pdf):
        if not path.exists():
            raise FileNotFoundError(path.name)
    diff_id = _digest(left_pdf, right_pdf)
    folder = Path(output_root) / diff_id
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / "manifest.json"
    if manifest_path.exists():
        try:
            cached = json.loads(manifest_path.read_text(encoding="utf-8"))
            if cached.get("left_id") == left_id and cached.get("right_id") == right_id:
                return cached
        except (OSError, ValueError):
            pass

    left_pages = _render(left_pdf, limit)
    right_pages = _render(right_pdf, limit)
    left_text = _text(left_pdf)
    right_text = _text(right_pdf)
    pages = []
    total_changed = 0
    for index in range(max(len(left_pages), len(right_pages))):
        page_number = index + 1
        left_image = left_pages[index] if index < len(left_pages) else None
        right_image = right_pages[index] if index < len(right_pages) else None
        width = max(
            left_image.width if left_image else 0,
            right_image.width if right_image else 0,
            1,
        )
        height = max(
            left_image.height if left_image else 0,
            right_image.height if right_image else 0,
            1,
        )

        def fit(image: Image.Image | None) -> Image.Image:
            if image is None:
                return Image.new("RGB", (width, height), "white")
            return ImageOps.pad(image, (width, height), color="white")

        left_fit, right_fit = fit(left_image), fit(right_image)
        diff = ImageChops.difference(left_fit, right_fit).convert("L")
        mask = diff.point(lambda value: 255 if value > THRESHOLD else 0)
        changed = sum(mask.histogram()[255:])
        ratio = changed / max(1, width * height)
        text = _text_changes(
            left_text[index] if index < len(left_text) else "",
            right_text[index] if index < len(right_text) else "",
        )
        if ratio > 0.00005 or text["changed"] or left_image is None or right_image is None:
            total_changed += 1
        left_name = f"left-{page_number}.png"
        right_name = f"right-{page_number}.png"
        diff_name = f"diff-{page_number}.png"
        left_fit.save(folder / left_name, optimize=True)
        right_fit.save(folder / right_name, optimize=True)
        _overlay(left_fit, right_fit, diff).save(folder / diff_name, optimize=True)
        pages.append(
            {
                "page": page_number,
                "changed_ratio": round(ratio, 6),
                "changed": bool(ratio > 0.00005 or text["changed"]),
                "added_page": left_image is None,
                "removed_page": right_image is None,
                "text_added": text["added"],
                "text_removed": text["removed"],
                "boxes": _changed_boxes(diff),
                "left_url": f"/api/reports/visual-diff/{diff_id}/left/{page_number}",
                "right_url": f"/api/reports/visual-diff/{diff_id}/right/{page_number}",
                "diff_url": f"/api/reports/visual-diff/{diff_id}/diff/{page_number}",
            }
        )

    result = {
        "id": diff_id,
        "left_id": left_id,
        "right_id": right_id,
        "left_pages": len(left_pages),
        "right_pages": len(right_pages),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pages": pages,
        "changed_pages": total_changed,
        "unchanged_pages": len(pages) - total_changed,
        "added_pages": [page["page"] for page in pages if page["added_page"]],
        "removed_pages": [page["page"] for page in pages if page["removed_page"]],
        "note": "Сравнение отображает страницы и различия. Исходные PDF не изменяются.",
    }
    manifest_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def finish(result: dict, right_id: str) -> dict:
    result["right_id"] = right_id
    return result


def image(output_root: Path, diff_id: str, kind: str, page: int) -> Path:
    if not ID.match(diff_id) or kind not in KINDS or page < 1 or page > MAX_PAGES:
        raise ValueError("Недопустимый файл сравнения.")
    path = Path(output_root) / diff_id / f"{kind}-{page}.png"
    if not path.exists():
        raise FileNotFoundError(path.name)
    return path
