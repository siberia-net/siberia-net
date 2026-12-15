"""Build the reproducible group-disjoint PlantVillage research benchmark.

PlantVillage (CC-BY-SA-3.0) is a laboratory dataset.  The historical split
contained duplicate images across train and test.  This script applies the
same protocol as the clean PlantDoc benchmark:

1. reads the canonical color split file list (all 54 305 images);
2. computes SHA-256 and deterministic 64-bit dHash for every image (parallel);
3. links exact and near duplicates (dHash Hamming <= 8) into groups;
4. excludes label-conflict groups and rare classes;
5. assigns whole groups to train/val/test stratified by class (seed 42);
6. writes a compact manifest with per-file split, group id and hashes.

Images stay local and are never copied into Git.

Run:
    python ml/training/prepare_plantvillage_clean.py
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.core import datasets  # noqa: E402

DATA_ROOT = ROOT / "data" / "agro" / "plantvillage"
OUT = ROOT / "ml" / "datasets" / "plantvillage-clean.json"
SPLIT_FILES = {
    "train": DATA_ROOT / "splits" / "color_train.txt",
    "test": DATA_ROOT / "splits" / "color_test.txt",
}


def _read_entries() -> list[tuple[str, str, str]]:
    entries: list[tuple[str, str, str]] = []
    for split, path in SPLIT_FILES.items():
        for line in path.read_text(encoding="utf-8").splitlines():
            relative = line.strip().replace("\\", "/")
            if not relative:
                continue
            source = DATA_ROOT / relative
            if not source.is_file():
                raise SystemExit(f"Нет файла из списка сплитов: {relative}")
            class_name = Path(relative).parent.name
            entries.append((relative, split, class_name))
    return entries


def _work(item: tuple[str, str, str, str]) -> dict[str, Any]:
    root, relative, split, class_name = item
    path = Path(root) / relative
    stat = path.stat()
    return {
        "path": relative,
        "split": split,
        "class": class_name,
        "sha256": datasets._sha256_file(path),
        "bytes": stat.st_size,
        "dhash": datasets.image_dhash(path),
    }


def build_clean_manifest(
    *,
    root: Path = DATA_ROOT,
    out: Path = OUT,
    threshold: int = datasets.DEFAULT_HAMMING_THRESHOLD,
    seed: int = 42,
    test_share: float = 0.20,
    val_share: float = 0.15,
    min_class_images: int = 5,
    workers: int | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    entries = _read_entries()
    items = [(str(root), relative, split, class_name) for relative, split, class_name in entries]
    worker_count = workers or max(1, min(8, (os.cpu_count() or 4)))
    print(f"plantvillage: {len(items)} images, hashing with {worker_count} workers...", flush=True)
    if worker_count > 1:
        with concurrent.futures.ProcessPoolExecutor(max_workers=worker_count) as pool:
            files = list(pool.map(_work, items, chunksize=250))
    else:
        files = [_work(item) for item in items]

    print("grouping duplicates...", flush=True)
    audit = datasets.duplicate_audit(files, threshold=threshold, include_sensitivity=False)
    split = datasets.build_group_disjoint_split(
        files,
        threshold=threshold,
        seed=seed,
        test_share=test_share,
        val_share=val_share,
        min_class_images=min_class_images,
    )
    assignments = split["assignments"]
    components = datasets.perceptual_groups(files, threshold=threshold)
    group_by_index: dict[int, str] = {}
    source_splits_by_index: dict[int, list[str]] = {}
    for group_number, members in enumerate(components, start=1):
        if members[0] not in assignments:
            continue
        gid = f"g{group_number:05d}"
        source_splits = sorted({str(files[index].get("split")) for index in members})
        for index in members:
            group_by_index[index] = gid
            source_splits_by_index[index] = source_splits

    output_files: list[dict[str, Any]] = []
    split_counts: Counter[str] = Counter()
    class_counts: Counter[str] = Counter()
    class_by_split: dict[str, Counter[str]] = defaultdict(Counter)
    for index in sorted(assignments):
        item = files[index]
        assigned = assignments[index]
        output_files.append(
            {
                "path": item["path"],
                "class": item["class"],
                "split": assigned,
                "source_split": item["split"],
                "sha256": item["sha256"],
                "bytes": item["bytes"],
                "dhash": item["dhash"],
                "group": group_by_index[index],
                "source_group_splits": source_splits_by_index[index],
            }
        )
        split_counts[assigned] += 1
        class_counts[item["class"]] += 1
        class_by_split[assigned][item["class"]] += 1

    digest_lines = sorted(f"{item['path']}\t{item['sha256']}" for item in output_files)
    content_digest = hashlib.sha256("\n".join(digest_lines).encode("utf-8")).hexdigest()
    classes = sorted(class_counts)
    totals = [class_counts[name] for name in classes]
    exact_groups: Counter[str] = Counter(item["sha256"] for item in output_files)
    grouped = {
        name: {split_name: int(class_by_split[split_name][name]) for split_name in ("train", "val", "test")}
        for name in classes
    }
    summary = split["summary"]
    manifest: dict[str, Any] = {
        "schema": "kardon.dataset-manifest/1",
        "name": "plantvillage-clean",
        "source": "mohanty/PlantVillage",
        "license": "CC-BY-SA-3.0",
        "version": "clean-groups-dhash8-2026-12-15",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "note": (
            "Group-disjoint laboratory benchmark derived from PlantVillage color images. "
            "Duplicate groups (exact SHA-256 or dHash Hamming <= 8) stay within one split; "
            "label-conflict groups and rare classes are excluded. Laboratory conditions only; "
            "not a field benchmark."
        ),
        "layout": "split_list",
        "images": len(output_files),
        "splits": dict(sorted(split_counts.items())),
        "classes": classes,
        "class_counts": dict(sorted(class_counts.items())),
        "class_by_split": grouped,
        "imbalance": {
            "max_to_min_ratio": round(max(totals) / min(totals), 2) if totals and min(totals) else None,
            "smallest_class": min(class_counts, key=class_counts.get),
            "largest_class": max(class_counts, key=class_counts.get),
        },
        "content_digest": content_digest,
        "duplicates": {
            "exact_groups": sum(1 for count in exact_groups.values() if count > 1),
            "total_extra_copies": sum(count - 1 for count in exact_groups.values() if count > 1),
            "cross_split_leakage": {},
            "groups_preview": [],
        },
        "files": output_files,
        "files_included": True,
        "warnings": [
            "Манифест содержит метаданные и контрольные суммы; изображения не копируются в репозиторий.",
            "PlantVillage снят в лабораторных условиях; метрики не переносятся на полевые фотографии.",
        ],
        "audit": {
            "protocol": "sha256 + deterministic PIL 64-bit dHash (9x8 LANCZOS); connected components at Hamming <= threshold",
            "source_manifest": "plantvillage.json (canonical color train/test list)",
            "source_digest": "0299ceda7edb5edb7615040bb54f932c7d5d0ea38ff0d7ffaea614d036abe277",
            "deduplication": audit,
            "split": {
                key: value
                for key, value in summary.items()
                if key not in {"class_by_split"}
            },
            "source_split_counts": dict(sorted(Counter(item["split"] for item in files).items())),
            "excluded_count": len(split["excluded"]),
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(
        f"plantvillage-clean: {len(output_files)} images, splits={dict(split_counts)}, "
        f"classes={len(classes)}, conflict_groups={audit['label_conflict_groups']}, "
        f"multi_groups={audit['multi_image_groups']}, extra_copies={audit['extra_copies']}, "
        f"digest={content_digest[:16]} -> {out}",
        flush=True,
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build clean PlantVillage benchmark")
    parser.add_argument("--root", default=str(DATA_ROOT))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--workers", type=int, default=0)
    args = parser.parse_args()
    build_clean_manifest(root=Path(args.root), out=Path(args.out), workers=args.workers or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
