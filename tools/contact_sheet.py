"""Собрать контактный лист из скриншотов для визуальной проверки.

Запуск: python tools/contact_sheet.py audit/before --out audit/before-sheet.jpg
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("--out", required=True)
    parser.add_argument("--cell", type=int, default=640)
    parser.add_argument("--cell-height", type=int, default=420)
    parser.add_argument("--cols", type=int, default=3)
    args = parser.parse_args()

    files = sorted(Path(args.source).glob("*.jpg")) + sorted(Path(args.source).glob("*.png"))
    if not files:
        raise SystemExit("нет изображений")

    cells = []
    for path in files:
        image = Image.open(path).convert("RGB")
        ratio = min(args.cell / image.width, args.cell_height / image.height)
        cell = image.resize(
            (max(1, round(image.width * ratio)), max(1, round(image.height * ratio))),
            Image.LANCZOS,
        )
        canvas = Image.new("RGB", (args.cell, args.cell_height + 22), (16, 16, 16))
        canvas.paste(cell, ((args.cell - cell.width) // 2, 22))
        ImageDraw.Draw(canvas).text((6, 4), f"{path.stem}  {image.width}x{image.height}", fill=(230, 230, 230))
        cells.append(canvas)

    rows = [cells[i : i + args.cols] for i in range(0, len(cells), args.cols)]
    width = args.cell * args.cols
    height = sum(max(c.height for c in row) for row in rows)
    sheet = Image.new("RGB", (width, height), (8, 8, 8))
    y = 0
    for row in rows:
        x = 0
        for cell in row:
            sheet.paste(cell, (x, y))
            x += args.cell
        y += max(c.height for c in row)
    sheet.save(args.out, quality=82)
    print(f"{args.out} {sheet.width}x{sheet.height} ({len(files)} кадров)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
