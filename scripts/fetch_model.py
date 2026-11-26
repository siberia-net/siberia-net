"""Download the Apache-2.0 PyroVision wildfire classifier (ONNX, ~14 MB).

Usage:  python scripts/fetch_model.py [--force]

Model: huggingface.co/pyronear/rexnet1_0x  (Apache-2.0, OpenFire dataset)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
URL = "https://huggingface.co/pyronear/rexnet1_0x/resolve/main/model.onnx"
TARGET = ROOT / "models" / "pyro_rexnet1_0x.onnx"
MIN_BYTES = 10_000_000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists() and TARGET.stat().st_size >= MIN_BYTES and not args.force:
        print(f"already present: {TARGET} ({TARGET.stat().st_size} bytes)")
        return 0
    with requests.get(URL, stream=True, timeout=120, allow_redirects=True) as r:
        r.raise_for_status()
        tmp = TARGET.with_suffix(".onnx.part")
        with tmp.open("wb") as fh:
            for block in r.iter_content(65536):
                fh.write(block)
        tmp.replace(TARGET)
    size = TARGET.stat().st_size
    if size < MIN_BYTES:
        print(f"ERROR: downloaded file is too small ({size} bytes)", file=sys.stderr)
        return 1
    print(f"downloaded {TARGET} ({size} bytes)")
    print("License: Apache-2.0 · source: huggingface.co/pyronear/rexnet1_0x")
    print("Task: binary wildfire classification (whole frame, no localization).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
