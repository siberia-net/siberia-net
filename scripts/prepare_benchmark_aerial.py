"""Подготовить доменный smoke-benchmark на аэроснимках (Apache-2.0).

Fire: validation-сплит sanjeevafk/vanrakshak-forest-aerial-thermal (GT category 3).
No-fire: train-сплит того же датасета, снимки без категории fire (VisDrone-сцены).

Это второй, доменно-релевантный smoke benchmark; он не заменяет независимую
промышленную валидацию. Изображения не коммитятся.

Usage:
  python scripts/prepare_benchmark_aerial.py --per-class 30
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "benchmark" / "aerial"
MANIFEST = ROOT / "benchmarks" / "manifest_vanrakshak_aerial_smoke.json"
DATASET = "sanjeevafk%2Fvanrakshak-forest-aerial-thermal"
API = "https://datasets-server.huggingface.co/rows?dataset=" + DATASET + "&config=default"
HEADERS = {"User-Agent": "Mozilla/5.0 siberia-net-benchmark/1.0"}
TIMEOUT = 15


def _rows(split: str, offset: int, length: int = 100) -> list[dict]:
    r = requests.get(
        f"{API}&split={split}&offset={offset}&length={length}", timeout=45, headers=HEADERS
    )
    r.raise_for_status()
    return r.json().get("rows", [])


def _download(row_idx: int, item: dict) -> dict | None:
    target = OUT_DIR / f"aerial_{row_idx:04d}.jpg"
    if target.exists():
        try:
            data = target.read_bytes()
            Image.open(io.BytesIO(data)).verify()
            return {"path": target, "data": data}
        except Exception:
            target.unlink(missing_ok=True)
    try:
        r = requests.get(item["src"], timeout=TIMEOUT, headers=HEADERS, allow_redirects=True)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=92)
        data = buffer.getvalue()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return {"path": target, "data": data}
    except Exception:
        return None


def _collect_fire(limit: int) -> list[dict]:
    out = []
    offset = 0
    while len(out) < limit and offset < 1000:
        for row in _rows("validation", offset):
            cats = row["row"]["objects"]["category"]
            if 3 in cats:
                out.append({"row_idx": row["row_idx"], "split": "validation", "image": row["row"]["image"], "image_id": row["row"]["image_id"]})
                if len(out) >= limit:
                    break
        offset += 100
    return out


def _collect_negative(limit: int) -> list[dict]:
    out = []
    offset = 1500
    while len(out) < limit and offset < 8000:
        rows = _rows("train", offset)
        if not rows:
            break
        for row in rows:
            cats = row["row"]["objects"]["category"]
            if 3 not in cats:
                out.append({"row_idx": row["row_idx"], "split": "train", "image": row["row"]["image"], "image_id": row["row"]["image_id"]})
                if len(out) >= limit:
                    break
        offset += 100
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=30)
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fire = _collect_fire(args.per_class)
    nofire = _collect_negative(args.per_class)
    print(f"candidates: fire={len(fire)} nofire={len(nofire)}", flush=True)

    jobs = [(1, x) for x in fire] + [(0, x) for x in nofire]
    items = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futures = {ex.submit(_download, row["row_idx"], row["image"]): (label, row) for label, row in jobs}
        for fut in as_completed(futures):
            label, row = futures[fut]
            result = fut.result()
            if result is None:
                continue
            data = result["data"]
            with Image.open(io.BytesIO(data)) as img:
                width, height = img.size
            items.append(
                {
                    "row_idx": row["row_idx"],
                    "split": row["split"],
                    "image_id": row["image_id"],
                    "label": label,
                    "file": str(result["path"].relative_to(ROOT)).replace("\\", "/"),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "width": width,
                    "height": height,
                }
            )
    items.sort(key=lambda x: (x["label"], x["split"], x["row_idx"]))
    counts = {"no_fire": sum(1 for x in items if x["label"] == 0), "fire": sum(1 for x in items if x["label"] == 1)}
    manifest = {
        "name": "vanrakshak-aerial-smoke",
        "source": "https://huggingface.co/datasets/sanjeevafk/vanrakshak-forest-aerial-thermal",
        "license": "Apache-2.0 (dataset card; negatives include VisDrone scenes)",
        "split": "validation fire + train no-fire",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "selection": "fire: validation GT category 3; no-fire: train images without category 3",
        "per_class": args.per_class,
        "counts": counts,
        "caveats": [
            "Smoke benchmark, не промышленная валидация.",
            "Положительные кадры — аэроснимки с GT fire; отрицательные — сцены VisDrone без fire.",
            "Датасет Apache-2.0 по карточке, но происхождение части изображений (VisDrone) имеет отдельные условия.",
            "Бинарная метка не разделяет огонь/дым и не даёт локализации.",
        ],
        "items": items,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest: {MANIFEST} items={len(items)} counts={counts}", flush=True)
    return 0 if min(counts.values()) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
