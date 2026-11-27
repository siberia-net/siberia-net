"""Подготовка D-Fire (CC0) к обучению детектора огня/дыма.

Источники:
- parquet-шарды HF-зеркала `badsaarow/d-fire` (test-00000/00001/00002);
- полный train-сплит того же зеркала (`train/images`, `train/labels`),
  если он скачан через `--download-train`.

Классы D-Fire: 0 = smoke, 1 = fire.

Сплиты фиксированы по источникам:
- train: официальный train (AoF + WEB), 88%;
- val: официальный train, детерминированные 12%;
- test_mixed: test-00001 без near-duplicates с train;
- test_public: только PublicDataset из test-00001 (held-out источник).

Запуск:
    python scripts/prepare_dfire_det.py --download --download-train
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import shutil
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "benchmark" / "dfire"
TRAIN_DIR = ROOT / "data" / "dfire_train" / "train"
OUT = ROOT / "data" / "dfire_det"
MANIFEST = ROOT / "benchmarks" / "manifest_dfire_det.json"

SHARDS = {
    "train_aof": "test-00000.parquet",
    "train_web": "test-00002.parquet",
    "holdout": "test-00001.parquet",
}
HF_BASE = "https://huggingface.co/datasets/badsaarow/d-fire/resolve/main/data"
HF_REPO = "badsaarow/d-fire"
TRAIN_SHARDS = [f"train-{i:05d}.parquet" for i in range(9)]
CLASSES = ("smoke", "fire")
HASH_SIDE = 8


def download_shards() -> None:
    import urllib.request

    SRC.mkdir(parents=True, exist_ok=True)
    for name in SHARDS.values():
        target = SRC / name
        if target.exists() and target.stat().st_size > 1_000_000:
            print(f"already present: {target}")
            continue
        shard = name.replace("test-", "").replace(".parquet", "")
        url = f"{HF_BASE}/test-{shard}-of-00003.parquet"
        print(f"downloading {url}")
        tmp = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as fh:
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                fh.write(block)
        tmp.replace(target)
        print(f"saved {target} ({target.stat().st_size / 1_048_576:.1f} MB)")


def download_train() -> None:
    from huggingface_hub import snapshot_download

    path = snapshot_download(
        HF_REPO,
        repo_type="dataset",
        allow_patterns=["train/images/*", "train/labels/*"],
        local_dir=str(ROOT / "data" / "dfire_train"),
        max_workers=16,
    )
    print("train split:", path)


def dhash(img: Image.Image) -> int:
    small = img.convert("L").resize((HASH_SIDE + 1, HASH_SIDE), Image.Resampling.BILINEAR)
    px = np.asarray(small, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return value


def parse_label(text: str) -> list[tuple[int, float, float, float, float]]:
    boxes = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        cls = int(parts[0])
        if cls not in (0, 1):
            continue
        boxes.append((cls, *(float(v) for v in parts[1:])))
    return boxes


def load_shard(path: Path) -> list[dict]:
    table = pq.read_table(path, columns=["image", "label", "filename"])
    rows = []
    for image, label, filename in zip(
        table.column("image").to_pylist(),
        table.column("label").to_pylist(),
        table.column("filename").to_pylist(),
    ):
        data = image["bytes"]
        rows.append(
            {
                "filename": filename,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": data,
                "boxes": parse_label(label),
            }
        )
    return rows


def load_train_dir() -> list[dict]:
    image_dir = TRAIN_DIR / "images"
    label_dir = TRAIN_DIR / "labels"
    if not image_dir.exists():
        return []
    rows = []
    for path in sorted(image_dir.glob("*.jpg")):
        label_path = label_dir / f"{path.stem}.txt"
        text = label_path.read_text(encoding="utf-8") if label_path.exists() else ""
        rows.append(
            {
                "filename": path.name,
                "path": path,
                "boxes": parse_label(text),
            }
        )
    return rows


def row_image(row: dict) -> Image.Image:
    if "bytes" in row:
        return Image.open(io.BytesIO(row["bytes"]))
    return Image.open(row["path"])


def row_sha(row: dict) -> str:
    if "sha256" in row:
        return row["sha256"]
    digest = hashlib.sha256()
    with row["path"].open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def emit(row: dict, split: str, stem: str) -> None:
    image_path = OUT / "images" / split / f"{stem}.jpg"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    if "path" in row:
        if image_path.exists():
            image_path.unlink()
        try:
            os.link(row["path"], image_path)
        except OSError:
            shutil.copy2(row["path"], image_path)
    else:
        image = Image.open(io.BytesIO(row["bytes"])).convert("RGB")
        image.save(image_path, quality=92)
    lines = [f"{cls} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}" for cls, cx, cy, w, h in row["boxes"]]
    label_path = OUT / "labels" / split / f"{stem}.txt"
    label_path.parent.mkdir(parents=True, exist_ok=True)
    label_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="перезаписать готовый набор")
    parser.add_argument("--download", action="store_true", help="скачать parquet-шарды test")
    parser.add_argument("--download-train", action="store_true", help="скачать полный train D-Fire")
    args = parser.parse_args()

    if args.download:
        download_shards()
    if args.download_train:
        download_train()

    manifest_exists = MANIFEST.exists() and (OUT / "images").exists()
    if manifest_exists and not args.force:
        print(f"Набор уже готов: {MANIFEST}. Используйте --force для пересборки.")
        return

    shards = {name: load_shard(SRC / file) for name, file in SHARDS.items()}
    for name, rows in shards.items():
        print(f"{name}: {len(rows)} изображений")

    train_paths = [SRC / name for name in TRAIN_SHARDS]
    if all(p.exists() for p in train_paths):
        train_rows = []
        for path in train_paths:
            train_rows.extend(load_shard(path))
        source_note = "official train split (parquet, AoF + WEB)"
    elif load_train_dir():
        train_rows = load_train_dir()
        source_note = "official train split (image folders)"
    else:
        train_rows = shards["train_aof"] + shards["train_web"]
        source_note = "test-00000 + test-00002 (fallback: train split не скачан)"
    for row in train_rows:
        digest = hashlib.sha256(row["filename"].encode()).hexdigest()
        row["split"] = "val" if int(digest[:8], 16) % 100 < 12 else "train"
    print(f"train source: {source_note}, всего {len(train_rows)}")

    train_dhash: list[int] = []
    train_sha: set[str] = set()
    for row in train_rows:
        train_sha.add(row_sha(row))
        train_dhash.append(dhash(row_image(row)))
    arr = np.frombuffer(np.uint64(train_dhash).tobytes(), dtype=np.uint64)

    def leakage(row: dict) -> str | None:
        if row_sha(row) in train_sha:
            return "exact"
        h = dhash(row_image(row))
        diff = np.bitwise_xor(arr, np.uint64(h))
        counts = np.unpackbits(diff.view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)
        return "near" if counts.min() <= 5 else None

    kept_holdout, dropped = [], Counter()
    for row in shards["holdout"]:
        reason = leakage(row)
        if reason:
            dropped[reason] += 1
            continue
        kept_holdout.append(row)

    splits = {
        "train": [r for r in train_rows if r["split"] == "train"],
        "val": [r for r in train_rows if r["split"] == "val"],
        "test_mixed": kept_holdout,
        "test_public": [r for r in kept_holdout if r["filename"].startswith("PublicDataset")],
    }

    stats = {}
    for split, rows in splits.items():
        box_counts = Counter()
        for row in rows:
            for cls, *_ in row["boxes"]:
                box_counts[CLASSES[cls]] += 1
        for sub in ("images", "labels"):
            target = OUT / sub / split
            if target.exists():
                for old in list(target.glob("*.jpg")) + list(target.glob("*.txt")):
                    old.unlink()
        for row in rows:
            stem = Path(row["filename"]).stem
            stem = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in stem)
            emit(row, split, stem)
        stats[split] = {
            "images": len(rows),
            "with_boxes": sum(1 for r in rows if r["boxes"]),
            "boxes": dict(box_counts),
        }

    manifest = {
        "name": "dfire-detector-2class",
        "source": f"https://huggingface.co/datasets/{HF_REPO}",
        "upstream": "https://github.com/gaia-solutions-on-demand/DFireDataset",
        "license": "CC0-1.0 (upstream D-Fire)",
        "classes": list(CLASSES),
        "label_format": "YOLO class cx cy w h, class 0=smoke, 1=fire",
        "splits": {
            "train": source_note + ", 88%",
            "val": "те же источники, детерминированные 12%",
            "test_mixed": "test-00001 без near-duplicates с train",
            "test_public": "только PublicDataset из test-00001 (held-out источник)",
        },
        "dedup": {
            "method": "SHA-256 + dHash 64-bit, Hamming <= 5",
            "dropped_from_holdout": dict(dropped),
            "kept": len(kept_holdout),
        },
        "stats": stats,
        "prepared_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(timespec="seconds"),
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json_dumps(manifest), encoding="utf-8")
    print(stats)
    print("near/exact удалено из holdout:", dict(dropped))


def json_dumps(data) -> str:
    import json

    return json.dumps(data, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
