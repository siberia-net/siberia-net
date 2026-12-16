"""Universal information adapter contract for KARDON Foundation.

Adapters transform imported tables/reports into KARDON equipment, production
or expense records. They never control physical devices. Built-in adapters
reuse the table-import pipeline; custom adapters are JSON mapping files stored
in ``data/platform/adapters`` (no executable code).
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from kardon.core import platform as pf

ALLOWED_FIELDS: dict[str, list[str]] = {
    "equipment": ["external_id", "name", "category", "manufacturer", "model", "serial", "inventory_no", "acquired_at", "responsible", "location", "notes", "department_id"],
    "production": ["external_id", "title", "record_date", "kind", "quantity", "unit", "value_rub", "description", "responsible", "department_id", "field_id"],
    "expense": ["external_id", "title", "record_date", "value_rub", "category", "description", "responsible", "department_id"],
}

BUILTIN_ADAPTERS: dict[str, dict[str, Any]] = {
    "equipment-register": {
        "id": "equipment-register",
        "schema_version": "1.0",
        "title": "Реестр оборудования (универсальный)",
        "description": "Импорт CSV/JSON/XLSX с колонками external_id, name, category, manufacturer, model, serial, inventory_no, acquired_at, responsible, location.",
        "entity": "equipment",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "required_fields": ["name"],
        "unit_map": {},
        "fields": ALLOWED_FIELDS["equipment"],
    },
    "production-log": {
        "id": "production-log",
        "schema_version": "1.0",
        "title": "Журнал производственных записей",
        "description": "Импорт производственных записей (посев, уборка, надои, яйцо, привес и др.) из таблиц.",
        "entity": "production",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "required_fields": ["title"],
        "unit_map": {},
        "fields": ALLOWED_FIELDS["production"],
    },
    "expense-report": {
        "id": "expense-report",
        "schema_version": "1.0",
        "title": "Отчёт расходов",
        "description": "Импорт расходов с категориями и суммами.",
        "entity": "expense",
        "extensions": [".csv", ".json", ".xlsx"],
        "mapping": {},
        "required_fields": ["title", "value_rub"],
        "unit_map": {},
        "fields": ALLOWED_FIELDS["expense"],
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
        "schema": "kardon.adapters/1.1",
        "items": items,
        "contract": {
            "id": "уникальный идентификатор",
            "schema_version": "версия схемы адаптера (1.0)",
            "title": "название для пользователя",
            "entity": "equipment | production | expense",
            "extensions": ["csv", "json", "xlsx"],
            "mapping": {"целевое_поле_KARDON": "колонка_источника"},
            "required_fields": ["обязательные поля KARDON"],
            "unit_map": {"поле": ["допустимые единицы"]},
            "fields": "список целевых полей",
        },
        "fields_by_entity": ALLOWED_FIELDS,
        "boundary": "Адаптеры импортируют только хозяйственные сведения. Управление физическими аппаратами, полётами и исполнительными механизмами не поддерживается.",
    }


def _find(adapter_id: str) -> dict[str, Any]:
    for item in [dict(value, custom=False) for value in BUILTIN_ADAPTERS.values()] + _all_custom():
        if item.get("id") == adapter_id:
            return item
    raise LookupError("Адаптер не найден.")


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def normalize_name(value: Any) -> str:
    """Canonical comparison form; original user text is never overwritten."""
    text = _normalize_text(value).lower().replace("ё", "е")
    text = re.sub(r"[«»\"'„“”]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def register_adapter(payload: dict[str, Any]) -> dict[str, Any]:
    adapter_id = re.sub(r"[^a-z0-9_-]+", "-", str(payload.get("id") or payload.get("title") or "").lower()).strip("-")
    if not adapter_id:
        raise ValueError("Укажите id или название адаптера.")
    if adapter_id in BUILTIN_ADAPTERS:
        raise ValueError("Нельзя переопределить встроенный адаптер.")
    entity = str(payload.get("entity") or "equipment")
    if entity not in ALLOWED_FIELDS:
        raise ValueError("Адаптер поддерживает entity: equipment, production, expense.")
    extensions = payload.get("extensions") or [".csv", ".json", ".xlsx"]
    if not isinstance(extensions, list):
        raise ValueError("extensions должен быть массивом.")
    extensions = [ext if str(ext).startswith(".") else "." + str(ext) for ext in extensions if str(ext).strip()]
    mapping = payload.get("mapping") if isinstance(payload.get("mapping"), dict) else {}
    clean_mapping = {str(k): str(v) for k, v in mapping.items() if str(k).strip() and str(v).strip()}
    unknown = [target for target in clean_mapping if target not in ALLOWED_FIELDS[entity]]
    if unknown:
        raise ValueError("Неизвестные поля для " + entity + ": " + ", ".join(unknown[:8]))
    required = payload.get("required_fields")
    required_fields = [str(item) for item in (required if isinstance(required, list) else ["name" if entity == "equipment" else "title"]) if str(item) in ALLOWED_FIELDS[entity]]
    unit_map = payload.get("unit_map") if isinstance(payload.get("unit_map"), dict) else {}
    clean_units = {str(k): [str(u).strip() for u in v if str(u).strip()] for k, v in unit_map.items() if isinstance(v, list) and k in ALLOWED_FIELDS[entity]}
    spec = {
        "id": adapter_id,
        "schema_version": str(payload.get("schema_version") or "1.0")[:20],
        "title": str(payload.get("title") or adapter_id)[:160],
        "description": str(payload.get("description") or "")[:1000],
        "entity": entity,
        "extensions": extensions,
        "mapping": clean_mapping,
        "required_fields": required_fields,
        "unit_map": clean_units,
        "fields": [field for field in (payload.get("fields") if isinstance(payload.get("fields"), list) else list(clean_mapping.keys())) if field in ALLOWED_FIELDS[entity]],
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


def _existing_keys(enterprise_id: str, entity: str) -> set[str]:
    keys: set[str] = set()
    try:
        with pf.get_db() as (db, mode):
            if entity == "equipment":
                rows = pf._q(db, "SELECT external_id, inventory_no FROM platform_equipment WHERE enterprise_id = ?", (enterprise_id,))
            elif entity == "production":
                rows = pf._q(db, "SELECT external_id, title FROM platform_production_records WHERE enterprise_id = ? AND kind != 'expense'", (enterprise_id,))
            else:
                rows = pf._q(db, "SELECT external_id, title FROM platform_production_records WHERE enterprise_id = ? AND kind = 'expense'", (enterprise_id,))
            for row in rows:
                for value in row.values():
                    if value and str(value).strip():
                        keys.add(normalize_name(value))
    except Exception:  # noqa: BLE001
        pass
    return keys


def preview_adapter(enterprise_id: str, adapter_id: str, filename: str, content: bytes, mapping_override: dict[str, str] | None = None) -> dict[str, Any]:
    adapter = _find(adapter_id)
    suffix = Path(filename).suffix.lower()
    if suffix not in adapter.get("extensions", []):
        raise ValueError(f"Адаптер {adapter['id']} не принимает файлы {suffix}.")
    entity = str(adapter["entity"])
    preview = pf.preview_table_import(enterprise_id, entity, filename, content)
    mapping = dict(preview["suggested_mapping"])
    for target, source in (adapter.get("mapping") or {}).items():
        if source in preview["columns"]:
            mapping[source] = target
    if mapping_override:
        mapping.update({str(k): str(v) for k, v in mapping_override.items() if v})
    preview["suggested_mapping"] = mapping
    # Validate source rows with the current mapping.
    columns, rows = pf.parse_tabular(filename, content, entity)
    existing = _existing_keys(enterprise_id, entity)
    required = list(adapter.get("required_fields") or [])
    unit_map = adapter.get("unit_map") or {}
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    normalized_rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    dup_existing = 0
    dup_in_file = 0
    for index, raw in enumerate(rows, start=2):
        row: dict[str, Any] = {}
        for source, target in mapping.items():
            if target and target in ALLOWED_FIELDS[entity] and source in raw and raw[source] not in (None, ""):
                row[target] = _normalize_text(raw[source])
        if entity == "equipment" and row.get("category"):
            row["category"] = str(row["category"]).strip().lower()
        original_name = row.get("name") or row.get("title") or ""
        if original_name:
            row["normalized_name"] = normalize_name(original_name)
        for field in required:
            if not row.get(field):
                errors.append({"row": index, "field": field, "message": f"Не заполнено обязательное поле {field}"})
        for field, allowed_units in unit_map.items():
            if field in row and allowed_units and row[field] and row[field] not in allowed_units:
                errors.append({"row": index, "field": field, "message": f"Единица «{row[field]}» недопустима; ожидается: {', '.join(allowed_units)}"})
        key = normalize_name(row.get("external_id") or row.get("inventory_no") or "")
        if key and entity == "equipment":
            if key in existing:
                dup_existing += 1
                warnings.append({"row": index, "field": "external_id", "message": "Дубль существующей записи — импорт пропустит строку"})
            elif key in seen:
                dup_in_file += 1
                errors.append({"row": index, "field": "external_id", "message": "Повтор external_id внутри файла"})
            seen.add(key)
        if row.get("external_id") and entity != "equipment":
            ext = normalize_name(row["external_id"])
            if ext in existing:
                dup_existing += 1
                warnings.append({"row": index, "field": "external_id", "message": "Дубль существующей записи — импорт пропустит строку"})
            elif ext in seen:
                dup_in_file += 1
                errors.append({"row": index, "field": "external_id", "message": "Повтор external_id внутри файла"})
            seen.add(ext)
        normalized_rows.append(row)
    preview["adapter"] = {"id": adapter["id"], "schema_version": adapter.get("schema_version") or "1.0", "title": adapter["title"], "entity": entity, "mapping": adapter.get("mapping") or {}, "required_fields": required}
    preview["explanation"] = "Какие колонки источника станут полями KARDON: " + (", ".join(f"{src} → {dst}" for src, dst in mapping.items() if dst) or "сопоставление не задано")
    preview["validation"] = {
        "rows_total": len(rows),
        "valid_rows": max(0, len(rows) - len({int(e["row"]) for e in errors})),
        "error_count": len(errors),
        "errors": errors[:50],
        "warnings": warnings[:50],
        "duplicates_existing": dup_existing,
        "duplicates_in_file": dup_in_file,
        "normalized_preview": normalized_rows[:5],
        "normalization": "Пробелы/неразрывные пробелы нормализуются; исходные названия сохраняются; сравнение названий без регистра/кавычек/ё.",
    }
    return preview


def apply_adapter(enterprise_id: str, adapter_id: str, filename: str, content: bytes, mapping_override: dict[str, str] | None = None, actor: str = "") -> dict[str, Any]:
    preview = preview_adapter(enterprise_id, adapter_id, filename, content, mapping_override=mapping_override)
    validation = preview["validation"]
    if validation["error_count"] > 0:
        first = "; ".join(f"строка {item['row']}: {item['message']}" for item in validation["errors"][:3])
        raise ValueError(f"Проверка адаптера не пройдена ({validation['error_count']} ошибок): {first}")
    mapping = preview["suggested_mapping"]
    result = pf.confirm_table_import(enterprise_id, str(preview["adapter"]["entity"]), filename, content, mapping)
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event(enterprise_id, "import", "info", f"Импорт через адаптер {preview['adapter']['title']}", f"{filename}; создано {result.get('created', result.get('rows', 0))}; дублей существующих: {validation['duplicates_existing']}", actor)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "adapter": preview["adapter"], "mapping": mapping, "validation": validation, "result": result}


def export_normalized(enterprise_id: str, entity: str, format: str = "json") -> tuple[bytes, str, str]:
    if entity == "equipment":
        rows = []
        for item in pf.list_equipment(enterprise_id):
            rows.append({
                "external_id": item.get("external_id") or item["id"], "name": item["name"], "normalized_name": normalize_name(item["name"]),
                "category": item.get("category"), "manufacturer": item.get("manufacturer"), "model": item.get("model"), "serial": item.get("serial"),
                "inventory_no": item.get("inventory_no"), "acquired_at": item.get("acquired_at"), "responsible": item.get("responsible"),
                "location": item.get("location"), "notes": item.get("notes"), "source": item.get("source") or "kardon",
            })
    elif entity in {"production", "expense"}:
        rows = []
        for item in pf.list_production(enterprise_id, kind="expense" if entity == "expense" else "", limit=2000):
            if entity == "production" and item.get("kind") == "expense":
                continue
            rows.append({
                "external_id": item.get("external_id") or item["id"], "title": item["title"], "normalized_title": normalize_name(item["title"]),
                "record_date": item.get("record_date"), "kind": item.get("kind"), "quantity": item.get("quantity"), "unit": item.get("unit"),
                "value_rub": item.get("value_rub"), "description": item.get("description"), "responsible": item.get("responsible"),
                "department_id": item.get("department_id"), "field_id": item.get("field_id"), "category": (item.get("meta") or {}).get("category") if entity == "expense" else None,
                "source": item.get("source") or "kardon",
            })
    else:
        raise ValueError("Экспорт адаптеров поддерживает entity: equipment, production, expense.")
    payload = {"schema": "kardon.normalized/1.0", "entity": entity, "exported_at": pf.now_iso(), "rows_total": len(rows), "rows": rows, "note": "Нормализованные информационные записи KARDON; исходные пользовательские названия сохранены, normalized_* — только ключ сравнения."}
    if format == "csv":
        buffer = io.StringIO()
        if rows:
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()), delimiter=";")
            writer.writeheader()
            for row in rows:
                writer.writerow({k: ("" if v is None else v) for k, v in row.items()})
        return ("\ufeff" + buffer.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", f"kardon-normalized-{entity}.csv"
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8", f"kardon-normalized-{entity}.json"
