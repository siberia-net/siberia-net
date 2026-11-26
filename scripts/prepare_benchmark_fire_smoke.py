"""Подготовить 4-class smoke benchmark из D-Fire test (CC0).

Классы D-Fire: 0=smoke, 1=fire. На уровне изображения:
0 none, 1 fire-only, 2 smoke-only, 3 fire+smoke.

Используется официальный test-сплит (шард test-00002 parquet). Это smoke
benchmark: модели могли обучаться на train-сплите, поэтому возможна утечка.

Usage:
  python scripts/prepare_benchmark_fire_smoke.py --per-class 20
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PARQUET = ROOT / "data" / "benchmark" / "dfire" / "test-00002.parquet"
URL = "https://huggingface.co/datasets/badsaarow/d-fire/resolve/main/data/test-00002-of-00003.parquet"
OUT_DIR = ROOT / "data" / "benchmark" / "dfire_4class"
MANIFEST = ROOT / "benchmarks" / "manifest_dfire_4class.json"
LABELS = ["none", "fire", "smoke", "fire_and_smoke"]


def _label_from_annotations(text: str) -> int:
    classes = set()
    boxes = []
    for line in (text or "").strip().splitlines():
        parts = line.split()
        if len(parts) == 5:
            c = int(parts[0])
            classes.add(c)
            boxes.append([c] + [float(x) for x in parts[1:]])
    has_fire = 1 in classes
    has_smoke = 0 in classes
    if has_fire and has_smoke:
        label = 3
    elif has_fire:
        label = 1
    elif has_smoke:
        label = 2
    else:
        label = 0
    return label, boxes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=20)
    args = ap.parse_args()
    if not PARQUET.exists():
        PARQUET.parent.mkdir(parents=True, exist_ok=True)
        import requests

        print(f"downloading {URL}")
        r = requests.get(URL, timeout=600)
        r.raise_for_status()
        PARQUET.write_bytes(r.content)

    df = pd.read_parquet(PARQUET)
    buckets: dict[int, list] = defaultdict(list)
    for row in df.itertuples(index=False):
        label, boxes = _label_from_annotations(row.label)
        buckets[label].append((row.filename, row.image, boxes, row.label))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    counts = {}
    for label in range(4):
        chosen = buckets[label][: args.per_class]
        counts[LABELS[label]] = len(chosen)
        for filename, image, boxes, raw_label in chosen:
            data = image["bytes"] if isinstance(image, dict) else image
            img = Image.open(io.BytesIO(data)).convert("RGB")
            target = OUT_DIR / f"{label}_{Path(filename).stem}.jpg"
            img.save(target, quality=92)
            payload = target.read_bytes()
            items.append(
                {
                    "file": str(target.relative_to(ROOT)).replace("\\", "/"),
                    "filename": filename,
                    "label": label,
                    "label_name": LABELS[label],
                    "boxes": boxes,
                    "sha256": hashlib.sha256(payload).hexdigest(),
                    "width": img.width,
                    "height": img.height,
                    "raw_annotations": raw_label,
                }
            )
        print(f"{LABELS[label]}: {len(chosen)}")

    manifest = {
        "name": "dfire-test-4class-smoke",
        "source": "https://huggingface.co/datasets/badsaarow/d-fire (mirror of D-Fire)",
        "upstream": "https://github.com/gaia-solutions-on-demand/DFireDataset",
        "license": "CC0-1.0 (upstream D-Fire); HF mirror does not declare a license",
        "split": "test (official D-Fire test split, shard test-00002)",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "labels": LABELS,
        "counts": counts,
        "caveats": [
            "Smoke benchmark, не промышленная валидация.",
            "Модели могли обучаться на train-сплите D-Fire → возможна утечка.",
            "Класс both означает наличие аннотаций fire и smoke на одном изображении.",
            "Изображения не коммитятся; sha256 зафиксированы в манифесте.",
        ],
        "items": items,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest: {MANIFEST} items={len(items)} counts={counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
