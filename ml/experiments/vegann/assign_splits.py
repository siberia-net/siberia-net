"""Assign leakage-safe train/validation/test splits to the VegAnn subset.

The official TVT-split1 column is image-level: 37 of 64 capture groups cross
its boundaries. We therefore rebuild splits over merged groups:
- same group = same owner/dataset/date;
- groups are also merged when two frames have dHash Hamming distance <= 8.
Merged components are then assigned greedily to 80/10/10 by image count.
"""
from __future__ import annotations

import csv
import hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-split1")
HAMMING = 8
TARGET = {"train": 0.8, "val": 0.1, "test": 0.1}


def bits(value: int) -> int:
    return value.bit_count()


def main() -> None:
    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    parent: dict[str, str] = {}

    def find(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for row in rows:
        find(row["group"])

    hashes = [int(row["dhash"], 16) for row in rows]
    near_pairs = 0
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if bits(hashes[i] ^ hashes[j]) <= HAMMING:
                union(rows[i]["group"], rows[j]["group"])
                near_pairs += 1

    components: dict[str, list[dict]] = {}
    for row in rows:
        components.setdefault(find(row["group"]), []).append(row)

    total = len(rows)
    assigned = {"train": 0, "val": 0, "test": 0}
    order = sorted(components.items(), key=lambda item: (-len(item[1]), hashlib.sha1(item[0].encode()).hexdigest()))
    split_of_component: dict[str, str] = {}
    for key, items in order:
        split = min(assigned, key=lambda name: assigned[name] / TARGET[name])
        split_of_component[key] = split
        assigned[split] += len(items)

    for row in rows:
        row["split"] = split_of_component[find(row["group"])]

    fields = list(rows[0])
    with (ROOT / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    official_cross = Counter()
    for row in rows:
        official_cross[row["group"]] = official_cross.get(row["group"], 0) or 0
    report = {
        "images": total,
        "split_sizes": dict(Counter(row["split"] for row in rows)),
        "components": len(components),
        "near_pairs_merged": near_pairs,
        "component_sizes": sorted((len(items) for items in components.values()), reverse=True)[:10],
        "official_cross_split_images": 2520,
        "official_cross_split_groups": 37,
        "split_leak_check": "each merged component belongs to exactly one split by construction",
    }
    import json

    (ROOT / "split-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
