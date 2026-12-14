"""Локальный поиск по архиву, проектам и шаблонам отчётов.

Понимает короткие русские запросы вида «дым у дороги за июнь 2026»,
«подтверждённые находки», «кадры без находок». Работает полностью офлайн:
без LLM, сети и внешних индексов. Сложные формулировки сводятся к явным
фильтрам, а остаток текста ищется как подстрока.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from kardon.core import storage
from kardon.core import workspace

MONTHS = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "ма": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "сентябр": 9,
    "октябр": 10,
    "ноябр": 11,
    "декабр": 12,
}

CATEGORY_WORDS = {
    "дым": "smoke",
    "дымл": "smoke",
    "огон": "fire",
    "пожар": "fire",
    "пламя": "fire",
    "растительн": "vegetation",
    "раститель": "vegetation",
    "лес": "vegetation",
    "норма": "normal",
    "норм": "normal",
    "чист": "normal",
}

REVIEW_WORDS = {
    "подтвержд": "confirmed",
    "ошиб": "error",
    "отлож": "deferred",
    "непровер": "pending",
    "на проверке": "pending",
}

STOP_WORDS = {
    "покажи",
    "показать",
    "все",
    "всё",
    "всех",
    "кадры",
    "кадр",
    "снимки",
    "снимок",
    "фото",
    "фотографии",
    "найди",
    "найти",
    "за",
    "в",
    "на",
    "у",
    "и",
    "с",
    "по",
}


def _iso(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def parse_query(text: str, *, now: datetime | None = None) -> dict:
    lowered = (text or "").strip().lower().replace("ё", "е")
    now = now or datetime.now(timezone.utc)
    filters: dict = {
        "category": None,
        "review": None,
        "date_from": None,
        "date_to": None,
        "no_findings": False,
        "confident": False,
        "text": "",
    }
    for prefix, category in CATEGORY_WORDS.items():
        if prefix in lowered:
            filters["category"] = category
            break
    for prefix, state in REVIEW_WORDS.items():
        if prefix in lowered:
            filters["review"] = state
            break
    if "без наход" in lowered or "пуст" in lowered:
        filters["no_findings"] = True
    if "уверенн" in lowered or "высок" in lowered:
        filters["confident"] = True

    year_match = re.search(r"\b(20\d{2})\b", lowered)
    year = int(year_match.group(1)) if year_match else None
    month = None
    for prefix, number in MONTHS.items():
        if re.search(rf"\b{prefix}", lowered):
            month = number
            break
    if year or month:
        year = year or now.year
        if month:
            start = datetime(year, month, 1, tzinfo=timezone.utc)
            end = datetime(year + (month == 12), (month % 12) + 1, 1, tzinfo=timezone.utc)
        else:
            start = datetime(year, 1, 1, tzinfo=timezone.utc)
            end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        filters["date_from"], filters["date_to"] = start.isoformat(), end.isoformat()
    elif "сегодня" in lowered:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        filters["date_from"], filters["date_to"] = start.isoformat(), (start + timedelta(days=1)).isoformat()
    elif "вчера" in lowered:
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        filters["date_from"], filters["date_to"] = (end - timedelta(days=1)).isoformat(), end.isoformat()
    elif "недел" in lowered:
        filters["date_from"] = (now - timedelta(days=7)).isoformat()

    words = []
    for word in re.split(r"[\s,.;:!?()]+", lowered):
        if not word or word in STOP_WORDS:
            continue
        if re.fullmatch(r"20\d{2}", word):
            continue
        if any(word.startswith(prefix) for prefix in (*MONTHS, *CATEGORY_WORDS, *REVIEW_WORDS)):
            continue
        if word in ("дорог", "дороги", "трасс", "трасса"):
            filters["text"] = "road"
            continue
        words.append(word)
    if not filters["text"] and words:
        filters["text"] = " ".join(words[:4])
    return filters


def _review_map(db_path=None) -> dict[str, str]:
    rows = workspace.queue(db_path=db_path)
    result: dict[str, str] = {}
    for row in rows:
        analysis_id = row.get("analysis_id")
        if analysis_id and analysis_id not in result:
            result[analysis_id] = row.get("status", "")
    return result


def search(text: str, *, limit: int = 40, db_path=None) -> dict:
    filters = parse_query(text)
    limit = max(1, min(int(limit), 200))
    rows = storage.query(category=filters["category"], limit=600, db_path=db_path)
    locations = {
        row["analysis_id"]: row
        for row in workspace.queue(db_path=db_path)
        if row.get("analysis_id")
    }
    needle = (filters["text"] or "").lower()
    results = []
    for item in rows:
        created = _iso(getattr(item, "created_at", "") or "")
        if filters["date_from"] and (created is None or created < datetime.fromisoformat(filters["date_from"])):
            continue
        if filters["date_to"] and (created is None or created >= datetime.fromisoformat(filters["date_to"])):
            continue
        detections = len(getattr(item, "detections", []) or [])
        if filters["no_findings"] and detections:
            continue
        if filters["confident"] and (item.confidence or 0) < 0.7:
            continue
        if needle:
            haystack = " ".join(
                str(value or "")
                for value in (
                    item.analysis_id,
                    item.source_id,
                    item.image_path,
                    item.category,
                )
            ).lower()
            if needle not in haystack:
                continue
        location = locations.get(item.analysis_id, {})
        results.append(
            {
                "analysis_id": item.analysis_id,
                "source_id": item.source_id,
                "source_name": location.get("source_name", ""),
                "project_id": location.get("project_id", ""),
                "project_name": location.get("project_name", ""),
                "series_id": location.get("series_id", ""),
                "category": item.category,
                "confidence": item.confidence,
                "created_at": item.created_at,
                "status": item.status,
                "findings": detections,
                "thumb_url": f"/api/analysis/{item.analysis_id}/thumb",
            }
        )
        if len(results) >= limit:
            break

    projects = []
    for project in workspace.list_projects(db_path=db_path):
        haystack = f"{project.get('name', '')} {project.get('description', '')}".lower()
        if needle and needle not in haystack:
            continue
        projects.append(
            {
                "id": project["id"],
                "name": project.get("name", ""),
                "description": project.get("description", ""),
                "stats": project.get("stats", {}),
            }
        )
        if len(projects) >= 10:
            break

    templates = []
    for template in workspace.list_report_templates(db_path=db_path):
        haystack = f"{template.get('name', '')} {template.get('description', '')}".lower()
        if needle and needle not in haystack:
            continue
        templates.append({"id": template["id"], "name": template.get("name", "")})

    return {
        "query": text,
        "filters": filters,
        "frames": results,
        "projects": projects,
        "templates": templates[:10],
        "total": len(results),
        "note": "Поиск локальный: используются только сохранённые данные.",
    }
