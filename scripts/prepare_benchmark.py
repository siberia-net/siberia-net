"""Подготовить smoke-benchmark из OpenFire validation (Apache-2.0).

Скачивает сбалансированную выборку (по умолчанию 40 fire / 40 no-fire)
параллельно, с коротким таймаутом; сохраняет изображения в data/benchmark
(вне Git) и манифест с row_idx, URL, меткой и sha256.

Это smoke benchmark, а не промышленная валидация.

Usage:
  python scripts/prepare_benchmark.py --per-class 40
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
OUT_DIR = ROOT / "data" / "benchmark" / "openfire"
MANIFEST = ROOT / "benchmarks" / "manifest_openfire_val_smoke.json"
API = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=pyronear%2Fopenfire&config=default&split=validation"
)
HEADERS = {"User-Agent": "Mozilla/5.0 siberia-net-benchmark/1.0"}
TIMEOUT = 8


def _fetch_all_rows() -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while offset < 792:
        r = requests.get(f"{API}&offset={offset}&length=100", timeout=30, headers=HEADERS)
        r.raise_for_status()
        batch = r.json().get("rows", [])
        if not batch:
            break
        rows.extend(batch)
        offset += len(batch)
    return rows


def _download(item: dict) -> dict | None:
    row_idx = item["row_idx"]
    target = OUT_DIR / f"val_{row_idx:04d}.jpg"
    if target.exists():
        try:
            data = target.read_bytes()
            Image.open(io.BytesIO(data)).verify()
            return {"path": target, "data": data}
        except Exception:
            target.unlink(missing_ok=True)
    try:
        r = requests.get(
            item["image_url"], timeout=TIMEOUT, headers=HEADERS, allow_redirects=True
        )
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=40)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.force and MANIFEST.exists():
        MANIFEST.unlink()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = _fetch_all_rows()
    print(f"rows fetched: {len(rows)}", flush=True)
    by_label = {0: [], 1: []}
    for row in rows:
        label = 1 if row["row"]["is_wildfire"] else 0
        by_label[label].append(row)

    selected: dict[int, list[dict]] = {0: [], 1: []}
    # раунды: берём следующую порцию каждого класса, пока не набрали
    for label in (0, 1):
        queue = list(by_label[label])
        while len(selected[label]) < args.per_class and queue:
            need = args.per_class - len(selected[label])
            batch, queue = queue[: max(need * 2, 10)], queue[max(need * 2, 10) :]
            with ThreadPoolExecutor(max_workers=8) as ex:
                futures = {ex.submit(_download, row): row for row in batch}
                for fut in as_completed(futures):
                    if len(selected[label]) >= args.per_class:
                        break
                    row = futures[fut]
                    result = fut.result()
                    if result is None:
                        continue
                    data = result["data"]
                    with Image.open(io.BytesIO(data)) as img:
                        width, height = img.size
                    selected[label].append(
                        {
                            "row_idx": row["row_idx"],
                            "label": label,
                            "url": row["row"]["image_url"],
                            "file": str(result["path"].relative_to(ROOT)).replace("\\", "/"),
                            "sha256": hashlib.sha256(data).hexdigest(),
                            "width": width,
                            "height": height,
                        }
                    )
            print(f"label={label} selected={len(selected[label])}", flush=True)

    items = sorted(selected[0] + selected[1], key=lambda x: (x["label"], x["row_idx"]))
    counts = {0: len(selected[0]), 1: len(selected[1])}
    manifest = {
        "name": "openfire-validation-smoke",
        "source": "https://huggingface.co/datasets/pyronear/openfire",
        "license": "Apache-2.0 (dataset card; images originate from web searches)",
        "split": "validation",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "selection": (
            "первые успешно скачанные изображения каждого класса в порядке row_idx; "
            "ровно по per_class на класс"
        ),
        "per_class": args.per_class,
        "counts": {"no_fire": counts[0], "fire": counts[1]},
        "caveats": [
            "Это smoke benchmark, не промышленная валидация.",
            "Модели PyroVision обучались на train-сплите OpenFire; validation мог использоваться при выборе модели.",
            "Изображения взяты из веб-поиска, исходные права неоднозначны; файлы не коммитятся.",
            "Бинарная метка wildfire не разделяет огонь и дым и не даёт локализации.",
        ],
        "items": items,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest: {MANIFEST} items={len(items)} counts={counts}", flush=True)
    return 0 if min(counts.values()) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
