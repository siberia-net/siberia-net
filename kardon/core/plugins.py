"""Декларативные расширения KARDON.

Плагин — это манифест с явными разрешениями и именем встроенного обработчика.
Произвольный код, сеть и файловая система плагину недоступны. Такой подход
позволяет безопасно добавлять шаблоны и экспорт без WASM-runtime.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path

from kardon.core import storage
from kardon.core import wasm_plugins
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "plugins"
API_VERSION = 1
TYPES = {"export", "template", "field", "report", "transform"}
PERMISSIONS = {"read:findings", "read:projects", "read:reports", "read:documents", "write:derived"}
BUILTIN = {"findings_csv"}
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{1,48}$")


def _state_file() -> Path:
    data = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
    data.mkdir(parents=True, exist_ok=True)
    return data / "plugins-state.json"


def _states() -> dict[str, bool]:
    try:
        data = json.loads(_state_file().read_text(encoding="utf-8"))
        return {str(key): bool(value) for key, value in data.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _set_state(plugin_id: str, enabled: bool) -> None:
    states = _states()
    states[plugin_id] = enabled
    target = _state_file()
    temporary = target.with_suffix(".part")
    temporary.write_text(json.dumps(states, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, target)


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
    wasm_manifest = PLUGINS / "wasm" / "normalize-text.json"
    if not wasm_manifest.exists():
        wasm_manifest.parent.mkdir(parents=True, exist_ok=True)
        wasm_manifest.write_text(
            json.dumps(
                {
                    "id": "normalize-text",
                    "name": "Нормализация текста",
                    "type": "transform",
                    "api_version": 1,
                    "version": "1.0",
                    "entry": "normalize-text.wasm",
                    "permissions": ["read:documents", "write:derived"],
                    "description": "Приводит пробелы и переводы строк в тексте к аккуратному виду. Работает в изолированной песочнице без сети и файлов.",
                    "author": "KARDON",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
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
        errors.append("Разрешены только read:findings, read:projects, read:reports, read:documents и write:derived.")
    entry = str(payload.get("entry") or "")
    plugin_type = payload.get("type")
    if plugin_type == "export" and entry and entry not in BUILTIN:
        errors.append("Обработчик не входит в разрешённый список.")
    wasm_path = None
    if plugin_type == "transform":
        if not entry.endswith(".wasm"):
            errors.append("WASM-расширение должно указывать файл .wasm.")
        else:
            candidate = (path.parent / entry).resolve()
            if PLUGINS.resolve() not in candidate.parents:
                errors.append("Файл расширения вне каталога plugins.")
            elif not candidate.exists():
                errors.append("Файл WASM-расширения не найден.")
            else:
                wasm_path = candidate
        if "read:documents" not in (permissions if isinstance(permissions, list) else []):
            errors.append("Для обработки документа нужно разрешение read:documents.")
    states = _states()
    enabled = states.get(plugin_id, True)
    return {
        **payload,
        "id": plugin_id,
        "type": plugin_type or "unknown",
        "version": str(payload.get("version") or "1"),
        "api_version": int(payload.get("api_version", 0)),
        "permissions": permissions if isinstance(permissions, list) else [],
        "path": str(path.relative_to(PLUGINS)),
        "enabled": enabled,
        "valid": not errors,
        "errors": errors,
        "runnable": not errors
        and (
            (plugin_type == "export" and bool(entry) and entry in BUILTIN)
            or (plugin_type == "transform" and wasm_path is not None)
        ),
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


def set_enabled(plugin_id: str, enabled: bool) -> dict:
    plugin = get_plugin(plugin_id)
    if plugin is None:
        raise ValueError("Расширение не найдено.")
    _set_state(plugin_id, bool(enabled))
    return get_plugin(plugin_id) or plugin


def install(manifest: dict) -> dict:
    """Установить декларативный manifest в plugins/installed.

    Исполняемый код не принимается: только export/template/field/report
    с разрешёнными permissions. WASM-файлы устанавливаются администратором
    вручную и проверяются при загрузке.
    """
    if not isinstance(manifest, dict):
        raise ValueError("Manifest должен быть JSON-объектом.")
    plugin_id = str(manifest.get("id") or "")
    if not SLUG.match(plugin_id):
        raise ValueError("Некорректный id расширения.")
    if manifest.get("type") == "transform":
        raise ValueError("WASM-расширения устанавливаются администратором вручную.")
    if get_plugin(plugin_id) is not None:
        raise ValueError("Расширение с таким id уже установлено.")
    folder = PLUGINS / "installed"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{plugin_id}.json"
    if target.exists():
        raise ValueError("Расширение с таким id уже установлено.")
    temporary = folder / f".{plugin_id}.part"
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checked = _manifest(temporary)
    if not checked.get("valid"):
        temporary.unlink(missing_ok=True)
        raise ValueError("; ".join(checked.get("errors") or ["Manifest не прошёл проверку."]))
    os.replace(temporary, target)
    return _manifest(target)


def delete(plugin_id: str) -> dict:
    plugin = get_plugin(plugin_id)
    if plugin is None:
        raise ValueError("Расширение не найдено.")
    if plugin_id in ("findings-csv", "normalize-text"):
        raise ValueError("Встроенные расширения нельзя удалить, их можно отключить.")
    manifest = (PLUGINS / plugin["path"]).resolve()
    if PLUGINS.resolve() not in manifest.parents:
        raise ValueError("Манифест вне каталога расширений.")
    files = [manifest]
    entry = str(plugin.get("entry") or "")
    if entry and entry.endswith(".wasm"):
        candidate = (manifest.parent / entry).resolve()
        if PLUGINS.resolve() in candidate.parents:
            files.append(candidate)
    for path in files:
        path.unlink(missing_ok=True)
    states = _states()
    states.pop(plugin_id, None)
    _state_file().write_text(json.dumps(states, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"deleted": plugin_id}


def run(plugin_id: str, payload: dict, *, db_path=None) -> dict:
    plugin = get_plugin(plugin_id)
    if plugin is None:
        raise ValueError("Расширение не найдено.")
    if not plugin.get("valid"):
        raise ValueError("Расширение содержит ошибки манифеста.")
    if not plugin.get("enabled", True):
        raise ValueError("Расширение отключено.")
    if not plugin.get("runnable"):
        raise ValueError("У этого расширения нет доступного обработчика.")
    if plugin.get("type") == "transform":
        if "read:documents" not in plugin.get("permissions", []):
            raise ValueError("Расширению не разрешена обработка документов.")
        text = str(payload.get("text") or "")
        if not text.strip():
            raise ValueError("Нужен текст документа.")
        manifest = PLUGINS / plugin["path"]
        wasm_path = (manifest.parent / str(plugin.get("entry") or "")).resolve()
        if PLUGINS.resolve() not in wasm_path.parents:
            raise ValueError("Файл расширения вне каталога plugins.")
        result = wasm_plugins.run(wasm_path, text)
        return {
            "plugin_id": plugin_id,
            "filename": "kardon-normalized.txt",
            "content_type": "text/plain; charset=utf-8",
            "content": result["content"],
            "input_bytes": result["input_bytes"],
            "output_bytes": result["output_bytes"],
            "sha256": result["sha256"],
            "sandbox": "wasmtime",
            "fuel": result["fuel"],
        }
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
