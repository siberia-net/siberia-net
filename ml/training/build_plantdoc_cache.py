"""Build a small local training cache for fast PlantDoc experiments.

Decoding multi-megapixel field photos every epoch dominates CPU time on a
laptop GPU. This optional cache stores images with the long side <= 512 px as
JPEG quality 92 inside the data directory (never in Git). Final evaluation and
calibration always use the original full-resolution files via ONNX.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image


def build_cache(root: Path, manifest_path: Path, cache_root: Path, max_side: int = 512, workers: int = 8) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    paths = [str(item["path"]) for item in manifest["files"]]
    done = 0
    started = time.perf_counter()

    def convert(relative: str) -> bool:
        source = root / relative
        target = cache_root / Path(relative).with_suffix(".jpg")
        if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(source) as opened:
            if opened.format == "JPEG":
                opened.draft("RGB", (max_side, max_side))
            image = opened.convert("RGB")
        if max(image.size) > max_side:
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        image.save(target, "JPEG", quality=92, optimize=False)
        return True

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for changed in pool.map(convert, paths):
            done += int(changed)
    print(f"cache {cache_root}: {done}/{len(paths)} converted in {time.perf_counter() - started:.1f}s")
    return done


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data/agro/plantdoc/PlantDoc-Dataset-master"))
    parser.add_argument("--manifest", type=Path, default=Path("ml/datasets/plantdoc-clean.json"))
    parser.add_argument("--cache-root", type=Path, default=Path("data/agro/plantdoc/clean_cache"))
    parser.add_argument("--max-side", type=int, default=512)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    build_cache(args.root.resolve(), args.manifest.resolve(), args.cache_root.resolve(), args.max_side, args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
