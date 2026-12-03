"""Prepare the VegAnn subset used by the local segmentation experiment.

Source: https://huggingface.co/datasets/simonMadec/VegAnn (CC-BY 4.0)
Parquet shards are read from --source; images/masks and a manifest are written
to --out. The official TVT-split1 column is preserved, and a capture-aware
group key (Owner | Dataset-Name | date) is added so leakage can be measured.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image


def dhash(image: Image.Image) -> int:
    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(small.getdata())
    value = 0
    for row in range(8):
        for col in range(8):
            left = pixels[row * 9 + col]
            right = pixels[row * 9 + col + 1]
            value = (value << 1) | (1 if left > right else 0)
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-data")
    parser.add_argument("--out", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-split1")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    source = Path(args.source)
    out = Path(args.out)
    images_dir = out / "images"
    masks_dir = out / "masks"
    images_dir.mkdir(parents=True, exist_ok=True)
    masks_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    index = 0
    for shard in sorted(source.glob("train-*.parquet")):
        parquet = pq.ParquetFile(shard)
        for batch in parquet.iter_batches(
            batch_size=64,
            columns=["image", "mask", "System", "Orientation", "date", "Species", "Owner", "Dataset-Name", "TVT-split1"],
        ):
            data = batch.to_pydict()
            for offset in range(len(data["image"])):
                if args.limit and index >= args.limit:
                    break
                image_bytes = data["image"][offset]["bytes"]
                mask_bytes = data["mask"][offset]["bytes"]
                image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
                mask = Image.open(io.BytesIO(mask_bytes)).convert("L")
                name = f"{index:05d}"
                image_path = images_dir / f"{name}.jpg"
                mask_path = masks_dir / f"{name}.png"
                image.save(image_path, "JPEG", quality=92)
                mask.point(lambda value: 255 if value >= 128 else 0).save(mask_path)
                owner = str(data["Owner"][offset] or "")
                dataset = str(data["Dataset-Name"][offset] or "")
                date = str(data["date"][offset] or "")[:10]
                group_source = f"{owner}|{dataset}|{date}"
                group = hashlib.sha1(group_source.encode("utf-8")).hexdigest()[:12]
                rows.append(
                    {
                        "id": name,
                        "split1": str(data["TVT-split1"][offset] or ""),
                        "group": group,
                        "dhash": f"{dhash(image):016x}",
                        "owner": owner,
                        "dataset": dataset,
                        "date": date,
                        "system": str(data["System"][offset] or ""),
                        "orientation": str(data["Orientation"][offset] or ""),
                        "species": str(data["Species"][offset] or ""),
                        "image": f"images/{name}.jpg",
                        "mask": f"masks/{name}.png",
                    }
                )
                index += 1
            if args.limit and index >= args.limit:
                break
        if args.limit and index >= args.limit:
            break

    with (out / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    by_split: dict[str, list[dict]] = {}
    for row in rows:
        by_split.setdefault(row["split1"], []).append(row)
    groups: dict[str, set[str]] = {}
    for row in rows:
        groups.setdefault(row["group"], set()).add(row["split1"])
    crossing = {key: value for key, value in groups.items() if len(value) > 1}
    summary = {
        "images": len(rows),
        "splits": {key: len(value) for key, value in by_split.items()},
        "groups": len(groups),
        "cross_split_groups": len(crossing),
        "cross_split_images": sum(
            1 for row in rows if row["group"] in crossing
        ),
        "owners": sorted({row["owner"] for row in rows}),
        "datasets": sorted({row["dataset"] for row in rows}),
        "systems": sorted({row["system"] for row in rows}),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
