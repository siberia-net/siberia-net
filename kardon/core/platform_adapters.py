"""Simple information adapter contract for KARDON.

Adapters only transform imported information (tables, reports) into KARDON
equipment/production/expense records. They never control physical devices.
Built-in adapters reuse the table-import pipeline; custom adapters are small JSON
mapping files stored in ``data/platform/adapters`` (no executable code).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from kardon.core import platform as pf

BUILTIN_ADAPTERS: dict[str, dict[str, Any]] = {
    "equipment-register": {
        "id": "equipment-register",
        "title": "Реестр оборудования (универсальный)",
        "description": "Импорт CSV/JSON/XLSX с колонками external_id, name, category, manufacturer, model, serial, inventory_no, acquired_at, responsible, location.",
        "entity": "equipment",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "fields": ["name", "external_id", "category", "manufacturer", "model", "serial", "inventory_no", "acquired_at", "responsible", "location", "notes"],
    },
    "production-log": {
        "id": "production-log",
        "title": "Журнал производственных записей",
        "description": "Импорт производственных записей (посев, уборка, надои, яйцо, привес и др.) из таблиц.",
        "entity": "production",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "fields": ["title", "record_date", "kind", "quantity", "unit", "value_rub", "description", "external_id", "department_id", "field_id"],
    },
    "expense-report": {
        "id": "expense-report",
        "title": "Отчёт расходов",
        "description": "Импорт расходов с категориями и суммами.",
        "entity": "expense",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "fields": ["title", "record_date", "value_rub", "category", "description", "external_id"],
    },
}


def _custom_dir() -> Path:
    path = pf.data_dir() / "platform" / "adapters"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _all_custom() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in sorted(_custom_dir().glob("*.json")):
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(spec, dict) and spec.get("id"):
            spec["custom"] = True
            items.append(spec)
    return items


def list_adapters() -> dict[str, Any]:
    items = [dict(value, custom=False) for value in BUILTIN_ADAPTERS.values()] + _all_custom()
    return {
        "schema": "kardon.adapters/1.0",
        "items": items,
        "contract": {
            "id": "уникальный идентификатор",
            "title": "название для пользователя",
            "entity": "equipment | production | expense",
            "extensions": ["csv", "json", "xlsx"],
            "mapping": {"целевое_поле_KARDON": "колонка_источника"},
            "fields": "список целевых полей",
        },
        "boundary": "Адаптеры импортируют только хозяйственные сведения. Управление физическими аппаратами, полётами и исполнительными механизмами не поддерживается.",
    }


def _find(adapter_id: str) -> dict[str, Any]:
    for item in [dict(value, custom=False) for value in BUILTIN_ADAPTERS.values()] + _all_custom():
        if item.get("id") == adapter_id:
            return item
    raise LookupError("Адаптер не найден.")


def register_adapter(payload: dict[str, Any]) -> dict[str, Any]:
    adapter_id = re.sub(r"[^a-z0-9_-]+", "-", str(payload.get("id") or payload.get("title") or "").lower()).strip("-")
    if not adapter_id:
        raise ValueError("Укажите id или название адаптера.")
    if adapter_id in BUILTIN_ADAPTERS:
        raise ValueError("Нельзя переопределить встроенный адаптер.")
    entity = str(payload.get("entity") or "equipment")
    if entity not in {"equipment", "production", "expense"}:
        raise ValueError("Адаптер поддерживает entity: equipment, production, expense.")
    extensions = payload.get("extensions") or [".csv", ".json", ".xlsx"]
    if not isinstance(extensions, list):
        raise ValueError("extensions должен быть массивом.")
    extensions = [ext if str(ext).startswith(".") else "." + str(ext) for ext in extensions if str(ext).strip()]
    mapping = payload.get("mapping") if isinstance(payload.get("mapping"), dict) else {}
    spec = {
        "id": adapter_id,
        "title": str(payload.get("title") or adapter_id)[:160],
        "description": str(payload.get("description") or "")[:1000],
        "entity": entity,
        "extensions": extensions,
        "mapping": {str(k): str(v) for k, v in mapping.items() if str(k).strip() and str(v).strip()},
        "fields": list(payload.get("fields") or list(mapping.keys())) if isinstance(payload.get("fields") or [], list) else list(mapping.keys()),
    }
    safe = re.sub(r"[^a-z0-9_-]+", "-", adapter_id)
    path = _custom_dir() / f"{safe}.json"
    path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    return spec


def delete_adapter(adapter_id: str) -> dict[str, Any]:
    if adapter_id in BUILTIN_ADAPTERS:
        raise ValueError("Встроенный адаптер нельзя удалить.")
    for path in _custom_dir().glob("*.json"):
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if spec.get("id") == adapter_id:
            path.unlink()
            return {"ok": True}
    raise LookupError("Адаптер не найден.")


def preview_adapter(enterprise_id: str, adapter_id: str, filename: str, content: bytes) -> dict[str, Any]:
    adapter = _find(adapter_id)
    suffix = Path(filename).suffix.lower()
    if suffix not in adapter.get("extensions", []):
        raise ValueError(f"Адаптер {adapter['id']} не принимает файлы {suffix}.")
    preview = pf.preview_table_import(enterprise_id, str(adapter["entity"]), filename, content)
    mapping = dict(preview["suggested_mapping"])
    for target, source in (adapter.get("mapping") or {}).items():
        if source in preview["columns"]:
            mapping[source] = target
    preview["suggested_mapping"] = mapping
    preview["adapter"] = {"id": adapter["id"], "title": adapter["title"], "entity": adapter["entity"], "mapping": adapter.get("mapping") or {}}
    preview["explanation"] = "Какие колонки источника станут полями KARDON: " + (", ".join(f"{src} → {dst}" for src, dst in mapping.items() if dst) or "сопоставление не задано")
    return preview


def apply_adapter(enterprise_id: str, adapter_id: str, filename: str, content: bytes, mapping_override: dict[str, str] | None = None, actor: str = "") -> dict[str, Any]:
    preview = preview_adapter(enterprise_id, adapter_id, filename, content)
    mapping = dict(preview["suggested_mapping"])
    if mapping_override:
        mapping.update({str(k): str(v) for k, v in mapping_override.items() if v})
    result = pf.confirm_table_import(enterprise_id, str(preview["adapter"]["entity"]), filename, content, mapping)
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event(enterprise_id, "import", "info", f"Импорт через адаптер {preview['adapter']['title']}", f"{filename}; создано {result.get('created', result.get('rows', 0))}", actor)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "adapter": preview["adapter"], "mapping": mapping, "result": result}
