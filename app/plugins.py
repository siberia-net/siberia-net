"""Декларативные расширения KARDON.

Плагин — это манифест с явными разрешениями и именем встроенного обработчика.
Произвольный код, сеть и файловая система плагину недоступны. Такой подход
позволяет безопасно добавлять шаблоны и экспорт без WASM-runtime.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

import storage
import workspace

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"
API_VERSION = 1
TYPES = {"export", "template", "field", "report"}
PERMISSIONS = {"read:findings", "read:projects", "read:reports"}
BUILTIN = {"findings_csv"}
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{1,48}$")


def _example(folder: str, payload: dict, filename: str) -> None:
    target = PLUGINS / folder / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ensure_examples() -> None:
    _example(
        "exports",
        {
            "id": "findings-csv",
            "name": "Таблица находок CSV",
            "type": "export",
            "api_version": 1,
            "version": "1.0",
            "entry": "findings_csv",
            "permissions": ["read:findings"],
            "description": "Выгружает находки выбранного проекта в CSV для Excel и архивной отчётности.",
        },
        "findings-csv.json",
    )
    _example(
        "templates",
        {
            "id": "company-title",
            "name": "Титул организации",
            "type": "template",
            "api_version": 1,
            "version": "1.0",
            "permissions": [],
            "description": "Декларативный шаблон титульного листа с реквизитами организации.",
            "sections": ["summary", "findings", "passport"],
        },
        "company-title.json",
    )
    _example(
        "exports",
        {
            "id": "geojson-qgis",
            "name": "GeoJSON для QGIS",
            "type": "export",
            "api_version": 1,
            "version": "1.0",
            "permissions": ["read:findings"],
            "description": "Точки обследований в EPSG:4326. Декларация формата; обработчик появится в следующей версии.",
        },
        "geojson-qgis.json",
    )


def _manifest(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {
            "id": path.stem,
            "name": path.stem,
            "type": "unknown",
            "path": str(path.relative_to(PLUGINS)),
            "valid": False,
            "errors": ["Манифест не читается."],
        }
    errors: list[str] = []
    plugin_id = str(payload.get("id") or path.stem)
    if not SLUG.match(plugin_id):
        errors.append("id должен содержать латиницу, цифры, точку, дефис или подчёркивание.")
    if not str(payload.get("name") or "").strip():
        errors.append("Не указано имя.")
    if payload.get("type") not in TYPES:
        errors.append("Неизвестный тип расширения.")
    if int(payload.get("api_version", 0)) != API_VERSION:
        errors.append(f"Поддерживается api_version={API_VERSION}.")
    permissions = payload.get("permissions") or []
    if not isinstance(permissions, list) or any(item not in PERMISSIONS for item in permissions):
        errors.append("Разрешены только read:findings, read:projects и read:reports.")
    entry = str(payload.get("entry") or "")
    if payload.get("type") == "export" and entry and entry not in BUILTIN:
        errors.append("Обработчик не входит в разрешённый список.")
    return {
        **payload,
        "id": plugin_id,
        "type": payload.get("type") or "unknown",
        "version": str(payload.get("version") or "1"),
        "api_version": int(payload.get("api_version", 0)),
        "permissions": permissions if isinstance(permissions, list) else [],
        "path": str(path.relative_to(PLUGINS)),
        "valid": not errors,
        "errors": errors,
        "runnable": not errors and bool(entry) and entry in BUILTIN,
    }


def list_plugins() -> list[dict]:
    if not PLUGINS.exists():
        return []
    items = []
    seen: set[str] = set()
    for manifest in sorted(PLUGINS.rglob("*.json")):
        item = _manifest(manifest)
        if item["id"] in seen:
            item["valid"] = False
            item["runnable"] = False
            item["errors"] = [*item.get("errors", []), "Повторяющийся id."]
        seen.add(item["id"])
        items.append(item)
    return items


def get_plugin(plugin_id: str) -> dict | None:
    for item in list_plugins():
        if item["id"] == plugin_id:
            return item
    return None


def run(plugin_id: str, payload: dict, *, db_path=None) -> dict:
    plugin = get_plugin(plugin_id)
    if plugin is None:
        raise ValueError("Расширение не найдено.")
    if not plugin.get("valid"):
        raise ValueError("Расширение содержит ошибки манифеста.")
    if not plugin.get("runnable"):
        raise ValueError("У этого расширения нет доступного обработчика.")
    if "read:findings" not in plugin.get("permissions", []):
        raise ValueError("Расширению не разрешён доступ к находкам.")
    if plugin.get("entry") == "findings_csv":
        return _findings_csv(payload, db_path=db_path)
    raise ValueError("Обработчик не поддерживается.")


def _findings_csv(payload: dict, *, db_path=None) -> dict:
    project_id = str(payload.get("project_id") or "").strip()
    if not project_id:
        raise ValueError("Нужно выбрать проект.")
    project = workspace.get_project(project_id, db_path=db_path)
    if project is None:
        raise ValueError("Проект не найден.")
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Проект",
            "Серия",
            "Дата съёмки",
            "Кадр",
            "Analysis ID",
            "Категория",
            "Находка",
            "Класс",
            "Уверенность",
            "Решение",
            "Комментарий",
        ]
    )
    rows = 0
    for series in project.get("series", []):
        for entry in workspace.series_items(series["id"], db_path=db_path):
            analysis_id = entry.get("analysis_id")
            if not analysis_id:
                continue
            item = storage.get(analysis_id, db_path=db_path)
            if item is None:
                continue
            reviews = workspace.reviews(analysis_id, db_path=db_path)
            detections = list(getattr(item, "detections", []) or [])
            if not detections:
                writer.writerow(
                    [
                        project["name"],
                        series["name"],
                        series.get("captured_at", ""),
                        entry["source_name"],
                        analysis_id,
                        getattr(item, "category", ""),
                        "",
                        "",
                        "",
                        "",
                        "",
                    ]
                )
                rows += 1
                continue
            for index, detection in enumerate(detections, start=1):
                review = reviews.get(str(index - 1), {})
                writer.writerow(
                    [
                        project["name"],
                        series["name"],
                        series.get("captured_at", ""),
                        entry["source_name"],
                        analysis_id,
                        getattr(item, "category", ""),
                        index,
                        detection.class_name,
                        f"{detection.confidence:.4f}",
                        review.get("decision", ""),
                        review.get("note", ""),
                    ]
                )
                rows += 1
                if rows >= 100_000:
                    break
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", project["name"])[:40] or "project"
    return {
        "plugin_id": "findings-csv",
        "filename": f"kardon-findings-{name}.csv",
        "content_type": "text/csv; charset=utf-8",
        "content": buffer.getvalue(),
        "rows": rows,
    }
