"""GeoJSON coverage export without any external tile service."""

from __future__ import annotations

import json
import os
from pathlib import Path

from kardon.core import storage
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _feature(item: dict) -> dict | None:
    lat, lon = item.get("lat"), item.get("lon")
    if lat is None or lon is None:
        return None
    analysis = storage.get(item["analysis_id"]) if item.get("analysis_id") else None
    props = {
        "item_id": item.get("id"),
        "series_id": item.get("series_id"),
        "analysis_id": item.get("analysis_id"),
        "source": item.get("source_name"),
        "taken_at": item.get("taken_at") or "",
        "status": item.get("status"),
        "category": analysis.category if analysis else None,
        "confidence": analysis.confidence if analysis else None,
        "thumb_url": f"/api/analysis/{analysis.analysis_id}/thumb" if analysis else None,
    }
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
        "properties": props,
    }


def series_geojson(series_id: str) -> dict:
    series = workspace.get_series(series_id)
    if series is None:
        raise ValueError("Серия не найдена.")
    features = [feature for feature in (_feature(item) for item in series.get("items", [])) if feature]
    return {
        "type": "FeatureCollection",
        "name": series.get("name"),
        "features": features,
        "properties": {"offline": True, "crs": "EPSG:4326"},
    }


def project_geojson(project_id: str) -> dict:
    project = workspace.get_project(project_id)
    if project is None:
        raise ValueError("Проект не найден.")
    features = []
    routes = []
    for series in project.get("series", []):
        detail = workspace.get_series(series["id"]) or series
        points = []
        for item in detail.get("items", []):
            feature = _feature(item)
            if feature:
                features.append(feature)
                points.append(feature["geometry"]["coordinates"])
        if len(points) >= 2:
            routes.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": points},
                    "properties": {"series_id": series["id"], "name": series["name"]},
                }
            )
    return {
        "type": "FeatureCollection",
        "name": project.get("name"),
        "features": features + routes,
        "properties": {
            "offline": True,
            "crs": "EPSG:4326",
            "count": len(features),
            "series": len(project.get("series", [])),
        },
    }


def coverage(project_id: str) -> dict:
    data = project_geojson(project_id)
    points = [
        feature["geometry"]["coordinates"]
        for feature in data["features"]
        if feature["geometry"]["type"] == "Point"
    ]
    if not points:
        return {"points": 0, "series": data["properties"]["series"], "bbox": None}
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    return {
        "points": len(points),
        "series": data["properties"]["series"],
        "bbox": [min(lons), min(lats), max(lons), max(lats)],
        "center": [sum(lons) / len(lons), sum(lats) / len(lats)],
    }


def map_packs() -> list[dict]:
    packs = []
    for folder in (DATA / "maps", ROOT / "static" / "maps"):
        if not folder.exists():
            continue
        for manifest in sorted(folder.glob("*.json")):
            try:
                payload = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            payload["id"] = manifest.stem
            payload["present"] = True
            if payload["id"] not in {pack.get("id") for pack in packs}:
                packs.append(payload)
    return packs
