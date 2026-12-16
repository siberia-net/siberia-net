"""Archive historical KARDON model weights to HDD and keep paths working.

Reads models/release-manifest.json to find the runtime-active components. Any
other weight directory/file is moved to KARDON_ARCHIVE_ROOT (default
D:\\ARCHIVE) with per-file SHA-256 verification, then a directory junction or
file symlink is created at the original path so existing scripts/tests keep
working. Dry-run by default; pass --apply to move.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.archive_move import move_tree  # noqa: E402

MODELS = ROOT / "models"
MANIFEST = MODELS / "release-manifest.json"
ARCHIVE = Path("D:/ARCHIVE/KARDON/historical-models")
KEEP_ROOT = {"registry.json", "release-manifest.json", "README.md"}


def active_prefixes() -> tuple[set[str], set[str]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    active_dirs: set[str] = set()
    active_files: set[str] = set()
    for component in manifest.get("components", []):
        for item in component.get("files", []):
            rel = item["path"]
            active_files.add(rel)
            parent = rel.rsplit("/", 1)[0] if "/" in rel else rel
            active_dirs.add(parent)
            if rel.startswith("agro/") and rel.count("/") >= 2:
                active_dirs.add("/".join(rel.split("/")[:2]))
    # OCR component files live under ocr/ and are covered by active dirs; keep rapidocr runtime untouched.
    return active_dirs, active_files


def _under_active(rel_dir: str, active_dirs: set[str]) -> bool:
    return any(d == rel_dir or d.startswith(rel_dir + "/") for d in active_dirs)


def targets() -> list[tuple[Path, Path]]:
    active_dirs, _ = active_prefixes()
    out: list[tuple[Path, Path]] = []
    for entry in sorted(MODELS.iterdir()):
        if entry.is_symlink() or entry.is_junction():
            continue
        if entry.is_dir():
            if entry.name == "agro":
                for sub in sorted(entry.iterdir()):
                    rel = f"agro/{sub.name}"
                    if sub.is_symlink() or sub.is_junction() or _under_active(rel, active_dirs):
                        continue
                    if sub.is_dir():
                        out.append((sub, ARCHIVE / "agro" / sub.name))
                    elif sub.is_file():
                        out.append((sub, ARCHIVE / "agro"))
                continue
            if _under_active(entry.name, active_dirs) or entry.name == "model_cards":
                continue
            out.append((entry, ARCHIVE / entry.name))
        elif entry.is_file() and entry.name not in KEEP_ROOT:
            out.append((entry, ARCHIVE))
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    moved = []
    for parent, target in targets():
        dest = target if parent.is_dir() else target
        info = move_tree(parent, dest, junction=parent.is_dir(), dry_run=not args.apply, symlink=parent.is_file())
        moved.append({"path": str(parent.relative_to(ROOT)), **info})
        print(("MOVED" if args.apply else "DRY"), parent.relative_to(ROOT), "->", dest)
    print(json.dumps({"apply": args.apply, "count": len(moved), "bytes": sum(i.get("bytes", 0) for i in moved)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
