"""Аудит D-Fire shards: классы, источники, дубликаты, near-duplicates, утечки.

Shards: test-00000, test-00001, test-00002 (HF mirror badsaarow/d-fire).
Метрики: точные дубликаты по sha256, near-duplicates по dHash (Hamming ≤ 5),
пересечения между шардами, распределение классов и источников по префиксу имени.

Usage:
  python scripts/audit_dfire.py
"""

from __future__ import annotations

import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHARDS = {
    "test-00000": ROOT / "data" / "benchmark" / "dfire" / "test-00000.parquet",
    "test-00001": ROOT / "data" / "benchmark" / "dfire" / "test-00001.parquet",
    "test-00002": ROOT / "data" / "benchmark" / "dfire" / "test-00002.parquet",
}
OUT = ROOT / "benchmarks" / "results" / "dfire-audit.json"
LABELS = ["none", "fire", "smoke", "fire_and_smoke"]


def class4(text: str) -> int:
    cs = set(int(line.split()[0]) for line in (text or "").strip().splitlines() if line.strip())
    fire, smoke = 1 in cs, 0 in cs
    return (fire and smoke) * 3 + (not fire and smoke) * 2 + (fire and not smoke) * 1


def dhash(img: Image.Image, size: int = 8) -> int:
    gray = img.convert("L").resize((size + 1, size), Image.Resampling.BILINEAR)
    a = np.asarray(gray, dtype=np.int16)
    diff = a[:, 1:] > a[:, :-1]
    bits = 0
    for v in diff.flatten():
        bits = (bits << 1) | int(v)
    return bits


def source_prefix(filename: str) -> str:
    name = Path(filename).name
    for prefix in ("WEB", "PublicDataset", "AoF", "CCTV", "VisDrone", "fire_image"):
        if name.startswith(prefix):
            return prefix
    return name.split("_")[0][:12] or "other"


def main() -> int:
    records = []
    for shard, path in SHARDS.items():
        if not path.exists():
            print(f"missing {shard}")
            continue
        df = pd.read_parquet(path)
        for row in df.itertuples(index=False):
            data = row.image["bytes"] if isinstance(row.image, dict) else row.image
            sha = hashlib.sha256(data).hexdigest()
            img = Image.open(io.BytesIO(data)).convert("RGB")
            records.append(
                {
                    "shard": shard,
                    "filename": row.filename,
                    "sha256": sha,
                    "dhash": dhash(img),
                    "class4": class4(row.label),
                    "source": source_prefix(row.filename),
                    "width": img.width,
                    "height": img.height,
                }
            )
        print(shard, len(df), flush=True)

    by_sha = defaultdict(list)
    for r in records:
        by_sha[r["sha256"]].append(r)
    exact_dups = [v for v in by_sha.values() if len(v) > 1]

    # near-duplicates: bucket by shard for manageable O(n^2) within shard
    near = []
    by_shard = defaultdict(list)
    for r in records:
        by_shard[r["shard"]].append(r)
    for shard, group in by_shard.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                if bin(group[i]["dhash"] ^ group[j]["dhash"]).count("1") <= 5:
                    near.append([group[i]["filename"], group[j]["filename"], shard])
    cross_shard_sha = []
    shard_sets = {s: {r["sha256"] for r in g} for s, g in by_shard.items()}
    names = list(shard_sets)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            common = shard_sets[a] & shard_sets[b]
            if common:
                cross_shard_sha.append({"a": a, "b": b, "count": len(common)})

    # межшардовые near-duplicates (важно для утечки train/test)
    cross_near = []
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            if a["shard"] == b["shard"]:
                continue
            if bin(a["dhash"] ^ b["dhash"]).count("1") <= 5:
                cross_near.append(
                    [a["shard"], a["filename"], b["shard"], b["filename"]]
                )
    cross_near_by_pair = Counter((x[0], x[2]) for x in cross_near)

    report = {
        "shards": {
            s: {
                "images": len(g),
                "classes": dict(Counter(LABELS[r["class4"]] for r in g)),
                "sources": dict(Counter(r["source"] for r in g).most_common(10)),
                "unique_sha": len({r["sha256"] for r in g}),
            }
            for s, g in by_shard.items()
        },
        "total_images": len(records),
        "exact_duplicate_groups": len(exact_dups),
        "exact_duplicate_images": sum(len(v) for v in exact_dups),
        "cross_shard_exact_overlap": cross_shard_sha,
        "near_duplicate_pairs_within_shard": len(near),
        "near_duplicate_examples": near[:10],
        "cross_shard_near_duplicate_pairs": len(cross_near),
        "cross_shard_near_by_pair": {
            f"{a}->{b}": n for (a, b), n in cross_near_by_pair.items()
        },
        "cross_shard_near_examples": cross_near[:10],
        "caveats": [
            "dHash near-duplicates: Hamming ≤ 5, только внутри шарда",
            "shards не являются автоматически независимыми: проверять cross-shard overlap",
            "источник по префиксу имени — эвристика, не официальная метка",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
