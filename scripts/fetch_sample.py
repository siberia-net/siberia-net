"""Download one Apache-2.0 validation frame with ground truth for a real detector check.

Dataset: sanjeevafk/vanrakshak-forest-aerial-thermal (Apache-2.0).
Downloads into data/samples (gitignored) and writes a sidecar JSON with GT boxes.

Usage: python scripts/fetch_sample.py [--class fire|smoke]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "samples"
NAMES = ["person", "vehicle", "timber_truck", "fire", "smoke", "elephant"]
API = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=sanjeevafk%2Fvanrakshak-forest-aerial-thermal&config=default"
    "&split=validation&offset=0&length=100"
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--class", dest="cls", default="fire", choices=["fire", "smoke"])
    args = ap.parse_args()
    want = NAMES.index(args.cls)
    rows = requests.get(API, timeout=60).json()["rows"]
    pick = None
    for row in rows:
        cats = row["row"]["objects"]["category"]
        if want in cats:
            pick = row["row"]
            break
    if pick is None:
        print(f"no validation row with class {args.cls} in the first 100")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"real_{pick['image_id']}"
    r = requests.get(pick["image"]["src"], timeout=120)
    r.raise_for_status()
    target.write_bytes(r.content)
    meta = {
        "image_id": pick["image_id"],
        "source": "huggingface.co/datasets/sanjeevafk/vanrakshak-forest-aerial-thermal",
        "license": "Apache-2.0",
        "width": pick["width"],
        "height": pick["height"],
        "gt_classes": [NAMES[c] for c in pick["objects"]["category"]],
        "gt_bbox_xywh": pick["objects"]["bbox"],
    }
    target.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("wrote", target)
    print(json.dumps(meta["gt_classes"]), "boxes:", len(meta["gt_bbox_xywh"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
