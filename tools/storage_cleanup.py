"""QUANTUM storage maintenance for KARDON and compatible projects (dry-run by default).

Safe categories remove only reproducible KARDON-owned artifacts and old temp
directories; shared caches are report-only. `--root` allows reuse by other
Tauri/Python projects (VERITAS/future); `--inventory` appends one compact JSON
line to ~/.config/opencode/storage_history.jsonl and triggers safe cleanup via
--auto-low-space when free space is below 30 GiB.

Examples:
  python tools/storage_cleanup.py --inventory
  python tools/storage_cleanup.py --apply --categories tests,build,pycache,temp,dedup
  python tools/storage_cleanup.py --maintain --inventory --auto-low-space --quiet
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
ROOT = DEFAULT_ROOT
TEMP = Path(tempfile.gettempdir())
OPENCODE_TEMP = TEMP / "opencode"
HISTORY = Path.home() / ".config" / "opencode" / "storage_history.jsonl"
LOW_SPACE_BYTES = 30 * 1024 ** 3
CFG_CATEGORIES = {
    "tests": "data/_tests — pytest test DB/uploads/reports/backups",
    "build": "safe build staging (desktop/build, desktop/dist, staging sidecar, pdb)",
    "rust-cache": "optional deep cleanup: target/release/build (reproducible cargo scripts)",
    "pycache": "project __pycache__, .pytest_cache, .ruff_cache, *.pyc outside active envs",
    "temp": "old KARDON-owned temp installs/test data/logs in %TEMP%",
    "dedup": "NTFS hardlink byte-identical KARDON installer pairs (paths preserved)",
    "shared": "report only: uv/npm/HuggingFace/Ollama shared caches (QUANTUM coordination)",
}
SAFE_AUTO = ["tests", "build", "pycache", "temp", "dedup"]
TEMP_PREFIXES = (
    "k201_install", "k2final_install", "k300rc3_install", "rc2-tools", "pgdata", "pgserver",
    "pg_genesis", "genesis_sqlite", "platform_final", "platform_final_png", "platform_probe",
    "platform_shots", "platform_ui", "rc2_ui", "rc3_ui", "rc2_shots", "rc2-fixture", "rc2-shots",
    "main_kardon_backup", "k2rc2", "k2rc3", "demo_src", "demo_shots", "demo_ui_main",
)
TEMP_CONTAINS = ("webview-profile-rc",)
TEMP_SKIP = ("webview-profile-rc16", "webview-profile-dogfood", "dogfood", "ollama-backup", "rtk-backup", "OllamaSetup")
TEMP_LOGS = ("build_300", "build_rc", "pytest_", "install_rc", "storage_apply", "storage_dryrun", "k2rc", "tauri-build")
PROTECTED_DIRS = {".venv", "node_modules", ".git", "data", "models", "target", "dist", "platform_demo", "demo_pack"}


def drive_free(path: Path) -> int:
    return shutil.disk_usage(path).free


def dir_size(path: Path, *, hardlink_aware: bool = False) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    seen: set[tuple[int, int]] = set()
    for base, dirs, files in os.walk(path):
        # Never count archive junctions/symlinks as local disk usage.
        kept = []
        for name in dirs:
            child = Path(base) / name
            try:
                if child.is_symlink() or (hasattr(child, "is_junction") and child.is_junction()):
                    continue
            except OSError:
                continue
            kept.append(name)
        dirs[:] = kept
        for name in files:
            try:
                st = os.stat(Path(base) / name, follow_symlinks=False)
            except OSError:
                continue
            if hardlink_aware and st.st_nlink > 1:
                key = (st.st_dev, st.st_ino)
                if key in seen:
                    continue
                seen.add(key)
            total += st.st_size
    return total


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_remove(path: Path) -> str:
    try:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
        return ""
    except OSError as exc:
        return str(exc)[:240]


def build_targets() -> list[Path]:
    return [
        ROOT / "desktop" / "dist",
        ROOT / "desktop" / "build",
        ROOT / "desktop" / "src-tauri" / "resources" / "kardon-server",
        ROOT / "desktop" / "src-tauri" / "target" / "release" / "build",
        ROOT / "desktop" / "src-tauri" / "target" / "release" / "kardon_desktop.pdb",
    ]


def temp_targets() -> list[Path]:
    out: list[Path] = []
    if OPENCODE_TEMP.is_dir():
        for item in sorted(OPENCODE_TEMP.iterdir()):
            name = item.name
            if any(skip in name for skip in TEMP_SKIP):
                continue
            if name.startswith(TEMP_PREFIXES) or any(token in name for token in TEMP_CONTAINS):
                out.append(item)
            elif item.is_file() and name.endswith(".log") and any(name.startswith(p) for p in TEMP_LOGS):
                try:
                    if (datetime.now().timestamp() - item.stat().st_mtime) > 3600:
                        out.append(item)
                except OSError:
                    pass
    if ROOT == DEFAULT_ROOT:
        for item in sorted(TEMP.glob("kardon-agro-*")):
            if item.is_dir():
                out.append(item)
    return out


def pycache_targets() -> list[Path]:
    found: list[Path] = []
    if not ROOT.exists():
        return found
    for base, dirs, _files in os.walk(ROOT):
        p = Path(base)
        rel_parts = p.relative_to(ROOT).parts
        dirs[:] = [d for d in dirs if d not in PROTECTED_DIRS and not any(part in PROTECTED_DIRS for part in rel_parts)]
        for d in list(dirs):
            if d in {"__pycache__", ".pytest_cache", ".ruff_cache"}:
                found.append(p / d)
                dirs.remove(d)
    return found


def report(category: str, apply: bool) -> dict:
    result: dict = {"category": category, "items": [], "bytes": 0}
    if category == "tests":
        path = ROOT / "data" / "_tests"
        if path.exists():
            size = dir_size(path)
            result["items"].append((str(path), size))
            result["bytes"] = size
            if apply:
                err = safe_remove(path)
                if err:
                    result.setdefault("errors", []).append(f"{path}: {err}")
    elif category == "build":
        for path in build_targets():
            if category == "build" and path.name == "build" and path.parent.name == "release":
                continue
            size = dir_size(path)
            if size and path.exists():
                result["items"].append((str(path), size))
                result["bytes"] += size
                if apply:
                    err = safe_remove(path)
                    if err:
                        result.setdefault("errors", []).append(f"{path}: {err}")
    elif category == "rust-cache":
        path = ROOT / "desktop" / "src-tauri" / "target" / "release" / "build"
        if path.exists():
            size = dir_size(path)
            result["items"].append((str(path), size))
            result["bytes"] = size
            if apply:
                err = safe_remove(path)
                if err:
                    result.setdefault("errors", []).append(f"{path}: {err}")
    elif category == "pycache":
        for path in pycache_targets():
            size = dir_size(path)
            if not size:
                continue
            result["items"].append((str(path), size))
            result["bytes"] += size
            if apply:
                err = safe_remove(path)
                if err:
                    result.setdefault("errors", []).append(f"{path}: {err}")
                    result["bytes"] -= size
    elif category == "temp":
        for path in temp_targets():
            size = dir_size(path)
            result["items"].append((str(path), size))
            result["bytes"] += size
            if apply:
                err = safe_remove(path)
                if err:
                    result.setdefault("errors", []).append(f"{path}: {err}")
                    result["bytes"] -= size
    elif category == "dedup":
        nsis = ROOT / "desktop" / "src-tauri" / "target" / "release" / "bundle" / "nsis"
        by_hash: dict[str, list[Path]] = {}
        for path in sorted(nsis.glob("*.exe")) if nsis.is_dir() else []:
            if path.is_file():
                by_hash.setdefault(sha256(path), []).append(path)
        for paths in by_hash.values():
            if len(paths) < 2:
                continue
            canonical = next((p for p in paths if "-full-setup.exe" in p.name), paths[0])
            for duplicate in paths:
                if duplicate == canonical:
                    continue
                try:
                    if os.path.samefile(canonical, duplicate):
                        continue
                except OSError:
                    pass
                size = duplicate.stat().st_size
                result["items"].append((f"{duplicate.name} -> {canonical.name}", size))
                result["bytes"] += size
                if apply:
                    tmp = duplicate.with_name(duplicate.name + ".hardlink.tmp")
                    try:
                        os.link(canonical, tmp)
                        os.replace(tmp, duplicate)
                    finally:
                        if tmp.exists():
                            tmp.unlink()
    elif category == "shared":
        candidates = [
            Path(os.environ.get("UV_CACHE_DIR") or r"E:\CACHE\uv"),
            Path(os.environ.get("LOCALAPPDATA", "")) / "uv" / "cache",
            Path(os.environ.get("LOCALAPPDATA", "")) / "npm-cache",
            Path(os.environ.get("HF_HOME") or r"E:\CACHE\huggingface"),
            Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or r"E:\CACHE\ms-playwright"),
            Path.home() / ".ollama" / "models",
        ]
        seen_paths: set[str] = set()
        candidates = [p for p in candidates if not (str(p) in seen_paths or seen_paths.add(str(p)))]
        for path in candidates:
            size = dir_size(path)
            if size:
                result["items"].append((str(path), size))
                result["bytes"] += size
        result["note"] = "Только отчёт: общие кэши не изменяются без штатной команды/координации QUANTUM."
    return result


def inventory() -> dict:
    c = Path("C:/")
    e = Path("E:/")
    d = Path("D:/")
    veritas = Path("E:/VERITAS")
    archive = Path(os.environ.get("KARDON_ARCHIVE_ROOT") or r"D:\ARCHIVE")
    uv_cache = Path(os.environ.get("UV_CACHE_DIR") or (r"E:\CACHE\uv" if Path(r"E:\CACHE\uv").exists() else str(Path(os.environ.get("LOCALAPPDATA", "")) / "uv" / "cache")))
    hf_cache = Path(os.environ.get("HF_HOME") or (r"E:\CACHE\huggingface" if Path(r"E:\CACHE\huggingface").exists() else str(Path.home() / ".cache" / "huggingface")))
    data = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "free_C_bytes": drive_free(c),
        "free_D_bytes": drive_free(d),
        "free_E_bytes": drive_free(e),
        "kardon_hardlink_aware_bytes": dir_size(ROOT, hardlink_aware=True),
        "kardon_apparent_bytes": dir_size(ROOT),
        "veritas_hardlink_aware_bytes": dir_size(veritas, hardlink_aware=True) if veritas.exists() else 0,
        "archive_hdd_bytes": dir_size(archive) if archive.exists() else 0,
        "archive_kardon_bytes": dir_size(archive / "KARDON") if archive.exists() else 0,
        "models_bytes": dir_size(ROOT / "models", hardlink_aware=True),
        "uv_cache_bytes": dir_size(uv_cache),
        "huggingface_bytes": dir_size(hf_cache),
        "playwright_bytes": dir_size(Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or r"E:\CACHE\ms-playwright")),
        "npm_cache_bytes": dir_size(Path(os.environ.get("LOCALAPPDATA", "")) / "npm-cache"),
    }
    data["shared_caches_bytes"] = data["uv_cache_bytes"] + data["huggingface_bytes"] + data["playwright_bytes"] + data["npm_cache_bytes"]
    top: dict[str, int] = {}
    for child in ROOT.iterdir():
        if child.is_dir():
            top[child.name] = dir_size(child, hardlink_aware=True)
    data["kardon_top_bytes"] = dict(sorted(top.items(), key=lambda kv: kv[1], reverse=True)[:12])
    return data


def record_history(data: dict) -> None:
    try:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        lines = HISTORY.read_text(encoding="utf-8").splitlines() if HISTORY.exists() else []
        lines.append(json.dumps(data, ensure_ascii=False))
        HISTORY.write_text("\n".join(lines[-500:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def main() -> None:
    global ROOT
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--maintain", action="store_true", help="apply safe categories + inventory")
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--auto-low-space", action="store_true", help="force safe cleanup when free space <30 GiB")
    parser.add_argument("--categories", default="tests,build,pycache,temp,dedup,shared")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()
    ROOT = Path(args.root).resolve()
    categories = [c.strip() for c in args.categories.split(",") if c.strip() in CFG_CATEGORIES]
    apply = args.apply or args.maintain
    if args.maintain:
        categories = SAFE_AUTO + (["shared"] if "shared" not in categories else ["shared"])
    free_min = min(drive_free(Path("C:/")), drive_free(Path("E:/")))
    if args.auto_low_space and free_min < LOW_SPACE_BYTES:
        apply = True
        categories = list(dict.fromkeys(SAFE_AUTO + categories))
    before = drive_free(ROOT)
    reports = [report(cat, apply) for cat in categories]
    freed = sum(r["bytes"] for r in reports if r["category"] != "shared")
    after = drive_free(ROOT)
    if not args.quiet:
        for rep in reports:
            print(f"[{rep['category']}] {CFG_CATEGORIES[rep['category']]}")
            print(f"  items={len(rep['items'])} size={rep['bytes'] / 1048576:.1f} MiB")
            for path, size in rep["items"][:30]:
                print(f"    {size / 1048576:8.1f} MiB  {path}")
            if len(rep["items"]) > 30:
                print(f"    ... ещё {len(rep['items']) - 30}")
            for err in rep.get("errors", [])[:8]:
                print(f"  skipped/error: {err}")
            if rep.get("note"):
                print(f"  {rep['note']}")
    inv = inventory() if (args.inventory or args.maintain or args.auto_low_space) else None
    if inv:
        record_history(inv)
        if not args.quiet:
            print("INVENTORY", json.dumps(inv, ensure_ascii=False))
    payload = {
        "mode": "apply" if apply else "dry-run",
        "categories": categories,
        "estimated_freed_bytes": freed,
        "drive_free_before_bytes": before,
        "drive_free_after_bytes": after,
        "drive_reclaimed_bytes": after - before,
        "reports": [{"category": r["category"], "bytes": r["bytes"], "items": r["items"], "errors": r.get("errors", [])} for r in reports],
        "inventory": inv,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"MODE={'APPLY' if apply else 'DRY-RUN'} freed_estimate={freed / 1073741824:.2f} GiB drive_reclaimed={(after - before) / 1073741824:.2f} GiB")


if __name__ == "__main__":
    main()
