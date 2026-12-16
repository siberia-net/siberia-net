"""Move heavyweight cold data to the ARCHIVE disk with SHA-256 verification.

The tool is explicit and conservative: it copies files, verifies every byte with
SHA-256, only then removes the source, and optionally recreates a directory
junction so existing project paths keep working without a second copy.

Usage:
  python tools/archive_move.py --source <file|dir> --dest <dir> [--junction] [--dry-run]
  python tools/archive_move.py --installer <exe> --dest-dir <dir> [--dry-run]

Run on Windows; requires the source and destination on the same machine.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CHUNK = 4 * 1024 * 1024


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def copy_verified(src: Path, dst: Path) -> str:
    """Copy one file (or symlink) and verify its content/target."""
    if src.is_symlink():
        link = os.readlink(src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink():
            if os.readlink(dst) != link:
                raise RuntimeError(f"destination symlink differs: {dst}")
        elif dst.exists():
            raise RuntimeError(f"destination exists as non-symlink: {dst}")
        else:
            os.symlink(link, dst)
        resolved = (dst.parent / link) if not os.path.isabs(link) else Path(link)
        if not resolved.exists():
            raise RuntimeError(f"symlink target missing after copy: {dst} -> {link}")
        return "symlink:" + link
    if dst.exists():
        src_hash = sha256(src)
        dst_hash = sha256(dst)
        if src_hash != dst_hash:
            raise RuntimeError(f"destination exists with different content: {dst}")
        return dst_hash
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".archive-tmp")
    src_hash = hashlib.sha256()
    with src.open("rb") as reader, tmp.open("wb") as writer:
        while True:
            block = reader.read(CHUNK)
            if not block:
                break
            src_hash.update(block)
            writer.write(block)
    shutil.copystat(src, tmp)
    dst_hash = sha256(tmp)
    if dst_hash != src_hash.hexdigest():
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"checksum mismatch after copy: {src} -> {dst}")
    os.replace(tmp, dst)
    return dst_hash


def make_junction(link: Path, target: Path) -> None:
    if link.exists() or link.is_symlink():
        raise RuntimeError(f"junction path already exists: {link}")
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        check=True,
        capture_output=True,
        text=True,
    )


def move_tree(src: Path, dst: Path, junction: bool, dry_run: bool, symlink: bool = False) -> dict:
    # Existing destination is allowed for resuming an interrupted verified move;
    # every pre-existing destination file must still hash-match its source.
    files = [src] if (src.is_file() or src.is_symlink()) else sorted(
        p for p in src.rglob("*") if p.is_file() or p.is_symlink()
    )
    total_bytes = sum(0 if p.is_symlink() else p.stat().st_size for p in files)
    if dry_run:
        return {"source": str(src), "dest": str(dst), "files": len(files), "bytes": total_bytes, "dry_run": True}
    # Two-phase: copy and verify everything first; remove originals only after
    # the whole tree passed verification (important for symlinked caches).
    for item in files:
        rel = item.name if src.is_file() else item.relative_to(src).as_posix()
        target = dst / rel if src.is_dir() else dst / src.name
        copy_verified(item, target)
    verified = 0
    removed = 0
    for item in files:
        item.unlink()
        verified += 1
        removed += 1
    # Remove now-empty source directories bottom-up.
    if src.is_dir():
        for base, _dirs, _files in os.walk(src, topdown=False):
            Path(base).rmdir()
    if junction and src.is_dir():
        make_junction(src, dst)
    elif symlink and src.is_file():
        os.symlink(str(dst / src.name), src)
    return {
        "source": str(src),
        "dest": str(dst),
        "files": verified,
        "bytes": total_bytes,
        "removed_source_files": removed,
        "junction": bool(junction and src.is_dir()),
        "symlink": bool(symlink and src.is_file()),
    }


def archive_installer(exe: Path, dest_dir: Path, alias: str = "", dry_run: bool = False) -> dict:
    """Copy an installer to the archive with verification; hardlink its alias there."""
    if not exe.is_file():
        raise FileNotFoundError(exe)
    target = dest_dir / exe.name
    if dry_run:
        return {"source": str(exe), "dest": str(target), "bytes": exe.stat().st_size, "dry_run": True}
    digest = copy_verified(exe, target)
    alias_path = dest_dir / alias if alias else None
    if alias_path and alias_path != target:
        if not alias_path.exists():
            os.link(target, alias_path)
        if sha256(alias_path) != digest:
            raise RuntimeError(f"alias checksum mismatch: {alias_path}")
    exe.unlink()
    if alias and exe.with_name(alias).exists():
        alias_src = exe.with_name(alias)
        if alias_src.stat().st_ino != target.stat().st_ino:
            alias_src.unlink()
        else:
            alias_src.unlink()
    return {"source": str(exe), "dest": str(target), "alias": alias, "sha256": digest, "bytes": target.stat().st_size}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="")
    parser.add_argument("--dest", default="")
    parser.add_argument("--junction", action="store_true")
    parser.add_argument("--symlink", action="store_true", help="recreate a file symlink at the source path")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--installer", default="")
    parser.add_argument("--dest-dir", default="")
    parser.add_argument("--alias", default="")
    parser.add_argument("--manifest", default="")
    args = parser.parse_args()
    result: list[dict] = []
    if args.installer:
        result.append(archive_installer(Path(args.installer), Path(args.dest_dir), args.alias, args.dry_run))
    elif args.source:
        src = Path(args.source).resolve()
        dst = Path(args.dest).resolve()
        if src.is_dir() and dst == src:
            raise SystemExit("source and destination are identical")
        result.append(move_tree(src, dst, args.junction, args.dry_run, args.symlink))
    else:
        parser.print_help()
        return 2
    if args.manifest:
        manifest = Path(args.manifest)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        existing = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
        existing.extend(result)
        manifest.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
