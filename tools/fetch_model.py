"""Скачать ONNX-веса моделей из реестра (Apache-2.0) с проверкой SHA-256.

Usage:
  python scripts/fetch_model.py                    # default model
  python scripts/fetch_model.py --all              # all registry models
  python scripts/fetch_model.py --model pyronear/resnet18
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

from vision import model_registry  # noqa: E402


def _download(entry: dict, force: bool = False) -> Path:
    path = model_registry.model_path(entry)
    expected = (entry.get("weights_sha256") or "").lower()
    if path.exists() and not force:
        actual = model_registry.sha256_file(path)
        if not expected or actual == expected:
            print(f"already present: {path}")
            return path
        print(f"hash mismatch, re-downloading: {path}")
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    if str(entry.get("weights_url", "")).endswith(".safetensors"):
        print(
            f"skip {entry['model_id']}: ONNX is produced by scripts/export_fire_smoke.py",
            file=sys.stderr,
        )
        return path
    with requests.get(entry["weights_url"], stream=True, timeout=120, allow_redirects=True) as r:
        r.raise_for_status()
        tmp = path.with_suffix(".onnx.part")
        with tmp.open("wb") as fh:
            for block in r.iter_content(65536):
                fh.write(block)
        tmp.replace(path)
    actual = model_registry.sha256_file(path)
    if expected and actual != expected:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"hash mismatch for {entry['model_id']}: {actual}")
    print(f"downloaded {path} ({path.stat().st_size / 1_048_576:.1f} MB)")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", action="append", help="model_id; repeatable")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    entries = model_registry.list_models()
    if args.all:
        chosen = entries
    elif args.model:
        wanted = set(args.model)
        chosen = [e for e in entries if e["model_id"] in wanted]
        if not chosen:
            print("unknown model id", file=sys.stderr)
            return 1
    else:
        chosen = [model_registry.get_model()]
    for entry in chosen:
        _download(entry, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
