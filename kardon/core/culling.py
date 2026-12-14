"""Smart culling: предварительный отбор кадров до ручной проверки.

Модуль не удаляет файлы. Он только помечает кадры и объясняет причину,
чтобы оператор мог отсеять дубли, размытые и пересвеченные снимки.
"""

from __future__ import annotations

import json

from kardon.core import imaging
from kardon.core import workspace

DUPLICATE_DISTANCE = 6


def _quality(item: dict) -> dict:
    try:
        value = json.loads(item.get("quality_json") or "{}")
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def _decide(quality: dict, duplicate_of: str | None) -> tuple[str, list[str]]:
    flags: list[str] = []
    if duplicate_of:
        flags.append("duplicate")
    status = str(quality.get("status") or "")
    if status in ("soft", "dark", "bright", "flat"):
        flags.append(status)
    if quality and not quality.get("usable", True):
        flags.append("unusable")
    if "unusable" in flags or "duplicate" in flags:
        return "reject", flags
    if flags:
        return "review", flags
    return "keep", flags


def series_culling(series_id: str, *, distance: int = DUPLICATE_DISTANCE, db_path=None) -> dict:
    if workspace.get_series(series_id) is None:
        raise ValueError("Серия не найдена.")
    items = workspace.series_items(series_id)
    seen: list[tuple[str, str]] = []
    rows: list[dict] = []
    counts = {"keep": 0, "review": 0, "reject": 0}
    for item in items:
        quality = _quality(item)
        phash = item.get("phash") or ""
        duplicate_of = None
        if phash:
            for other_hash, other_id in seen:
                if imaging.hamming(phash, other_hash) <= distance:
                    duplicate_of = other_id
                    break
            if duplicate_of is None:
                seen.append((phash, item["id"]))
        decision, flags = _decide(quality, duplicate_of)
        if item.get("status") == "pending" and not quality:
            decision, flags = "review", [*flags, "not_analyzed"]
        counts[decision] += 1
        rows.append(
            {
                "id": item["id"],
                "analysis_id": item.get("analysis_id") or "",
                "source_name": item.get("source_name", ""),
                "status": item.get("status", ""),
                "decision": decision,
                "flags": flags,
                "duplicate_of": duplicate_of,
                "score": quality.get("score"),
                "sharpness": quality.get("sharpness"),
                "mean": quality.get("mean"),
                "advice": quality.get("advice", ""),
                "thumb_url": (
                    f"/api/analysis/{item['analysis_id']}/thumb"
                    if item.get("analysis_id")
                    else ""
                ),
            }
        )
    total = len(rows)
    return {
        "series_id": series_id,
        "total": total,
        "counts": counts,
        "keep_ratio": round(counts["keep"] / total, 3) if total else 0,
        "items": rows,
        "note": "Файлы не изменяются и не удаляются: это только рекомендации.",
    }


def project_culling(project_id: str, *, db_path=None) -> dict:
    project = workspace.get_project(project_id, db_path)
    if project is None:
        raise ValueError("Проект не найден.")
    series = []
    totals = {"keep": 0, "review": 0, "reject": 0}
    for entry in project.get("series", []):
        result = series_culling(entry["id"], db_path=db_path)
        for key in totals:
            totals[key] += result["counts"][key]
        series.append(
            {
                "series_id": entry["id"],
                "name": entry.get("name", ""),
                "counts": result["counts"],
                "total": result["total"],
            }
        )
    return {"project_id": project_id, "counts": totals, "series": series}
