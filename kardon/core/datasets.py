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
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
SPLIT_NAMES = {"train", "val", "valid", "validation", "test"}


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
