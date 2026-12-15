"""Compact research dataset manifests and experiment provenance.

A manifest records source, license, version, class counts, split sizes,
per-file checksums (optional) and a deterministic content digest. It helps to:

- detect exact duplicates and train/test leakage before training;
- tie a model result to a dataset version and split;
- verify that local files still match the manifest.

Only metadata is stored in Git; images stay local and are never copied here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
SPLIT_NAMES = {"train", "val", "valid", "validation", "test"}
DEFAULT_HAMMING_THRESHOLD = 8


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _split_from_name(value: str) -> str:
    lowered = value.lower()
    if lowered in ("val", "valid", "validation"):
        return "val"
    return lowered


def _class_from_path(path: Path) -> str:
    return path.parent.name if path.parent.name else "unknown"


def build_manifest(
    *,
    name: str,
    root: str | Path,
    source: str,
    license_name: str,
    version: str = "",
    split_map: dict[str, str] | None = None,
    include_files: bool = False,
    note: str = "",
) -> dict[str, Any]:
    """Scan local images and build a compact manifest.

    For folder-based datasets (``train/<class>/*.jpg``) split and class are
    inferred from the path. For flat/custom layouts pass ``split_map`` with
    paths relative to ``root`` mapped to ``train`` / ``val`` / ``test``.
    """
    root = Path(root).resolve()
    if not root.exists():
        raise ValueError(f"Каталог датасета не найден: {root}")
    entries: list[tuple[str, Path, str, str, str]] = []
    if split_map is not None:
        for relative, split in sorted(split_map.items()):
            path = (root / relative).resolve()
            if root not in path.parents or not path.is_file():
                raise ValueError(f"Файл из списка сплитов не найден: {relative}")
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            parts = Path(relative).parts
            class_name = parts[-2] if len(parts) >= 2 else "unknown"
            entries.append((Path(relative).as_posix(), path, _split_from_name(split), class_name, relative))
    else:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            relative = path.relative_to(root)
            parts = relative.parts
            if len(parts) < 2:
                continue
            if parts[0].lower() in SPLIT_NAMES:
                split = _split_from_name(parts[0])
            else:
                split = "all"
            entries.append((relative.as_posix(), path, split, _class_from_path(path), relative.as_posix()))
    if not entries:
        raise ValueError("В каталоге не найдено изображений поддерживаемых форматов.")

    split_counts: Counter[str] = Counter()
    class_counts: dict[str, Counter[str]] = defaultdict(Counter)
    hash_groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
    digest_lines: list[str] = []
    files: list[dict[str, Any]] = []
    warnings: list[str] = []
    for rel, path, split, class_name, _source in entries:
        sha = _sha256_file(path)
        split_counts[split] += 1
        class_counts[class_name][split] += 1
        hash_groups[sha].append((rel, split))
        digest_lines.append(f"{rel}\t{sha}")
        if include_files:
            files.append({"path": rel, "split": split, "class": class_name, "sha256": sha, "bytes": path.stat().st_size})
    digest_lines.sort()
    content_digest = hashlib.sha256("\n".join(digest_lines).encode("utf-8")).hexdigest()

    duplicate_groups = [items for items in hash_groups.values() if len(items) > 1]
    leakage: Counter[tuple[str, str]] = Counter()
    for group in duplicate_groups:
        splits = sorted({split for _rel, split in group})
        if len(splits) > 1:
            for left_index, left in enumerate(splits):
                for right in splits[left_index + 1:]:
                    leakage[(left, right)] += 1
    duplicate_preview = [
        [{"path": rel, "split": split} for rel, split in group[:8]]
        for group in sorted(duplicate_groups, key=lambda g: -len(g))[:20]
    ]
    classes = sorted(class_counts)
    class_totals = {name: sum(counter.values()) for name, counter in sorted(class_counts.items())}
    totals = list(class_totals.values())
    warnings.append(
        "Манифест содержит метаданные и контрольные суммы; изображения не копируются в репозиторий."
    )
    if duplicate_groups:
        warnings.append(f"Найдено групп точных дубликатов: {len(duplicate_groups)}.")
    if leakage:
        warnings.append("Есть точные дубликаты между сплитами — проверьте утечку до обучения.")

    return {
        "schema": "kardon.dataset-manifest/1",
        "name": name,
        "source": source,
        "license": license_name,
        "version": version or datetime.now(UTC).date().isoformat(),
        "created_at": _now(),
        "note": note,
        "layout": "split_list" if split_map is not None else "folders",
        "images": len(entries),
        "splits": dict(sorted(split_counts.items())),
        "classes": classes,
        "class_counts": class_totals,
        "class_by_split": {
            class_name: dict(sorted(counter.items())) for class_name, counter in sorted(class_counts.items())
        },
        "imbalance": {
            "max_to_min_ratio": round(max(totals) / min(totals), 2) if totals and min(totals) > 0 else None,
            "smallest_class": min(class_totals, key=class_totals.get) if class_totals else None,
            "largest_class": max(class_totals, key=class_totals.get) if class_totals else None,
        },
        "content_digest": content_digest,
        "duplicates": {
            "exact_groups": len(duplicate_groups),
            "total_extra_copies": sum(len(group) - 1 for group in duplicate_groups),
            "cross_split_leakage": {f"{a}->{b}": count for (a, b), count in sorted(leakage.items())},
            "groups_preview": duplicate_preview,
        },
        "files": files if include_files else None,
        "files_included": include_files,
        "warnings": warnings,
    }


def save_manifest(manifest: dict[str, Any], folder: str | Path | None = None) -> Path:
    target_dir = Path(folder) if folder else ROOT / "ml" / "datasets"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in str(manifest["name"]))
    target = target_dir / f"{safe_name}.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def list_manifests(folder: str | Path | None = None) -> list[dict[str, Any]]:
    target_dir = Path(folder) if folder else ROOT / "ml" / "datasets"
    if not target_dir.exists():
        return []
    items = []
    for path in sorted(target_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if data.get("schema") == "kardon.dataset-manifest/1":
            items.append({**data, "manifest_file": str(path.name)})
    return items


def _split_map_from_manifest(manifest: dict[str, Any], root: Path) -> dict[str, str] | None:
    files = manifest.get("files")
    if not files:
        return None
    if files and isinstance(files, list):
        if all("path" in item for item in files):
            return {str(item["path"]): str(item["split"]) for item in files}
    return None


def verify_manifest(manifest: dict[str, Any], root: str | Path) -> dict[str, Any]:
    """Recompute digest and compare to manifest; full file hashing."""
    root = Path(root).resolve()
    split_map = _split_map_from_manifest(manifest, root)
    if split_map is None and manifest.get("layout") == "split_list":
        return {
            "ok": False,
            "reason": "Для сплитов из списка нужен --include-files, чтобы проверить контрольный дайджест.",
            "expected_digest": manifest.get("content_digest"),
            "actual_digest": "",
            "images_in_manifest": int(manifest.get("images") or 0),
            "images_found": 0,
            "missing": [],
            "missing_count": 0,
        }
    if split_map is not None:
        entries: list[tuple[str, Path]] = []
        for relative in split_map:
            path = (root / relative).resolve()
            entries.append((relative, path))
    else:
        entries = []
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                entries.append((path.relative_to(root).as_posix(), path))
    missing: list[str] = []
    lines: list[str] = []
    for relative, path in entries:
        if not path.is_file():
            missing.append(relative)
            continue
        lines.append(f"{relative}\t{_sha256_file(path)}")
    lines.sort()
    actual_digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    expected_digest = str(manifest.get("content_digest") or "")
    return {
        "ok": not missing and actual_digest == expected_digest and len(entries) == int(manifest.get("images") or 0),
        "expected_digest": expected_digest,
        "actual_digest": actual_digest,
        "images_in_manifest": int(manifest.get("images") or 0),
        "images_found": len(entries),
        "missing": missing[:20],
        "missing_count": len(missing),
    }


def image_dhash(path: str | Path) -> str:
    """Deterministic 64-bit difference hash (PIL LANCZOS 9x8, hex string).

    Independent of OS codecs and the optional native WIC helper, so a split
    produced on one machine can be re-derived byte-for-byte on another.
    """
    from PIL import Image

    from kardon.core.imaging import dhash

    with Image.open(path) as opened:
        return dhash(opened.convert("RGB"))


def _hamming_hex(left: str, right: str) -> int:
    try:
        return (int(left, 16) ^ int(right, 16)).bit_count()
    except (TypeError, ValueError):
        return 64


def perceptual_groups(
    files: list[dict[str, Any]],
    *,
    threshold: int = DEFAULT_HAMMING_THRESHOLD,
) -> list[list[int]]:
    """Group exact and near-duplicate images into connected components.

    Two items are linked when their SHA-256 is equal or their 64-bit dHash
    Hamming distance is <= ``threshold``. Groups are connected components, so
    transitivity never leaves a duplicate pair across two output groups.
    Returned groups are sorted by their smallest path for stable ids.
    """
    n = len(files)
    parent = list(range(n))

    def find(item: int) -> int:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    by_sha: dict[str, int] = {}
    hashes: list[int] = []
    for index, item in enumerate(files):
        sha = str(item.get("sha256") or "")
        if sha:
            if sha in by_sha:
                union(index, by_sha[sha])
            else:
                by_sha[sha] = index
        try:
            hashes.append(int(str(item.get("dhash") or ""), 16))
        except ValueError:
            hashes.append(-1)
    if n > 1200:
        # Vectorised candidate search for large datasets (e.g. PlantVillage
        # 54k images).  Exact SHA-256 links were already added above; here we
        # compare every pair once with unsigned 64-bit XOR + popcount.
        try:
            import numpy as np

            valid = [index for index, value in enumerate(hashes) if value >= 0]
            if valid:
                values = np.array([hashes[index] for index in valid], dtype=np.uint64)
                total = len(valid)
                chunk = 128
                for start in range(0, total, chunk):
                    end = min(start + chunk, total)
                    block = values[start:end, None] ^ values[None, start:]
                    close = np.bitwise_count(block) <= threshold
                    for row in range(end - start):
                        global_row = start + row
                        columns = np.flatnonzero(close[row, row + 1:]) + global_row + 1
                        if columns.size:
                            left_index = valid[global_row]
                            for column in columns.tolist():
                                union(left_index, valid[int(column)])
        except ImportError:
            for left in range(n):
                h_left = hashes[left]
                if h_left < 0:
                    continue
                for right in range(left + 1, n):
                    h_right = hashes[right]
                    if h_right >= 0 and (h_left ^ h_right).bit_count() <= threshold:
                        union(left, right)
    else:
        for left in range(n):
            h_left = hashes[left]
            if h_left < 0:
                continue
            for right in range(left + 1, n):
                h_right = hashes[right]
                if h_right >= 0 and (h_left ^ h_right).bit_count() <= threshold:
                    union(left, right)
    components: dict[int, list[int]] = defaultdict(list)
    for index in range(n):
        components[find(index)].append(index)
    groups = [sorted(members, key=lambda i: str(files[i].get("path") or "")) for members in components.values()]
    groups.sort(key=lambda members: str(files[members[0]].get("path") or ""))
    return groups


def duplicate_audit(
    files: list[dict[str, Any]],
    *,
    threshold: int = DEFAULT_HAMMING_THRESHOLD,
    thresholds: tuple[int, ...] = (0, 2, 4, 6, 8, 10, 12),
    include_sensitivity: bool = True,
) -> dict[str, Any]:
    """Summarise exact and perceptual duplicate groups and label conflicts."""
    groups = perceptual_groups(files, threshold=threshold)
    group_rows: list[dict[str, Any]] = []
    conflict_groups: list[dict[str, Any]] = []
    for group_id, members in enumerate(groups, start=1):
        classes = Counter(str(files[index].get("class") or "unknown") for index in members)
        label_conflict = len(classes) > 1
        row = {
            "id": f"g{group_id:04d}",
            "members": [
                {
                    "path": str(files[index].get("path")),
                    "class": str(files[index].get("class")),
                    "split": str(files[index].get("split")),
                }
                for index in members
            ],
            "size": len(members),
            "classes": dict(sorted(classes.items())),
            "label_conflict": label_conflict,
        }
        group_rows.append(row)
        if label_conflict:
            conflict_groups.append(row)
    sensitivity: dict[str, int] = {}
    if include_sensitivity:
        for value in thresholds:
            candidate = groups if value == threshold else perceptual_groups(files, threshold=value)
            sensitivity[str(value)] = sum(len(group) - 1 for group in candidate)
    else:
        sensitivity[str(threshold)] = sum(len(group) - 1 for group in groups)
    exact = sum(len(group) - 1 for group in groups if len({files[i].get("sha256") for i in group}) == 1)
    multi = [row for row in group_rows if row["size"] > 1]
    return {
        "threshold": threshold,
        "groups_total": len(group_rows),
        "multi_image_groups": len(multi),
        "extra_copies": sum(row["size"] - 1 for row in multi),
        "exact_extra_copies": exact,
        "label_conflict_groups": len(conflict_groups),
        "label_conflict_images": sum(row["size"] for row in conflict_groups),
        "label_conflict_examples": conflict_groups[:12],
        "extra_copies_by_threshold": sensitivity,
        "group_sizes": dict(sorted(Counter(row["size"] for row in group_rows).items())),
    }


def build_group_disjoint_split(
    files: list[dict[str, Any]],
    *,
    threshold: int = DEFAULT_HAMMING_THRESHOLD,
    seed: int = 42,
    test_share: float = 0.20,
    val_share: float = 0.15,
    min_class_images: int = 5,
) -> dict[str, Any]:
    """Assign whole duplicate groups to train / val / test (never split a group).

    - label-conflict groups (same/near image with different class labels) are
      excluded from model development because no trustworthy label exists;
    - classes with fewer than ``min_class_images`` remaining images are excluded;
    - remaining group components are stratified by class and shuffle-assigned
      deterministically to test, then val, with the rest going to train.

    The returned object contains ``assignments`` (file index -> split) and
    ``groups`` with group metadata; ``files`` entries with no assignment are
    excluded and listed with a reason.
    """
    groups = perceptual_groups(files, threshold=threshold)
    group_class: dict[int, str | None] = {}
    excluded: dict[int, str] = {}
    conflict_groups = 0
    conflict_images = 0
    for group_id, members in enumerate(groups):
        classes = {str(files[index].get("class") or "unknown") for index in members}
        if len(classes) > 1:
            conflict_groups += 1
            conflict_images += len(members)
            group_class[group_id] = None
            for index in members:
                excluded[index] = "label_conflict"
        else:
            group_class[group_id] = next(iter(classes))

    class_counts: Counter[str] = Counter()
    for group_id, members in enumerate(groups):
        name = group_class[group_id]
        if name is not None:
            class_counts[name] += len(members)
    rare_classes = {name for name, count in class_counts.items() if count < min_class_images}
    rare_images = 0
    for group_id, members in enumerate(groups):
        if group_class[group_id] in rare_classes:
            rare_images += len(members)
            for index in members:
                excluded[index] = "rare_class"

    by_class: dict[str, list[int]] = defaultdict(list)
    for group_id, name in group_class.items():
        if name is not None and name not in rare_classes:
            by_class[name].append(group_id)

    assignments: dict[int, str] = {}
    group_meta: dict[int, dict[str, Any]] = {}
    for class_name in sorted(by_class):
        group_ids = sorted(
            by_class[class_name],
            key=lambda gid: min(str(files[i].get("path") or "") for i in groups[gid]),
        )
        class_seed = int(
            hashlib.sha256(f"{seed}:{class_name}".encode("utf-8")).hexdigest()[:16], 16
        )
        random.Random(class_seed).shuffle(group_ids)
        total_images = sum(len(groups[gid]) for gid in group_ids)
        target_test = max(1, round(total_images * test_share))
        target_val = max(1, round(total_images * val_share))
        n_groups = len(group_ids)
        if n_groups < 3:
            raise ValueError(f"Слишком мало групп класса {class_name}: {n_groups}, нужно >= 3")
        counts = {"test": 0, "val": 0}
        assigned_in_class = 0
        for gid in group_ids:
            size = len(groups[gid])
            if counts["test"] < target_test:
                split = "test"
            elif counts["val"] < target_val:
                split = "val"
            else:
                split = "train"
            # Guarantee at least one train group for every class.
            remaining_groups = n_groups - assigned_in_class - 1
            if split == "train" and remaining_groups < 0:
                split = "val"
            counts[split] = counts.get(split, 0) + size
            assigned_in_class += 1
            for index in groups[gid]:
                assignments[index] = split
            group_meta[gid] = {
                "group_id": f"g{gid + 1:04d}",
                "split": split,
                "class": class_name,
                "size": size,
                "source_splits": sorted({str(files[i].get("split")) for i in groups[gid]}),
            }
        # Ensure every split is represented in a class; move last group of an
        # overfull split if a tiny class rounded to zero.
        present = {group_meta[gid]["split"] for gid in group_ids}
        if "train" not in present:
            gid = group_ids[0]
            for index in groups[gid]:
                assignments[index] = "train"
            group_meta[gid]["split"] = "train"
        if len({group_meta[gid]["split"] for gid in group_ids}) < 3:
            # With >= 3 groups and greedy targets this only happens if group
            # sizes are extreme; fall back to a deterministic 1/1/rest split.
            ordered = group_ids
            for position, gid in enumerate(ordered):
                split = ("test", "val")[position] if position < 2 else "train"
                for index in groups[gid]:
                    assignments[index] = split
                group_meta[gid]["split"] = split

    # Verification: no duplicate group may cross splits, no excluded file assigned.
    for gid, members in enumerate(groups):
        assigned_splits = {assignments.get(index) for index in members if index in assignments}
        if len(assigned_splits) > 1:
            raise AssertionError(f"Группа дубликатов пересекает сплиты: {gid}")
        if any(index not in assignments for index in members) and assigned_splits:
            raise AssertionError(f"Часть группы исключена, часть назначена: {gid}")
    if set(assignments) & set(excluded):
        raise AssertionError("Исключённый файл получил назначение сплита")

    split_counts: Counter[str] = Counter(assignments.values())
    included_files = [files[i] for i in sorted(assignments)]
    return {
        "assignments": assignments,
        "groups": list(group_meta.values()),
        "excluded": [
            {"index": index, "path": files[index].get("path"), "reason": reason}
            for index, reason in sorted(excluded.items())
        ],
        "summary": {
            "threshold": threshold,
            "seed": seed,
            "test_share_target": test_share,
            "val_share_target": val_share,
            "min_class_images": min_class_images,
            "groups_total": len(groups),
            "groups_included": len(group_meta),
            "label_conflict_groups": conflict_groups,
            "label_conflict_images": conflict_images,
            "rare_classes": sorted(rare_classes),
            "rare_class_images": rare_images,
            "splits": dict(sorted(split_counts.items())),
            "classes_included": sorted(by_class),
            "class_by_split": {
                class_name: dict(
                    sorted(
                        Counter(
                            str(files[index].get("class"))
                            for index, split in assignments.items()
                            if split == name and str(files[index].get("class")) in by_class
                        ).items()
                    )
                )
                for name in ("train", "val", "test")
            },
            "cross_split_duplicate_groups": 0,
            "included_count": len(included_files),
        },
    }


def experiments_path() -> Path:
    return ROOT / "ml" / "experiments.json"


def list_experiments() -> list[dict[str, Any]]:
    path = experiments_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def record_experiment(
    *,
    manifest: str,
    model_id: str,
    metrics: dict[str, Any],
    status: str = "candidate",
    notes: str = "",
    artifacts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append an experiment linked to a dataset manifest version (no overwrite)."""
    entry = {
        "id": f"exp-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{len(list_experiments()) + 1}",
        "created_at": _now(),
        "manifest": manifest,
        "model_id": model_id,
        "status": status,
        "metrics": metrics,
        "artifacts": artifacts or {},
        "notes": notes,
    }
    history = list_experiments()
    history.append(entry)
    path = experiments_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


def _split_map_from_files(spec: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for part in spec.split(","):
        if "=" not in part:
            raise ValueError("Формат --split-list: train=path.txt,test=path.txt")
        split, file_name = part.split("=", 1)
        split = _split_from_name(split.strip())
        file_path = Path(file_name.strip())
        for line in file_path.read_text(encoding="utf-8").splitlines():
            value = line.strip()
            if value:
                mapping[value.replace("\\", "/")] = split
    return mapping


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KARDON dataset manifests")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("--name", required=True)
    build.add_argument("--root", required=True)
    build.add_argument("--source", required=True)
    build.add_argument("--license", required=True, dest="license_name")
    build.add_argument("--version", default="")
    build.add_argument("--note", default="")
    build.add_argument("--split-list", default="", help="train=file.txt,test=file.txt relative to root")
    build.add_argument("--include-files", action="store_true")
    build.add_argument("--out-dir", default="")
    verify = commands.add_parser("verify")
    verify.add_argument("--manifest", required=True)
    verify.add_argument("--root", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--provenance", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "build":
        root = Path(args.root)
        split_map = _split_map_from_files(args.split_list) if args.split_list else None
        manifest = build_manifest(
            name=args.name,
            root=root,
            source=args.source,
            license_name=args.license_name,
            version=args.version,
            split_map=split_map,
            include_files=args.include_files,
            note=args.note,
        )
        target = save_manifest(manifest, args.out_dir or None)
        print(
            f"{manifest['name']}: images={manifest['images']} splits={manifest['splits']} "
            f"classes={len(manifest['classes'])} duplicates={manifest['duplicates']['exact_groups']} "
            f"digest={manifest['content_digest'][:16]}… -> {target}"
        )
        return 0
    if args.command == "verify":
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        result = verify_manifest(manifest, args.root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    if args.command == "list":
        for item in list_manifests():
            print(
                f"{item['name']} {item['version']} · images={item['images']} · "
                f"splits={item['splits']} · license={item['license']} · digest={item['content_digest'][:12]}"
            )
        if args.provenance:
            for entry in list_experiments():
                print(f"{entry['id']} · {entry['model_id']} · {entry['status']} · manifest={entry['manifest']}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
