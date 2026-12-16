"""Migrate a shared tool cache across drives with SHA-256 verification.

Copies every file/symlink to the destination (verifying hash or link target),
then removes migrated source files, except explicitly preserved active paths
(e.g. uv archive dirs used by running MCP servers). Existing source files whose
removal is blocked by a handle are kept and reported. Dry-run by default.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.archive_move import copy_verified  # noqa: E402


def _relative(path: Path, base: Path) -> str:
    return path.relative_to(base).as_posix()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--dest", required=True)
    parser.add_argument("--keep", action="append", default=[], help="relative path prefix to leave in place")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--trust-existing", action="store_true", help="skip files already fully placed by a previous verified run (same size/link)")
    parser.add_argument("--skip-copy", action="store_true", help="do not copy; only verify destination presence/size and remove migrated source files")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    source = Path(args.source).resolve()
    dest = Path(args.dest).resolve()
    keeps = tuple(k.replace("\\", "/").strip("/") for k in args.keep if k.strip())
    files = [p for p in source.rglob("*") if (p.is_file() or p.is_symlink()) and p.name != ".lock" and not p.name.endswith(".archive-tmp")]
    total = sum(0 if p.is_symlink() else p.stat().st_size for p in files)
    if not args.apply:
        print(json.dumps({"apply": False, "files": len(files), "bytes": total, "source": str(source), "dest": str(dest)}, ensure_ascii=False))
        return 0
    dest.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    skipped = 0
    # Drop temp files left by an interrupted run; completed files were atomically replaced only after verification.
    for stale in dest.rglob("*.archive-tmp"):
        try:
            stale.unlink()
        except OSError:
            pass

    def one(item: Path) -> str:
        nonlocal skipped
        rel = _relative(item, source)
        target = dest / rel
        try:
            if args.trust_existing:
                if item.is_symlink():
                    if target.is_symlink() and os.readlink(target) == os.readlink(item):
                        skipped += 1
                        return ""
                elif target.exists() and not target.is_symlink() and target.stat().st_size == item.stat().st_size:
                    skipped += 1
                    return ""
            copy_verified(item, target)
            return ""
        except Exception as exc:  # noqa: BLE001
            return f"{rel}: {exc}"

    if args.skip_copy:
        for item in files:
            rel = _relative(item, source)
            target = dest / rel
            ok = False
            if item.is_symlink():
                ok = target.is_symlink() and os.readlink(target) == os.readlink(item)
            elif target.exists() and not target.is_symlink():
                ok = target.stat().st_size == item.stat().st_size
            if not ok:
                errors.append(f"destination missing/different size: {rel}")
                if len(errors) >= 20:
                    break
        skipped = len(files) - len(errors)
    else:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            for error in pool.map(one, files):
                if error:
                    errors.append(error)
    if errors:
        print(json.dumps({"ok": False, "copied": len(files) - len(errors), "errors": errors[:20], "error_count": len(errors)}, ensure_ascii=False))
        return 1

    removed = 0
    kept = 0
    remove_errors: list[str] = []
    for item in files:
        rel = _relative(item, source)
        if any(rel == k or rel.startswith(k + "/") for k in keeps):
            kept += 1
            continue
        try:
            item.unlink()
            removed += 1
        except OSError as exc:
            remove_errors.append(f"{rel}: {exc}")
    # Remove empty directories bottom-up, leaving preserved prefixes.
    for base, dirs, _names in os.walk(source, topdown=False):
        path = Path(base)
        rel = _relative(path, source) if path != source else ""
        if rel and any(rel == k or rel.startswith(k + "/") or k.startswith(rel + "/") for k in keeps):
            continue
        try:
            path.rmdir()
        except OSError:
            pass
    result = {
        "ok": True,
        "apply": True,
        "files": len(files),
        "bytes": total,
        "skipped_existing": skipped,
        "removed_files": removed,
        "kept_active_files": kept,
        "remaining_keep": [str(p) for p in source.iterdir()],
        "remove_errors": remove_errors[:20],
        "remove_error_count": len(remove_errors),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
