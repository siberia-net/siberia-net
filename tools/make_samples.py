"""Generate synthetic fixtures for smoke tests and UI demos.

These are NOT real drone footage and must not be used to claim detection quality.
They only prove that the pipeline, storage and reporting work end to end.
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "samples"


def _noise_background(w: int, h: int, base: tuple[int, int, int], spread: int) -> Image.Image:
    img = Image.new("RGB", (w, h), base)
    px = img.load()
    rnd = random.Random(42)
    for y in range(h):
        for x in range(w):
            px[x, y] = tuple(
                max(0, min(255, c + rnd.randint(-spread, spread))) for c in base
            )
    return img


def forest(w: int = 640, h: int = 480) -> Image.Image:
    img = _noise_background(w, h, (38, 96, 45), 26)
    d = ImageDraw.Draw(img)
    rnd = random.Random(7)
    for _ in range(220):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r = rnd.randint(6, 22)
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=(30 + rnd.randint(0, 30), 80 + rnd.randint(0, 50), 35))
    return img.filter(ImageFilter.GaussianBlur(0.6))


def stressed_field(w: int = 640, h: int = 480) -> Image.Image:
    img = _noise_background(w, h, (120, 128, 58), 20)
    d = ImageDraw.Draw(img)
    for i in range(0, w, 40):
        d.rectangle([i, 0, i + 18, h], fill=(150, 140, 70))
    for _ in range(30):
        x, y = random.randrange(w), random.randrange(h)
        d.ellipse([x, y, x + 60, y + 40], fill=(168, 152, 84))
    return img.filter(ImageFilter.GaussianBlur(1.0))


def smoke(w: int = 640, h: int = 480) -> Image.Image:
    img = forest(w, h)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([220, 90, 420, 300], fill=(190, 190, 190, 170))
    d.ellipse([170, 140, 320, 320], fill=(175, 175, 175, 140))
    layer = layer.filter(ImageFilter.GaussianBlur(22))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def fire(w: int = 640, h: int = 480) -> Image.Image:
    img = forest(w, h)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([260, 230, 360, 330], fill=(255, 120, 20, 255))
    d.ellipse([285, 255, 335, 305], fill=(255, 220, 80, 255))
    d.ellipse([240, 200, 300, 260], fill=(255, 90, 10, 190))
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fixtures = {
        "forest_healthy.jpg": forest(),
        "field_stressed.jpg": stressed_field(),
        "forest_smoke_synthetic.jpg": smoke(),
        "forest_fire_synthetic.jpg": fire(),
    }
    for name, img in fixtures.items():
        path = OUT / name
        img.save(path, quality=92)
        print("wrote", path)


if __name__ == "__main__":
    main()
