"""Declarative plugin discovery. No arbitrary code is executed."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"


def list_plugins() -> list[dict]:
    if not PLUGINS.exists():
        return []
    items = []
    for manifest in sorted(PLUGINS.rglob("*.json")):
        try:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        payload.setdefault("id", manifest.stem)
        payload.setdefault("type", manifest.parent.name)
        payload.setdefault("version", "1")
        payload["path"] = str(manifest.relative_to(PLUGINS))
        payload["present"] = True
        items.append(payload)
    return items


def ensure_examples() -> None:
    for folder, payload in (
        (
            "exports",
            {
                "name": "GeoJSON для QGIS",
                "type": "export",
                "format": "geojson",
                "description": "Точки съёмки и маршруты серий в EPSG:4326.",
            },
        ),
        (
            "detectors",
            {
                "name": "Свой ONNX-детектор",
                "type": "detector",
                "description": "Положите ONNX-веса и sidecar JSON в models/candidates.",
                "verified": False,
            },
        ),
    ):
        target = PLUGINS / folder / f"{folder}-example.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
