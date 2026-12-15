"""Build the reproducible group-disjoint PlantDoc research benchmark.

The original PlantDoc train/test folders contain exact and near-duplicate
images, including copies with conflicting class labels. This script:

1. reads the checksum manifest of the original dataset;
2. computes a deterministic 64-bit dHash for every image;
3. links images with equal SHA-256 or dHash Hamming distance <= 8 into
   connected components (groups);
4. excludes label-conflict groups (same/near image with different labels) and
   classes with fewer than 5 remaining images;
5. assigns whole groups to train/val/test stratified by class with a fixed
   seed (test 20%, val 15%, train the rest);
6. writes a compact manifest with per-file split, group id, hashes and audit
   statistics. Images stay local and are never copied into Git.

Run:
    python ml/training/prepare_plantdoc_clean.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.core import datasets  # noqa: E402

SOURCE_MANIFEST = ROOT / "ml" / "datasets" / "plantdoc.json"
DATA_ROOT = ROOT / "data" / "agro" / "plantdoc" / "PlantDoc-Dataset-master"
OUT = ROOT / "ml" / "datasets" / "plantdoc-clean.json"


def build_clean_manifest(
    *,
    root: Path,
    source_manifest: Path = SOURCE_MANIFEST,
    threshold: int = datasets.DEFAULT_HAMMING_THRESHOLD,
    seed: int = 42,
    test_share: float = 0.20,
    val_share: float = 0.15,
    min_class_images: int = 5,
) -> dict[str, Any]:
    root = root.resolve()
    source = json.loads(source_manifest.read_text(encoding="utf-8"))
    source_files = source.get("files")
    if not isinstance(source_files, list) or not source_files:
        raise SystemExit("Исходный манифест должен содержать files (--include-files).")
    files: list[dict[str, Any]] = []
    for item in source_files:
        relative = str(item["path"])
        path = (root / relative).resolve()
        if not path.is_file():
            raise SystemExit(f"Нет файла из манифеста: {relative}")
        files.append(
            {
                "path": relative,
                "split": str(item["split"]),
                "class": str(item["class"]),
                "sha256": str(item["sha256"]),
                "bytes": int(item.get("bytes") or path.stat().st_size),
                "dhash": datasets.image_dhash(path),
            }
        )
    audit = datasets.duplicate_audit(files, threshold=threshold)
    split = datasets.build_group_disjoint_split(
        files,
        threshold=threshold,
        seed=seed,
        test_share=test_share,
        val_share=val_share,
        min_class_images=min_class_images,
    )
    assignments = split["assignments"]
    group_by_index: dict[int, str] = {}
    source_splits_by_index: dict[int, list[str]] = {}
    components = datasets.perceptual_groups(files, threshold=threshold)
    for group_number, members in enumerate(components, start=1):
        if members[0] not in assignments:
            continue
        gid = f"g{group_number:04d}"
        source_splits = sorted({str(files[i].get("split")) for i in members})
        for index in members:
            group_by_index[index] = gid
            source_splits_by_index[index] = source_splits

    output_files: list[dict[str, Any]] = []
    split_counts: Counter[str] = Counter()
    class_by_split: dict[str, Counter[str]] = defaultdict(Counter)
    class_counts: Counter[str] = Counter()
    for index in sorted(assignments):
        item = files[index]
        assigned = assignments[index]
        entry = {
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
        output_files.append(entry)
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
        "name": "plantdoc-clean",
        "source": source.get("source", "pratikkayal/PlantDoc-Dataset"),
        "license": source.get("license", "CC-BY-4.0"),
        "version": f"clean-groups-dhash{threshold}-{datetime.now(UTC).date().isoformat()}",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "note": (
            "Group-disjoint field benchmark derived from PlantDoc. Duplicate groups "
            f"(exact SHA-256 or dHash Hamming <= {threshold}) are kept within one split; "
            "label-conflict groups and rare classes are excluded. Derived split is not "
            "the official PlantDoc split and must not be compared to it as if it were the same test set."
        ),
        "layout": "split_list",
        "images": len(output_files),
        "splits": {name: int(split_counts[name]) for name in ("train", "val", "test")},
        "classes": classes,
        "class_counts": {name: int(class_counts[name]) for name in classes},
        "class_by_split": grouped,
        "imbalance": {
            "max_to_min_ratio": round(max(totals) / min(totals), 2) if totals and min(totals) > 0 else None,
            "smallest_class": min(class_counts, key=class_counts.get) if class_counts else None,
            "largest_class": max(class_counts, key=class_counts.get) if class_counts else None,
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
            "Сплиты получены групповым стратифицированным разбиением; исходные папки train/test не используются.",
            f"Исключено групп с конфликтом меток: {summary['label_conflict_groups']} ({summary['label_conflict_images']} фото).",
            f"Исключено изображений редких классов: {summary['rare_class_images']} ({', '.join(summary['rare_classes'])}).",
        ],
        "audit": {
            "protocol": "sha256 + deterministic PIL 64-bit dHash (9x8 LANCZOS); connected components at Hamming <= threshold",
            "source_manifest": f"{source.get('name')}@{source.get('version')}",
            "source_content_digest": source.get("content_digest"),
            "hamming_threshold": threshold,
            "seed": seed,
            "test_share_target": test_share,
            "val_share_target": val_share,
            "min_class_images": min_class_images,
            "deduplication": audit,
            "summary": summary,
            "group_sizes_included": dict(
                sorted(Counter(Counter(item["group"] for item in output_files).values()).items())
            ),
            "original_split_vs_clean": {
                "excluded_conflict_and_rare": len(files) - len(output_files),
                "source_split_counts_total": dict(sorted(Counter(item["split"] for item in files).items())),
            },
        },
    }
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare group-disjoint PlantDoc clean manifest")
    parser.add_argument("--root", type=Path, default=DATA_ROOT)
    parser.add_argument("--source-manifest", type=Path, default=SOURCE_MANIFEST)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--threshold", type=int, default=datasets.DEFAULT_HAMMING_THRESHOLD)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-share", type=float, default=0.20)
    parser.add_argument("--val-share", type=float, default=0.15)
    args = parser.parse_args()
    manifest = build_clean_manifest(
        root=args.root,
        source_manifest=args.source_manifest,
        threshold=args.threshold,
        seed=args.seed,
        test_share=args.test_share,
        val_share=args.val_share,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    audit = manifest["audit"]["deduplication"]
    print(
        f"plantdoc-clean: images={manifest['images']} splits={manifest['splits']} "
        f"classes={len(manifest['classes'])} groups={audit['groups_total']} "
        f"multi={audit['multi_image_groups']} conflicts={audit['label_conflict_groups']} "
        f"digest={manifest['content_digest'][:16]}"
    )
    print(f"written {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
