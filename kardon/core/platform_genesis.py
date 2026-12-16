"""KARDON 3.0 Genesis extensions: knowledge core, BOX operations, export archive, batch import."""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kardon.core import platform as pf

MAX_BATCH_FILES = 100
MAX_BATCH_BYTES = 120 * 1024 * 1024
TABULAR_SUFFIXES = {".csv", ".json", ".xlsx"}
DOC_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".txt", ".csv"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def log_event(enterprise_id: str, category: str, level: str, title: str, detail: str = "", actor: str = "") -> dict[str, Any]:
    event = {
        "id": pf._new_id("evt"),
        "enterprise_id": enterprise_id[:80],
        "category": category[:40],
        "level": level[:20],
        "title": title[:240],
        "detail": detail[:2000],
        "actor": actor[:160],
        "created_at": _now(),
    }
    with pf.get_db() as (db, mode):
        pf._x(db, "INSERT INTO platform_system_events (id, enterprise_id, category, level, title, detail, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (event["id"], event["enterprise_id"], event["category"], event["level"], event["title"], event["detail"], event["actor"], event["created_at"]))
    return event


def list_events(enterprise_id: str = "", limit: int = 100) -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        if enterprise_id:
            rows = pf._q(db, "SELECT * FROM platform_system_events WHERE enterprise_id = ? OR enterprise_id = '' ORDER BY created_at DESC LIMIT ?", (enterprise_id, max(1, min(500, limit))))
        else:
            rows = pf._q(db, "SELECT * FROM platform_system_events ORDER BY created_at DESC LIMIT ?", (max(1, min(500, limit)),))
    return {"items": rows, "total": len(rows)}


# ------------------------------------------------------------ backups / restore


def set_backup_schedule(payload: dict[str, Any]) -> dict[str, Any]:
    cfg = pf.load_config()
    interval = max(1, min(24 * 30, int(payload.get("interval_hours") or 24)))
    keep = max(1, min(100, int(payload.get("keep") or 10)))
    schedule = {"enabled": bool(payload.get("enabled", False)), "interval_hours": interval, "keep": keep}
    cfg["backup_schedule"] = schedule
    pf.save_config(cfg)
    log_event("", "box", "info", "Расписание резервного копирования изменено", json.dumps(schedule, ensure_ascii=False))
    return {"ok": True, "schedule": schedule}


def maybe_run_scheduled_backup() -> dict[str, Any] | None:
    cfg = pf.load_config()
    schedule = cfg.get("backup_schedule") or {}
    if not schedule.get("enabled"):
        return None
    backups_dir = pf.data_dir() / "backups"
    latest = max((p.stat().st_mtime for p in backups_dir.glob("*.zip")), default=0) if backups_dir.exists() else 0
    interval = max(1, int(schedule.get("interval_hours") or 24)) * 3600
    if latest and (datetime.now(UTC).timestamp() - latest) < interval:
        return None
    result = pf.backup_data(note="Автоматическая резервная копия по расписанию BOX")
    keep = max(1, int(schedule.get("keep") or 10))
    zips = sorted(backups_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in zips[keep:]:
        try:
            old.unlink()
        except OSError:
            pass
    log_event("", "box", "info", "Создана автоматическая резервная копия", result["name"])
    return result


def _backup_path(name: str) -> Path:
    safe = Path(str(name)).name
    if not safe or safe != str(name):
        raise ValueError("Недопустимое имя резервной копии.")
    path = pf.data_dir() / "backups" / safe
    if not path.is_file():
        raise LookupError("Резервная копия не найдена.")
    return path


def verify_backup(name: str) -> dict[str, Any]:
    path = _backup_path(name)
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            bad: list[str] = []
            checked = 0
            for rel, meta in (manifest.get("files") or {}).items():
                try:
                    data = archive.read(rel)
                except KeyError:
                    bad.append(f"нет файла {rel}")
                    continue
                checked += 1
                if pf.sha256_bytes(data) != meta.get("sha256"):
                    bad.append(f"не совпал SHA-256 {rel}")
            if "platform-backup.json" in archive.namelist():
                json.loads(archive.read("platform-backup.json").decode("utf-8"))
            else:
                bad.append("нет platform-backup.json")
        return {"ok": not bad, "name": path.name, "checked_files": checked, "errors": bad[:20], "sha256": pf.sha256_file(path), "bytes": path.stat().st_size}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "name": path.name, "errors": [str(exc)[:240]], "checked_files": 0}


def restore_backup_new_enterprise(name: str, new_name: str = "", source_enterprise_id: str = "", actor: str = "") -> dict[str, Any]:
    """Restore enterprise data from backup into a NEW enterprise without touching existing rows."""
    path = _backup_path(name)
    with zipfile.ZipFile(path) as archive:
        payload = json.loads(archive.read("platform-backup.json").decode("utf-8"))
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        tables: dict[str, list[dict[str, Any]]] = payload.get("tables") or {}
        enterprises = tables.get("platform_enterprises") or []
        source = next((e for e in enterprises if e.get("id") == source_enterprise_id), None) if source_enterprise_id else None
        if source is None and enterprises:
            source = next((e for e in enterprises if not int(e.get("is_demo") or 0)), enterprises[0])
        if not source:
            raise ValueError("В резервной копии не найдено предприятие.")
        src_id = str(source["id"])
        restored = pf.create_enterprise({"name": new_name or f"{source.get('name')} (восстановлено)", "description": source.get("description") or "", "region": source.get("region") or "", "profile": source.get("profile") or "mixed"})
        new_eid = str(restored["id"])
        id_map: dict[str, str] = {src_id: new_eid}
        restored_dir = pf.data_dir() / "restored" / new_eid
        restored_dir.mkdir(parents=True, exist_ok=True)
        extracted_names: dict[str, Path] = {}
        for member in archive.namelist():
            if member.startswith("platform/") and not member.endswith("/"):
                target = restored_dir / Path(member).name
                target.write_bytes(archive.read(member))
                extracted_names[target.name] = target
    tables_order = [
        ("platform_departments", "dep"), ("platform_land_parcels", "par"), ("platform_fields", "fld"),
        ("platform_equipment", "eqp"), ("platform_maintenance", "mnt"), ("platform_metrics", "met"),
        ("platform_incidents", "inc"), ("platform_state_history", "sth"), ("platform_production_records", "prd"),
        ("platform_observations", "obs"), ("platform_memory_entries", "mem"), ("platform_memory_links", "mlk"),
        ("platform_memory_history", "mhs"), ("platform_documents", "pdoc"), ("platform_notifications", "ntf"),
        ("platform_table_imports", "imp"), ("platform_exchange_journal", "exj"), ("platform_exchange_profiles", "xpr"),
        ("platform_import_jobs", "impj"), ("platform_1c_stand", "st1"), ("platform_demo_ops", "dop"),
        ("platform_entity_links", "elnk"),
    ]
    counts: dict[str, int] = {}
    with pf.get_db() as (db, mode):
        eq_old_ids = {str(row["id"]) for row in tables.get("platform_equipment") or [] if str(row.get("enterprise_id") or "") == src_id}
        mem_old_ids = {str(row["id"]) for row in tables.get("platform_memory_entries") or [] if str(row.get("enterprise_id") or "") == src_id}
        for table, prefix in tables_order:
            rows = tables.get(table) or []
            selected: list[dict[str, Any]] = []
            for row in rows:
                if "enterprise_id" in row:
                    if str(row.get("enterprise_id") or "") != src_id:
                        continue
                elif table in {"platform_maintenance", "platform_metrics", "platform_incidents", "platform_state_history", "platform_demo_ops"}:
                    if str(row.get("equipment_id") or "") not in eq_old_ids:
                        continue
                elif table in {"platform_memory_links", "platform_memory_history"}:
                    if str(row.get("entry_id") or "") not in mem_old_ids:
                        continue
                else:
                    continue
                selected.append(row)
            for row in selected:
                old_id = str(row.get("id") or "")
                new_id = pf._new_id(prefix)
                if old_id:
                    id_map[old_id] = new_id
            copied = 0
            for row in selected:
                item = dict(row)
                if "id" in item:
                    item["id"] = id_map.get(str(item["id"]), pf._new_id(prefix))
                if "enterprise_id" in item:
                    item["enterprise_id"] = new_eid
                for key in ("department_id", "parcel_id", "field_id", "equipment_id", "entry_id", "incident_id", "source_document_id", "document_id"):
                    if item.get(key) and str(item[key]) in id_map:
                        item[key] = id_map[str(item[key])]
                if table == "platform_memory_links" and item.get("entity_id") in id_map:
                    item["entity_id"] = id_map[str(item["entity_id"])]
                for key in ("linked_json",):
                    if key in item and item[key]:
                        links = pf._json(item[key], [])
                        for link in links if isinstance(links, list) else []:
                            if isinstance(link, dict) and link.get("entity_id") in id_map:
                                link["entity_id"] = id_map[str(link["entity_id"])]
                        item[key] = pf._dump(links)
                if table == "platform_documents":
                    old_path = str(item.get("file_path") or "")
                    fname = Path(old_path).name if old_path else ""
                    if fname and fname in extracted_names:
                        item["file_path"] = str(extracted_names[fname])
                    item["import_job_id"] = ""
                if "import_job_id" in item and item["import_job_id"]:
                    item["import_job_id"] = id_map.get(str(item["import_job_id"]), "")
                if table == "platform_import_jobs" and item.get("created_ids_json"):
                    ids = pf._json(item["created_ids_json"], [])
                    item["created_ids_json"] = pf._dump([id_map.get(str(i), str(i)) for i in ids] if isinstance(ids, list) else [])
                columns = list(item.keys())
                placeholders = ",".join("?" for _ in columns)
                cols_sql = ",".join(columns)
                try:
                    pf._x(db, f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders})", tuple(item[col] for col in columns))
                    copied += 1
                except Exception:  # noqa: BLE001
                    # Ignore optional tables/columns unavailable in older schemas; core data remains intact.
                    continue
            counts[table] = copied
    log_event(new_eid, "box", "info", "Восстановление из резервной копии в новое предприятие", f"{path.name} → {new_eid}; таблиц: {sum(counts.values())}", actor)
    return {"ok": True, "enterprise_id": new_eid, "name": restored["name"], "source_backup": path.name, "manifest_created_at": manifest.get("created_at") or "", "tables": counts, "total": sum(counts.values()), "note": "Данные восстановлены в новое предприятие; существующие предприятия и рабочая база не перезаписывались."}


# ------------------------------------------------------------ portability archive


def export_bundle(enterprise_id: str) -> tuple[bytes, str]:
    from kardon.version import __version__

    data = pf.export_platform(enterprise_id)
    enterprise = data.get("enterprise") or {}
    buffer = io.BytesIO()
    files: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        archive.writestr("open-farm.json", content)
        files["open-farm.json"] = {"sha256": pf.sha256_bytes(content), "bytes": len(content)}
        for doc in data.get("documents") or []:
            doc_id = str(doc.get("id") or "")
            path = pf.document_file(doc_id)
            if not path:
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            rel = f"documents/{doc_id}/{path.name}"
            archive.writestr(rel, raw)
            files[rel] = {"sha256": pf.sha256_bytes(raw), "bytes": len(raw)}
        for obs in data.get("observations") or []:
            obs_id = str(obs.get("id") or "")
            path = pf.observation_image(obs_id)
            if not path:
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            rel = f"observations/{obs_id}{path.suffix or '.jpg'}"
            archive.writestr(rel, raw)
            files[rel] = {"sha256": pf.sha256_bytes(raw), "bytes": len(raw)}
        readme = (
            "KARDON Open Farm Archive 1.0\n\n"
            "open-farm.json содержит структурированные данные предприятия (schema kardon.open-farm/1.0).\n"
            "documents/ — оригиналы документов, observations/ — изображения наблюдений.\n"
            "manifest.json содержит SHA-256 каждого файла и версию схемы. Архив можно читать любым ZIP/JSON инструментом без KARDON.\n"
            "Данные экспортированы из локальной установки KARDON; учебные записи помечены is_demo/synthetic.\n"
        )
        archive.writestr("README.txt", readme.encode("utf-8"))
        files["README.txt"] = {"sha256": pf.sha256_bytes(readme.encode("utf-8")), "bytes": len(readme.encode("utf-8"))}
        manifest = {
            "schema": "kardon.farm-archive/1.0",
            "version": __version__,
            "created_at": _now(),
            "enterprise": {"id": enterprise.get("id"), "name": enterprise.get("name"), "profile": enterprise.get("profile") or "mixed", "is_demo": bool(enterprise.get("is_demo"))},
            "files": files,
            "files_count": len(files),
            "note": "Открытый архив предприятия: JSON + оригиналы документов и изображений, контрольные суммы SHA-256.",
        }
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "-", str(enterprise.get("name") or "farm")).strip("-") or "farm"
    filename = f"kardon-farm-archive-{safe_name}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.zip"
    log_event(enterprise_id, "export", "info", "Экспортирован полный архив предприятия", f"{filename}; файлов: {len(files)}")
    return buffer.getvalue(), filename


# ------------------------------------------------------------------ global search


def _matches(text: Any, q: str) -> bool:
    return q in str(text or "").lower()


def global_search(enterprise_id: str, query: str, limit: int = 40) -> dict[str, Any]:
    q = query.strip().lower()
    if not q:
        return {"query": "", "items": [], "groups": {}, "total": 0}
    items: list[dict[str, Any]] = []
    with pf.get_db() as (db, mode):
        for row in pf._q(db, "SELECT id, name, crop, area_ha, department_id, parcel_id FROM platform_fields WHERE enterprise_id = ?", (enterprise_id,)):
            if _matches(f"{row['name']} {row.get('crop') or ''} {row.get('area_ha')}", q):
                items.append({"type": "field", "type_label": "Поле", "id": row["id"], "title": row["name"], "subtitle": f"{row.get('crop') or '—'} · {row.get('area_ha') or 0} га", "date": "", "section": "land", "tab": "fields", "item": row["id"]})
        for row in pf._q(db, "SELECT id, name, area_ha, status, purpose, description, history_notes FROM platform_land_parcels WHERE enterprise_id = ?", (enterprise_id,)):
            if _matches(f"{row['name']} {row.get('status') or ''} {row.get('purpose') or ''} {row.get('description') or ''} {row.get('history_notes') or ''}", q):
                items.append({"type": "parcel", "type_label": "Земельный участок", "id": row["id"], "title": row["name"], "subtitle": f"{row.get('area_ha') or 0} га · {row.get('status') or ''}", "date": "", "section": "land", "tab": "parcels", "item": row["id"]})
        for row in pf._q(db, "SELECT id, name, kind, head FROM platform_departments WHERE enterprise_id = ?", (enterprise_id,)):
            if _matches(f"{row['name']} {row.get('kind') or ''} {row.get('head') or ''}", q):
                items.append({"type": "department", "type_label": "Подразделение", "id": row["id"], "title": row["name"], "subtitle": f"{row.get('kind') or ''} · {row.get('head') or '—'}", "date": "", "section": "farm", "tab": "", "item": row["id"]})
        for row in pf._q(db, "SELECT id, name, category, manufacturer, model, inventory_no, serial, location FROM platform_equipment WHERE enterprise_id = ?", (enterprise_id,)):
            if _matches(f"{row['name']} {row.get('manufacturer') or ''} {row.get('model') or ''} {row.get('inventory_no') or ''} {row.get('serial') or ''} {row.get('location') or ''} {row.get('category') or ''}", q):
                items.append({"type": "equipment", "type_label": "Оборудование", "id": row["id"], "title": row["name"], "subtitle": f"{row.get('manufacturer') or '—'} · {row.get('inventory_no') or row.get('serial') or ''}", "date": "", "section": "equipment", "tab": "", "item": row["id"]})
        docs = pf.list_documents(enterprise_id)
        for row in docs:
            if _matches(f"{row.get('title', '')} {row.get('filename', '')} {row.get('ocr_text', '')} {row.get('source', '')}", q):
                items.append({"type": "document", "type_label": "Документ", "id": row["id"], "title": row.get("title") or row.get("filename") or "Документ", "subtitle": f"{row.get('doc_date') or ''} · {row.get('source') or ''}", "date": row.get("doc_date") or row.get("created_at") or "", "section": "memory", "tab": "documents", "item": row["id"]})
        mem = pf.list_memory(enterprise_id, query=q, status="all", limit=min(30, max(10, limit)))
        for row in mem["items"]:
            items.append({"type": "memory", "type_label": "Запись памяти", "id": row["id"], "title": row["title"], "subtitle": f"{row.get('kind_label') or ''} · {row.get('author') or '—'} · {row.get('observed_at') or ''}", "date": row.get("observed_at") or "", "section": "memory", "tab": "entries", "item": row["id"]})
        records = pf._q(db, "SELECT id, title, kind, record_date, description, responsible, department_id, field_id FROM platform_production_records WHERE enterprise_id = ? ORDER BY record_date DESC LIMIT 600", (enterprise_id,))
        for row in records:
            if _matches(f"{row['title']} {row.get('kind') or ''} {row.get('description') or ''} {row.get('responsible') or ''}", q):
                items.append({"type": "production", "type_label": "Производственная запись", "id": row["id"], "title": row["title"], "subtitle": f"{row.get('record_date') or ''} · {row.get('kind') or ''}", "date": row.get("record_date") or "", "section": "production", "tab": "", "item": row["id"]})
        demo = pf._q(db, "SELECT is_demo FROM platform_enterprises WHERE id = ?", (enterprise_id,))
        if demo and not int(demo[0].get("is_demo") or 0):
            try:
                from kardon.core import terrain as terrain_store

                for row in terrain_store.list_models():
                    if _matches(f"{row.get('name', '')} {row.get('source', '')} {row.get('filename', '')} {row.get('format', '')}", q):
                        points = row.get("points")
                        items.append({
                            "type": "terrain",
                            "type_label": "3D-съёмка",
                            "id": row["id"],
                            "title": row.get("name") or row.get("filename") or "3D-съёмка",
                            "subtitle": f"{str(row.get('format') or '').upper()} · {points or '—'} тт. · общая библиотека",
                            "date": row.get("imported_at") or "",
                            "section": "land",
                            "tab": "terrain",
                            "item": row["id"],
                        })
            except Exception:  # noqa: BLE001 - shared library is optional in search
                pass
    # De-duplicate, rank exact-title matches first, keep bounded result.
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in items:
        key = (item["type"], item["id"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    unique.sort(key=lambda it: (0 if q in str(it.get("title") or "").lower() else 1, str(it.get("date") or ""), it["type_label"]), reverse=False)
    groups: dict[str, int] = {}
    for item in unique:
        groups[item["type"]] = groups.get(item["type"], 0) + 1
    return {"query": query, "items": unique[:limit], "groups": groups, "total": len(unique)}


# --------------------------------------------------------------- object context


def object_context(entity_type: str, entity_id: str) -> dict[str, Any]:
    timeline: list[dict[str, Any]] = []
    with pf.get_db() as (db, mode):
        if entity_type == "field":
            base = pf.get_field(entity_id)
            if not base:
                raise LookupError("Поле не найдено.")
            enterprise_id = str(base["enterprise_id"])
            dept_id = str(base.get("department_id") or "")
        elif entity_type == "equipment":
            base = pf.get_equipment(entity_id)
            if not base:
                raise LookupError("Оборудование не найдено.")
            enterprise_id = str(base["enterprise_id"])
            dept_id = str(base.get("department_id") or "")
        elif entity_type == "parcel":
            base = pf.get_parcel(entity_id)
            if not base:
                raise LookupError("Земельный участок не найден.")
            enterprise_id = str(base["enterprise_id"])
            dept_id = ""
        elif entity_type == "department":
            rows = pf._q(db, "SELECT * FROM platform_departments WHERE id = ?", (entity_id,))
            if not rows:
                raise LookupError("Подразделение не найдено.")
            base = rows[0]
            enterprise_id = str(base["enterprise_id"])
            dept_id = entity_id
        else:
            raise ValueError("Тип объекта: field, equipment, parcel или department.")
        linked_memory = pf._memory_for_entity(db, entity_type, entity_id)
        if entity_type == "department":
            linked_memory = [m for m in pf.list_memory(enterprise_id, status="all", limit=500)["items"] if any(link.get("entity_type") == "department" and link.get("entity_id") == entity_id for link in m.get("links") or [])]
        for mem in linked_memory:
            timeline.append({"date": mem.get("observed_at") or mem.get("created_at") or "", "kind": "memory", "kind_label": mem.get("kind_label") or "Память", "title": mem.get("title") or "", "detail": (mem.get("body") or "")[:280], "source_id": mem.get("id"), "route": {"section": "memory", "tab": "entries", "item": mem.get("id")}})
        docs = pf._list_documents_for(db, entity_type, entity_id)
        for doc in docs:
            timeline.append({"date": doc.get("doc_date") or doc.get("created_at") or "", "kind": "document", "kind_label": "Документ", "title": doc.get("title") or "", "detail": f"{(doc.get('ocr_text') or '')[:200]}", "source_id": doc.get("id"), "route": {"section": "memory", "tab": "documents", "item": doc.get("id")}})
        if entity_type == "field":
            obs_rows = pf._q(db, "SELECT * FROM platform_observations WHERE field_id = ? ORDER BY observed_at DESC", (entity_id,))
            for obs in obs_rows:
                timeline.append({"date": obs.get("observed_at") or "", "kind": "observation", "kind_label": "Наблюдение", "title": obs.get("title") or "", "detail": f"проверка: {obs.get('review_status')}", "source_id": obs.get("id"), "route": {"section": "production", "tab": "crop", "item": ""}})
            prod_rows = pf._q(db, "SELECT * FROM platform_production_records WHERE field_id = ? ORDER BY record_date DESC LIMIT 200", (entity_id,))
            for rec in prod_rows:
                timeline.append({"date": rec.get("record_date") or "", "kind": "production", "kind_label": "Производство", "title": rec.get("title") or "", "detail": f"{rec.get('quantity') or 0} {rec.get('unit') or ''} · {rec.get('value_rub') or 0} ₽", "source_id": rec.get("id"), "route": {"section": "production", "tab": "", "item": ""}})
        if entity_type == "equipment":
            for item in base.get("maintenance") or []:
                timeline.append({"date": item.get("date") or "", "kind": "maintenance", "kind_label": "Обслуживание", "title": f"{item.get('kind') or 'ТО'}: {item.get('description') or ''}", "detail": f"{item.get('cost') or 0} ₽ · {item.get('responsible') or ''}", "source_id": item.get("id"), "route": {"section": "equipment", "tab": "", "item": entity_id}})
            for inc in (base.get("health") or {}).get("incidents") or []:
                timeline.append({"date": inc.get("date") or "", "kind": "incident", "kind_label": "Инцидент", "title": inc.get("title") or "", "detail": f"{inc.get('verification_status') or ''} · {inc.get('conclusion') or ''}", "source_id": inc.get("id"), "route": {"section": "equipment", "tab": "", "item": entity_id}})
        if entity_type == "department":
            for row in pf._q(db, "SELECT * FROM platform_production_records WHERE department_id = ? ORDER BY record_date DESC LIMIT 200", (entity_id,)):
                timeline.append({"date": row.get("record_date") or "", "kind": "production", "kind_label": "Производство", "title": row.get("title") or "", "detail": f"{row.get('quantity') or 0} {row.get('unit') or ''}", "source_id": row.get("id"), "route": {"section": "production", "tab": "", "item": ""}})
        if entity_type == "parcel":
            for obs in base.get("observations") or []:
                timeline.append({"date": obs.get("observed_at") or "", "kind": "observation", "kind_label": "Наблюдение", "title": obs.get("title") or "", "detail": f"проверка: {obs.get('review_status')}", "source_id": obs.get("id"), "route": {"section": "land", "tab": "parcels", "item": entity_id}})
    timeline.sort(key=lambda it: str(it.get("date") or ""), reverse=True)
    counts: dict[str, int] = {}
    for ev in timeline:
        counts[ev["kind"]] = counts.get(ev["kind"], 0) + 1
    return {"entity_type": entity_type, "entity_id": entity_id, "enterprise_id": enterprise_id, "department_id": dept_id, "timeline": timeline, "counts": counts, "total": len(timeline)}


# ----------------------------------------------------------------- knowledge handover


def _department_entity_ids(db: Any, enterprise_id: str, department_id: str) -> tuple[set[str], set[str]]:
    fields = pf._q(db, "SELECT id FROM platform_fields WHERE enterprise_id = ? AND department_id = ?", (enterprise_id, department_id))
    equips = pf._q(db, "SELECT id FROM platform_equipment WHERE enterprise_id = ? AND department_id = ?", (enterprise_id, department_id))
    return {str(r["id"]) for r in fields}, {str(r["id"]) for r in equips}


def onboarding_pack(enterprise_id: str, department_id: str = "", title: str = "") -> dict[str, Any]:
    enterprise = pf.get_enterprise(enterprise_id)
    if not enterprise:
        raise LookupError("Предприятие не найдено.")
    with pf.get_db() as (db, mode):
        departments = pf._q(db, "SELECT * FROM platform_departments WHERE enterprise_id = ? ORDER BY name", (enterprise_id,))
        if department_id:
            departments = [d for d in departments if str(d["id"]) == department_id]
            if not departments:
                raise LookupError("Подразделение не найдено.")
        dept_ids = {str(d["id"]) for d in departments}
        fields = [f for f in pf.list_fields(enterprise_id) if not dept_ids or str(f.get("department_id") or "") in dept_ids]
        equipment = [e for e in pf.list_equipment(enterprise_id) if not dept_ids or str(e.get("department_id") or "") in dept_ids]
        entity_ids = {str(f["id"]) for f in fields} | {str(e["id"]) for e in equipment}
        all_memory = pf.list_memory(enterprise_id, status="active", limit=500)["items"]
        memory = []
        for mem in all_memory:
            links = mem.get("links") or []
            if not dept_ids or not links or any(str(link.get("entity_id") or "") in entity_ids or str(link.get("entity_id") or "") in dept_ids for link in links):
                memory.append(mem)
        docs = pf.list_documents(enterprise_id)
        if dept_ids:
            relevant_docs = []
            for doc in docs:
                links = doc.get("linked") or []
                if not links or any(str(link.get("entity_id") or "") in entity_ids or str(link.get("entity_id") or "") in dept_ids for link in links):
                    relevant_docs.append(doc)
            docs = relevant_docs
        observations = [o for o in pf.list_observations(enterprise_id, limit=200) if not dept_ids or str(o.get("department_id") or "") in dept_ids or str(o.get("field_id") or "") in entity_ids]
        incidents = [i for i in pf._q(db, "SELECT i.*, e.name AS equipment_name, e.department_id FROM platform_incidents i JOIN platform_equipment e ON e.id = i.equipment_id WHERE e.enterprise_id = ? ORDER BY i.date DESC", (enterprise_id,)) if not dept_ids or str(i.get("department_id") or "") in dept_ids]
        production = [r for r in pf.list_production(enterprise_id, limit=500) if not dept_ids or str(r.get("department_id") or "") in dept_ids or str(r.get("field_id") or "") in entity_ids]
        parcel_missing = [p for p in pf.list_parcels(enterprise_id) if p.get("missing")]
    important = [m for m in memory if m.get("kind") in {"confirmed_fact", "decision", "recommendation"}][:25]
    recent_observations = observations[:15]
    open_questions = [m for m in memory if m.get("kind") == "assumption"][:20] + [o for o in observations if o.get("review_status") == "pending"][:10]
    confirmed_recommendations = [m for m in memory if m.get("kind") == "recommendation" and m.get("status") == "active"][:20]
    repeated: dict[str, dict[str, Any]] = {}
    for inc in incidents:
        key = str(inc.get("title") or "Инцидент")
        slot = repeated.setdefault(key, {"title": key, "count": 0, "equipment": inc.get("equipment_name") or "", "last_date": inc.get("date") or ""})
        slot["count"] += 1
        if str(inc.get("date") or "") > str(slot.get("last_date") or ""):
            slot["last_date"] = inc.get("date") or ""
    repeated_problems = sorted([v for v in repeated.values() if v["count"] >= 2], key=lambda x: x["count"], reverse=True)
    contacts: list[dict[str, str]] = []
    for dep in departments:
        if dep.get("head"):
            contacts.append({"role": "Руководитель подразделения", "name": str(dep["head"]), "object": str(dep["name"])})
    for eq in equipment:
        if eq.get("responsible") and not any(c["name"] == eq["responsible"] for c in contacts):
            contacts.append({"role": "Ответственный за оборудование", "name": str(eq["responsible"]), "object": str(eq["name"])})
    for mem in memory:
        if mem.get("author") and not any(c["name"] == mem["author"] for c in contacts):
            contacts.append({"role": "Автор записей памяти", "name": str(mem["author"]), "object": ""})
    pack_title = title or f"Передача опыта: {enterprise['name']}" + (f" · {departments[0]['name']}" if department_id and departments else "")
    data = {
        "schema": "kardon.handover/1.0",
        "generated_at": _now(),
        "title": pack_title,
        "enterprise": {"id": enterprise_id, "name": enterprise["name"], "profile": enterprise.get("profile") or "mixed"},
        "departments": departments,
        "objects": {"fields": fields[:30], "equipment": [{k: v for k, v in e.items() if k not in {"metrics", "maintenance", "health"}} for e in equipment[:40]]},
        "important_history": [{k: m.get(k) for k in ("id", "title", "kind", "kind_label", "body", "author", "observed_at", "tags")} for m in important],
        "repeated_problems": repeated_problems,
        "recent_observations": [{k: o.get(k) for k in ("id", "title", "observed_at", "review_status", "kind")} for o in recent_observations],
        "open_questions": [{"title": m.get("title"), "body": m.get("body"), "author": m.get("author"), "observed_at": m.get("observed_at"), "kind": "assumption"} for m in open_questions if "title" in m],
        "documents": [{"id": d.get("id"), "title": d.get("title"), "doc_date": d.get("doc_date"), "source": d.get("source")} for d in docs[:30]],
        "contacts": contacts[:30],
        "confirmed_recommendations": [{"title": m.get("title"), "body": m.get("body"), "author": m.get("author"), "observed_at": m.get("observed_at")} for m in confirmed_recommendations],
        "recent_production": [{"title": r.get("title"), "date": r.get("record_date"), "kind": r.get("kind"), "quantity": r.get("quantity"), "unit": r.get("unit")} for r in production[:20]],
        "parcels_missing": [{"name": p.get("name"), "missing": p.get("missing")} for p in parcel_missing[:10]],
        "note": "Подборка построена только на сохранённых записях, документах и наблюдениях предприятия. Неподтверждённые предположения явно отделены от подтверждённых фактов и рекомендаций.",
    }
    return data


def onboarding_pack_pdf(enterprise_id: str, department_id: str = "", title: str = "") -> bytes:
    data = onboarding_pack(enterprise_id, department_id, title)
    sections: list[tuple[str, list[str]]] = []
    sections.append(("Основные объекты", [f"Поле: {f['name']} · {f.get('crop') or '—'} · {f.get('area_ha') or 0} га" for f in data["objects"]["fields"]] + [f"Оборудование: {e['name']} · {e.get('category_label') or e.get('category') or ''}" for e in data["objects"]["equipment"]] or ["Объекты не добавлены."]))
    sections.append(("Важные исторические записи", [f"{m.get('observed_at') or ''} · {m.get('kind_label') or m.get('kind')}: {m.get('title')} — {(m.get('body') or '')[:220]} ({m.get('author') or '—'})" for m in data["important_history"]] or ["Сохранённых записей пока нет."]))
    sections.append(("Повторяющиеся проблемы", [f"{p['title']} · {p['count']} раз · {p['equipment']} · последняя {p['last_date']}" for p in data["repeated_problems"]] or ["Повторяющиеся инциденты не зарегистрированы."]))
    sections.append(("Последние наблюдения", [f"{o.get('observed_at') or ''} · {o.get('title')} · проверка: {o.get('review_status')}" for o in data["recent_observations"]] or ["Наблюдений нет."]))
    sections.append(("Незавершённые вопросы и предположения", [f"{q.get('observed_at') or ''} · {q.get('title')} — {(q.get('body') or '')[:180]} ({q.get('author') or '—'})" for q in data["open_questions"]] or ["Открытых вопросов не зафиксировано."]))
    sections.append(("Подтверждённые рекомендации и решения", [f"{r.get('observed_at') or ''} · {r.get('title')} — {(r.get('body') or '')[:200]} ({r.get('author') or '—'})" for r in data["confirmed_recommendations"]] or ["Подтверждённых рекомендаций нет; KARDON не генерирует рекомендации самостоятельно."]))
    sections.append(("Документы", [f"{d.get('doc_date') or ''} · {d.get('title')}" for d in data["documents"]] or ["Документы не привязаны."]))
    sections.append(("Ответственные специалисты", [f"{c['name']} · {c['role']}" + (f" · {c['object']}" if c.get("object") else "") for c in data["contacts"]] or ["Контакты не указаны."]))
    sections.append(("Ограничения", [data["note"], "Подборка не заменяет инструктаж и проверку специалистом; устаревшие сведения могут требовать подтверждения."]))
    return pf.build_platform_pdf(data["title"], f"{data['enterprise']['name']} · KARDON 3.0 · подборка знаний", sections)


# ------------------------------------------------------------ land economics


def _f(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(str(value).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return default


def parcel_economics(parcel_id: str) -> dict[str, Any]:
    parcel = pf.get_parcel(parcel_id)
    if not parcel:
        raise LookupError("Земельный участок не найден.")
    area = max(0.0, _f(parcel.get("area_ha")))
    costs = parcel.get("cost_assumptions") or {}
    development_cost = pf._sum_costs(costs)
    econ = parcel.get("economics") or {}
    purchase = max(0.0, _f(econ.get("purchase_rub")))
    lease_per_ha = max(0.0, _f(econ.get("lease_rub_ha")))
    yield_t = max(0.0, _f(econ.get("yield_t_ha")))
    price = max(0.0, _f(econ.get("price_rub_t")))
    prod_per_ha = max(0.0, _f(econ.get("production_cost_rub_ha")))
    horizon = max(1, int(_f(econ.get("horizon_years"), 5)))
    lease_total = lease_per_ha * area
    gross = area * yield_t * price
    prod_cost = area * prod_per_ha
    margin = gross - prod_cost - lease_total
    investment = development_cost + purchase
    per_ha = round(investment / area, 2) if area > 0 else 0.0
    payback = round(investment / margin, 2) if margin > 0 and investment > 0 else None

    def scenario(ymult: float = 1.0, pmult: float = 1.0, cmult: float = 1.0) -> dict[str, Any]:
        g = gross * ymult * pmult
        c = prod_cost * cmult + lease_total
        m = g - c
        return {"gross_rub": round(g, 2), "costs_rub": round(c, 2), "margin_rub": round(m, 2), "margin_delta_rub": round(m - margin, 2)}

    sensitivity = {
        "yield_minus20": scenario(ymult=0.8),
        "yield_plus20": scenario(ymult=1.2),
        "price_minus20": scenario(pmult=0.8),
        "price_plus20": scenario(pmult=1.2),
        "costs_plus20": scenario(cmult=1.2),
        "combined_minus20": scenario(ymult=0.8, pmult=0.8, cmult=1.2),
    }
    structure = []
    for key, value in costs.items():
        if key in {"note", "currency"}:
            continue
        val = _f(value)
        if val:
            structure.append({"item": key, "amount_rub": round(val, 2), "share_percent": round(val / development_cost * 100, 1) if development_cost > 0 else 0})
    structure.sort(key=lambda x: x["amount_rub"], reverse=True)
    warnings = ["Предварительная оценка по введённым пользователем допущениям; не является рыночной стоимостью земли или инвестиционной рекомендацией."]
    if area <= 0:
        warnings.append("Не указана площадь участка.")
    if not econ:
        warnings.append("Экономические допущения не заполнены: урожайность, цена и затраты приняты нулевыми.")
    if missing := parcel.get("missing"):
        warnings.append("Недостающие сведения требуют обследования: " + "; ".join(str(x) for x in missing[:4]))
    return {
        "parcel_id": parcel_id,
        "name": parcel.get("name"),
        "area_ha": area,
        "status": parcel.get("status"),
        "development_cost_rub": round(development_cost, 2),
        "purchase_rub": round(purchase, 2),
        "total_investment_rub": round(investment, 2),
        "investment_per_ha_rub": per_ha,
        "lease_total_rub": round(lease_total, 2),
        "assumptions": {"yield_t_ha": yield_t, "price_rub_t": price, "production_cost_rub_ha": prod_per_ha, "lease_rub_ha": lease_per_ha, "purchase_rub": purchase, "horizon_years": horizon},
        "annual": {"gross_revenue_rub": round(gross, 2), "production_cost_rub": round(prod_cost, 2), "lease_rub": round(lease_total, 2), "margin_rub": round(margin, 2), "margin_per_ha_rub": round(margin / area, 2) if area > 0 else 0.0},
        "simple_payback_years": payback,
        "horizon_years": horizon,
        "cost_structure": structure,
        "sensitivity": sensitivity,
        "warnings": warnings,
        "note": "Чувствительность показывает изменение годовой маржи при отклонении допущений на ±20%; это не прогноз и не гарантия результата.",
    }


def compare_parcels(enterprise_id: str, parcel_ids: list[str] | None = None) -> dict[str, Any]:
    parcels = pf.list_parcels(enterprise_id)
    if parcel_ids:
        wanted = set(parcel_ids)
        parcels = [p for p in parcels if p["id"] in wanted]
    results = [parcel_economics(p["id"]) for p in parcels]
    for item in results:
        item["investment_per_ha_rub"] = round(item["investment_per_ha_rub"], 2)
    ranked = sorted(results, key=lambda x: (x["simple_payback_years"] is None, x["simple_payback_years"] or 10**9, x["investment_per_ha_rub"]))
    return {"schema": "kardon.land-economics/1.0", "items": results, "ranking": [r["parcel_id"] for r in ranked], "count": len(results), "note": "Сравнение основано на редактируемых допущениях каждого участка; проверяйте исходные поля и недостающие сведения."}


# --------------------------------------------------------- duplicate knowledge


def duplicate_candidates(enterprise_id: str) -> dict[str, Any]:
    result: list[dict[str, Any]] = []
    docs = pf.list_documents(enterprise_id)
    by_sha: dict[str, list[dict[str, Any]]] = {}
    for doc in docs:
        sha = str(doc.get("sha256") or "")
        if sha:
            by_sha.setdefault(sha, []).append(doc)
    for sha, items in by_sha.items():
        if len(items) > 1:
            result.append({"kind": "documents", "reason": "Одинаковый SHA-256", "sha256": sha, "items": [{"id": d["id"], "title": d.get("title"), "doc_date": d.get("doc_date"), "filename": d.get("filename")} for d in items]})
    memory = pf.list_memory(enterprise_id, status="all", limit=500)["items"]

    def tokens(text: str) -> set[str]:
        return {t for t in re.findall(r"[a-zа-яё0-9]{3,}", text.lower()) if t not in {"это", "для", "или", "при", "как", "что", "учебный", "учебная", "учебное"}}

    for i in range(len(memory)):
        a = memory[i]
        ta = tokens(f"{a.get('title', '')} {a.get('body', '')}")
        if len(ta) < 2:
            continue
        for j in range(i + 1, len(memory)):
            b = memory[j]
            tb = tokens(f"{b.get('title', '')} {b.get('body', '')}")
            if len(tb) < 2:
                continue
            if str(a.get("title") or "").strip().lower() == str(b.get("title") or "").strip().lower():
                score = 1.0
            else:
                union = ta | tb
                score = len(ta & tb) / len(union) if union else 0.0
            if score >= 0.68:
                result.append({"kind": "memory", "reason": "Похожий текст (совпадение токенов)", "score": round(score, 2), "items": [{"id": m["id"], "title": m.get("title"), "kind": m.get("kind"), "observed_at": m.get("observed_at"), "author": m.get("author")} for m in (a, b)]})
    try:
        result.extend(_duplicate_observations(enterprise_id))
    except Exception:  # noqa: BLE001
        pass
    return {"schema": "kardon.duplicates/1.0", "items": result, "count": len(result), "note": "Кандидаты в дубликаты только показываются пользователю; автоматического удаления нет."}


def _duplicate_observations(enterprise_id: str) -> list[dict[str, Any]]:
    observations = pf.list_observations(enterprise_id, limit=500)
    by_hash: dict[str, list[dict[str, Any]]] = {}
    for obs in observations:
        path = obs.get("image_path")
        if path and Path(path).is_file():
            sha = pf.sha256_file(Path(path))
            by_hash.setdefault(sha, []).append(obs)
    out = []
    for sha, items in by_hash.items():
        if len(items) > 1:
            out.append({"kind": "observations", "reason": "Одинаковое изображение (SHA-256)", "sha256": sha, "items": [{"id": o["id"], "title": o.get("title"), "observed_at": o.get("observed_at")} for o in items]})
    return out


# ------------------------------------------------------------- batch import/cancel


def _expand_batch(files: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    expanded: list[tuple[str, bytes]] = []
    total = 0
    for filename, content in files:
        safe = Path(filename or "file").name
        if safe.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as archive:
                    for info in archive.infolist():
                        if info.is_dir():
                            continue
                        name = Path(info.filename).name
                        if not name or name.startswith("."):
                            continue
                        raw = archive.read(info)
                        total += len(raw)
                        if len(expanded) >= MAX_BATCH_FILES or total > MAX_BATCH_BYTES:
                            raise ValueError("Пакет превышает ограничение: 100 файлов или 120 МБ.")
                        expanded.append((name, raw))
            except zipfile.BadZipFile as exc:
                raise ValueError(f"Повреждённый ZIP-архив: {safe}") from exc
        else:
            total += len(content)
            if total > MAX_BATCH_BYTES:
                raise ValueError("Пакет превышает ограничение 120 МБ.")
            expanded.append((safe, content))
    if not expanded:
        raise ValueError("Не передано ни одного файла.")
    if len(expanded) > MAX_BATCH_FILES:
        raise ValueError("В пакете больше 100 файлов.")
    return expanded


def batch_import_preview(enterprise_id: str, files: list[tuple[str, bytes]], mode: str = "documents", ocr: bool = True) -> dict[str, Any]:
    items = _expand_batch(files)
    with pf.get_db() as (db, mode_db):
        pf._require_enterprise(db, enterprise_id)
        existing_rows = pf._q(db, "SELECT sha256, title, filename FROM platform_documents WHERE enterprise_id = ? AND sha256 != ''", (enterprise_id,))
        existing = {str(r["sha256"]): str(r.get("title") or r.get("filename") or "") for r in existing_rows}
    seen: dict[str, str] = {}
    report = []
    new_count = 0
    dup_count = 0
    for filename, content in items:
        sha = pf.sha256_bytes(content)
        suffix = Path(filename).suffix.lower()
        duplicate_reason = ""
        if sha in existing:
            duplicate_reason = f"Совпадает с документом «{existing[sha]}» (SHA-256)"
        elif sha in seen:
            duplicate_reason = f"Дубликат внутри пакета: {seen[sha]}"
        else:
            seen[sha] = filename
        if duplicate_reason:
            dup_count += 1
        else:
            new_count += 1
        entry: dict[str, Any] = {"filename": filename, "size": len(content), "sha256": sha, "suffix": suffix, "duplicate": bool(duplicate_reason), "duplicate_reason": duplicate_reason, "kind": "tabular" if suffix in TABULAR_SUFFIXES else ("document" if suffix in DOC_SUFFIXES else "unsupported")}
        if suffix in TABULAR_SUFFIXES and not duplicate_reason:
            try:
                cols, rows = pf.parse_tabular(filename, content, "equipment")
                entry["structure"] = {"columns": cols, "rows": len(rows), "sample": rows[:3]}
            except Exception as exc:  # noqa: BLE001
                entry["structure"] = {"error": str(exc)[:180]}
        elif suffix == ".pdf":
            entry["structure"] = {"type": "PDF", "note": "Текст будет распознан через существующий OCR при подтверждении."}
        report.append(entry)
    with pf.get_db() as (db, mode_db):
        rows = pf._q(db, "SELECT id, title, sha256 FROM platform_documents WHERE enterprise_id = ? AND sha256 != ''", (enterprise_id,))
    warnings = []
    unsupported = [r["filename"] for r in report if r["kind"] == "unsupported"]
    if unsupported:
        warnings.append("Неподдерживаемые файлы будут пропущены: " + ", ".join(unsupported[:8]))
    if dup_count:
        warnings.append(f"Найдено дублей: {dup_count}; они не будут импортированы повторно.")
    return {"schema": "kardon.batch-preview/1.0", "mode": mode, "files_total": len(report), "new": new_count, "duplicates": dup_count, "items": report, "warnings": warnings, "note": "Проверьте отчёт перед подтверждением. Оригиналы пользователя не изменяются; существующие документы с тем же SHA-256 пропускаются."}


def batch_import_confirm(enterprise_id: str, files: list[tuple[str, bytes]], mode: str = "documents", ocr: bool = True, actor: str = "") -> dict[str, Any]:
    items = _expand_batch(files)
    preview = batch_import_preview(enterprise_id, files, mode, ocr)
    job_id = pf._new_id("impj")
    report: list[dict[str, Any]] = []
    created_ids: list[str] = []
    skipped = 0
    created = 0
    mode = mode if mode in {"documents", "equipment", "production", "expense"} else "documents"
    if mode != "documents":
        for filename, content in items:
            suffix = Path(filename).suffix.lower()
            if suffix not in TABULAR_SUFFIXES:
                report.append({"filename": filename, "status": "skipped", "reason": "Для табличного режима поддерживаются CSV, JSON, XLSX."})
                skipped += 1
                continue
            try:
                pv = pf.preview_table_import(enterprise_id, mode, filename, content)
                mapping = pv["suggested_mapping"]
                result = pf.confirm_table_import(enterprise_id, mode, filename, content, mapping)
                created += int(result.get("created", result.get("rows", 0)))
                ids = result.get("created_ids") or []
                created_ids.extend(str(i) for i in ids)
                skipped += int(result.get("skipped", 0))
                report.append({"filename": filename, "status": "imported", "rows": result.get("rows", 0), "created": result.get("created", 0), "skipped": result.get("skipped", 0), "job_id": result.get("job_id")})
            except Exception as exc:  # noqa: BLE001
                report.append({"filename": filename, "status": "error", "error": str(exc)[:200]})
                skipped += 1
    else:
        from kardon.core import documents as docs_mod

        dest_dir = pf.media_dir() / "documents"
        dest_dir.mkdir(parents=True, exist_ok=True)
        for filename, content in items:
            suffix = Path(filename).suffix.lower()
            if suffix not in DOC_SUFFIXES:
                report.append({"filename": filename, "status": "skipped", "reason": "Неподдерживаемый формат документа."})
                skipped += 1
                continue
            sha = pf.sha256_bytes(content)
            try:
                with pf.get_db() as (db, mode_db):
                    existing = pf._q(db, "SELECT id, title FROM platform_documents WHERE enterprise_id = ? AND sha256 = ? LIMIT 1", (enterprise_id, sha))
                if existing:
                    report.append({"filename": filename, "status": "duplicate", "reason": f"Документ уже есть: {existing[0].get('title')}"})
                    skipped += 1
                    continue
                dest = dest_dir / f"{sha[:16]}-{Path(filename).name}"
                dest.write_bytes(content)
                text = ""
                engine = ""
                if suffix == ".txt":
                    text = content.decode("utf-8", errors="replace")
                    engine = "text"
                elif suffix == ".csv":
                    text = content.decode("utf-8-sig", errors="replace")
                    engine = "csv"
                elif ocr and suffix in {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}:
                    try:
                        ingested = docs_mod.ingest(pf.data_dir(), dest, title=filename, run_ocr=True, ocr_limit=2, filename=filename)
                        text = str(ingested.get("text") or "")
                        engine = str(ingested.get("engine") or "rapidocr")
                    except Exception as exc:  # noqa: BLE001
                        engine = "ocr-error"
                        text = ""
                        report.append({"filename": filename, "status": "ocr-error", "error": str(exc)[:200]})
                doc = pf.add_document(enterprise_id, {"title": filename, "filename": filename, "file_path": str(dest), "source": "batch-import", "doc_date": pf.now_iso()[:10], "ocr_text": text, "engine": engine, "status": "recognized" if text else "new", "import_job_id": job_id, "material_id": ""}, dest)
                created += 1
                created_ids.append(str(doc["id"]))
                report.append({"filename": filename, "status": "imported", "document_id": doc["id"], "engine": engine, "text_chars": len(text), "sha256": sha})
            except Exception as exc:  # noqa: BLE001
                report.append({"filename": filename, "status": "error", "error": str(exc)[:200]})
                skipped += 1
    report_data = {"schema": "kardon.import-report/1.0", "mode": mode, "files_total": len(items), "created": created, "skipped": skipped, "items": report, "preview_summary": {"new": preview["new"], "duplicates": preview["duplicates"]}}
    with pf.get_db() as (db, mode_db):
        pf._x(db, "INSERT INTO platform_import_jobs (id, enterprise_id, kind, filename, status, report_json, created_ids_json, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (job_id, enterprise_id, f"batch:{mode}", f"{len(items)} файлов", "applied", pf._dump(report_data), pf._dump(created_ids), actor[:160], _now()))
        pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (pf._new_id("exj"), enterprise_id, "import", mode, "batch", "historical", "applied", created, f"Пакетный импорт: создано {created}, пропущено {skipped}.", pf.sha256_bytes(pf._dump([it["sha256"] for it in preview["items"]]).encode("utf-8")), _now()))
    log_event(enterprise_id, "import", "info" if not skipped else "warning", "Пакетный импорт", f"{len(items)} файлов; создано {created}, пропущено {skipped}", actor)
    return {"ok": True, "job_id": job_id, "mode": mode, "created": created, "skipped": skipped, "created_ids": created_ids, "report": report_data, "note": "Пакет можно отменить без удаления исходных файлов пользователя; уже созданные записи будут удалены."}


def list_import_jobs(enterprise_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_import_jobs WHERE enterprise_id = ? ORDER BY created_at DESC LIMIT ?", (enterprise_id, max(1, min(200, limit))))
    for row in rows:
        row["report"] = pf._json(row.pop("report_json", None), {})
        row["created_ids"] = pf._json(row.pop("created_ids_json", None), [])
    return rows


def cancel_import_job(job_id: str, enterprise_id: str, actor: str = "") -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_import_jobs WHERE id = ? AND enterprise_id = ?", (job_id, enterprise_id))
        if not rows:
            raise LookupError("Пакет импорта не найден.")
        job = rows[0]
        if job["status"] == "cancelled":
            return {"ok": True, "already_cancelled": True, "job_id": job_id}
        kind = str(job.get("kind") or "batch:documents")
        created_ids = pf._json(job.get("created_ids_json"), [])
        deleted = 0
        if kind == "batch:documents":
            for doc_id in created_ids:
                doc_rows = pf._q(db, "SELECT * FROM platform_documents WHERE id = ?", (str(doc_id),))
                if doc_rows:
                    path = Path(str(doc_rows[0].get("file_path") or ""))
                    try:
                        if path.is_file() and pf.media_dir() in path.resolve().parents:
                            path.unlink()
                    except OSError:
                        pass
                    pf._x(db, "DELETE FROM platform_documents WHERE id = ?", (str(doc_id),))
                    deleted += 1
        elif kind == "batch:equipment":
            for eq_id in created_ids:
                for table in ("platform_metrics", "platform_incidents", "platform_state_history", "platform_maintenance", "platform_demo_ops"):
                    pf._x(db, f"DELETE FROM {table} WHERE equipment_id = ?", (str(eq_id),))
                pf._x(db, "DELETE FROM platform_equipment WHERE id = ?", (str(eq_id),))
                deleted += 1
        elif kind in {"batch:production", "batch:expense"}:
            for rid in created_ids:
                pf._x(db, "DELETE FROM platform_production_records WHERE id = ?", (str(rid),))
                deleted += 1
        else:
            for table, key in (("platform_equipment", "eq"), ("platform_production_records", "prd"), ("platform_documents", "doc")):
                for rid in created_ids:
                    pf._x(db, f"DELETE FROM {table} WHERE id = ?", (str(rid),))
                    deleted += 1
        pf._x(db, "UPDATE platform_import_jobs SET status='cancelled' WHERE id=?", (job_id,))
    log_event(enterprise_id, "import", "info", "Пакет импорта отменён", f"{job_id}; удалено записей: {deleted}", actor)
    return {"ok": True, "job_id": job_id, "deleted": deleted, "note": "Удалены только созданные пакетом записи; исходные файлы пользователя не затронуты."}


# ------------------------------------------------------------ demo scenarios/remove


DEMO_SCENARIOS: dict[str, dict[str, str]] = {
    "mixed": {"label": "Смешанное хозяйство", "profile": "mixed", "description": "Базовое демо KARDON: растениеводство, животноводство, птицеводство, техника, земля и память."},
    "crop": {"label": "Растениеводческое хозяйство", "profile": "crop", "description": "Компактный сценарий: поля, диагностика растений, техника и сезонные записи."},
    "livestock": {"label": "Животноводческий комплекс", "profile": "livestock", "description": "Компактный сценарий: ферма, надои, корма, оборудование и обслуживание."},
    "poultry": {"label": "Птицеводческое предприятие", "profile": "poultry", "description": "Компактный сценарий: птичник, яйцо, привес, корма и клеточная линия."},
    "land": {"label": "Освоение нового участка", "profile": "crop", "description": "Компактный сценарий: два участка под освоение, сметы, экономические допущения и сравнение."},
    "education": {"label": "Научно-образовательное хозяйство", "profile": "education", "description": "Учебное предприятие с объединёнными подразделениями и демонстрационными данными."},
}


def demo_scenarios() -> dict[str, Any]:
    return {"items": [{"id": key, **value} for key, value in DEMO_SCENARIOS.items()], "default": "mixed"}


def remove_demo_data() -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        demo_rows = pf._q(db, "SELECT id, name FROM platform_enterprises WHERE is_demo = 1")
        pf._purge_demo(db, mode)
    return {"ok": True, "removed": len(demo_rows), "note": "Учебные данные удалены; реальные предприятия не затронуты."}


def seed_demo_scenario(scenario: str = "mixed", *, force: bool = False) -> dict[str, Any]:
    scenario = scenario if scenario in DEMO_SCENARIOS else "mixed"
    if scenario == "mixed":
        result = pf.seed_demo(force=force)
        with pf.get_db() as (db, mode):
            pf._x(db, "UPDATE platform_enterprises SET profile='mixed' WHERE id=?", (result["enterprise_id"],))
        result["scenario"] = "mixed"
        return result
    existing = None
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT id, profile FROM platform_enterprises WHERE is_demo = 1 LIMIT 1")
        existing = rows[0] if rows else None
    if existing and not force:
        return {"enterprise_id": existing["id"], "seeded": False, "scenario": scenario}
    with pf.get_db() as (db, mode):
        pf._purge_demo(db, mode)
    profile = DEMO_SCENARIOS[scenario]["profile"]
    ent = pf.create_enterprise({
        "name": f"Учебное хозяйство KARDON: {DEMO_SCENARIOS[scenario]['label']} (демо)",
        "description": DEMO_SCENARIOS[scenario]["description"] + " Все данные синтетические и явно помечены.",
        "region": "Учебный регион · демонстрационные данные",
        "profile": profile,
    })
    eid = ent["id"]
    with pf.get_db() as (db, mode):
        pf._x(db, "UPDATE platform_enterprises SET is_demo = 1 WHERE id = ?", (eid,))
    today = datetime.now(UTC)
    def day(offset: int) -> str:
        return (today - __import__("datetime").timedelta(days=offset)).strftime("%Y-%m-%d")
    def add_mem(title: str, body: str, kind: str, category: str, linked: list[dict[str, str]], author: str = "Учебный специалист (демо)", days: int = 1) -> dict[str, Any]:
        return pf.create_memory(eid, {"title": title, "body": body, "kind": kind, "category": category, "author": author, "observed_at": day(days), "tags": ["демо", "синтетика"], "linked": linked}, actor=author)
    if scenario in {"crop", "education"}:
        crop = pf.create_department(eid, {"name": "Растениеводство (демо)", "kind": "crop", "head": "Учебный агроном (демо)", "notes": "Учебные данные"})
        parcel = pf.create_parcel(eid, {"name": "Северное поле (демо)", "area_ha": 40.0, "status": "used", "purpose": "Пшеница (учебная)", "description": "Синтетический участок.", "history_notes": "Учебная история севооборота.", "geo": {"coordinates_approx": [83.6, 57.1], "feature": {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[83.56, 57.08], [83.64, 57.08], [83.64, 57.12], [83.56, 57.12], [83.56, 57.08]]]}, "properties": {"name": "Северное поле (демо)"}}}, "known": ["Площадь"], "missing": ["Агрохимический анализ"], "cost_assumptions": {"Обследование": 15000}, "economics": {"yield_t_ha": 3.2, "price_rub_t": 14500, "production_cost_rub_ha": 28000, "lease_rub_ha": 2500}})
        field = pf.create_field(eid, {"name": "Поле №1 · Северное (демо)", "department_id": crop["id"], "parcel_id": parcel["id"], "crop": "Пшеница яровая (учебная)", "area_ha": 40.0, "soil": "Чернозём (учебный)"})
        eq = pf.create_equipment(eid, {"name": "Трактор учебный (демо)", "department_id": crop["id"], "category": "ground_machinery", "manufacturer": "Учебный завод", "model": "T-1", "inventory_no": "DEMO-T-1", "source": "demo-seed", "external_id": "demo:crop:tractor", "meta": {"synthetic": True}})
        pf.create_production_record(eid, {"title": "Посев пшеницы (демо)", "kind": "crop_work", "department_id": crop["id"], "field_id": field["id"], "record_date": day(30), "quantity": 40, "unit": "га", "value_rub": 64000, "description": "Учебная запись.", "source": "demo-seed", "responsible": "Учебный агроном (демо)", "meta": {"synthetic": True}})
        pf.create_production_record(eid, {"title": "Уборка пшеницы (учебный объём)", "kind": "harvest", "department_id": crop["id"], "field_id": field["id"], "record_date": day(3), "quantity": 128.0, "unit": "т", "value_rub": 1856000, "description": "Учебный объём.", "source": "demo-seed", "responsible": "Учебный агроном (демо)", "meta": {"synthetic": True}})
        pf.create_production_record(eid, {"title": "Семена и удобрения (демо)", "kind": "expense", "department_id": crop["id"], "record_date": day(25), "value_rub": 96000, "description": "Учебный расход.", "source": "demo-seed", "meta": {"synthetic": True, "category": "Материалы"}})
        add_mem("Переувлажнение после дождей (демо)", "В 2022 году на северном поле после затяжных дождей наблюдалось переувлажнение. Требуется контроль дренажа.", "observation", "field", [{"entity_type": "field", "entity_id": field["id"]}, {"entity_type": "parcel", "entity_id": parcel["id"]}], days=20)
        add_mem("Решение: обследовать дренаж (демо)", "Запланировать проверку дренажной системы перед весенним сезоном.", "decision", "field", [{"entity_type": "field", "entity_id": field["id"]}], days=10)
        add_mem("Проверить влажность (предположение)", "Возможно, требуется дополнительный контроль влажности на пониженных участках.", "assumption", "crop", [{"entity_type": "field", "entity_id": field["id"]}], days=2)
    if scenario in {"livestock", "education"}:
        live = pf.create_department(eid, {"name": "Молочно-товарная ферма (демо)", "kind": "livestock", "head": "Учебный зоотехник (демо)", "notes": "Агрегированные учебные данные"})
        eq = pf.create_equipment(eid, {"name": "Молочный робот учебный (демо)", "department_id": live["id"], "category": "livestock_equipment", "manufacturer": "Учебный производитель", "model": "MR-1", "inventory_no": "DEMO-MR-1", "source": "demo-seed", "external_id": "demo:livestock:milker", "meta": {"synthetic": True}})
        pf.add_metric(eq["id"], {"recorded_at": day(0), "metric": "temperature", "value": 24.0, "unit": "°C", "source": "демо-журнал"})
        for idx, days in enumerate([21, 14, 7, 1]):
            pf.create_production_record(eid, {"title": "Валовой надой молока (учебный агрегат)", "kind": "livestock_milk", "department_id": live["id"], "record_date": day(days), "quantity": 4120 + idx * 35, "unit": "кг/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель.", "source": "demo-seed", "responsible": "Учебный зоотехник (демо)", "meta": {"synthetic": True}})
        pf.create_production_record(eid, {"title": "Корма (учебный расход)", "kind": "expense", "department_id": live["id"], "record_date": day(9), "value_rub": 118000, "description": "Учебный расход.", "source": "demo-seed", "meta": {"synthetic": True, "category": "Корма"}})
        add_mem("Плановое обслуживание робота (демо)", "Учебная запись: проверить датчики температуры и провести обслуживание по регламенту.", "recommendation", "equipment", [{"entity_type": "equipment", "entity_id": eq["id"]}, {"entity_type": "department", "entity_id": live["id"]}], days=5)
        add_mem("Наблюдение за надоем (демо)", "Учебный показатель надоя стабилен в пределах синтетической серии.", "observation", "livestock", [{"entity_type": "department", "entity_id": live["id"]}], days=1)
    if scenario in {"poultry", "education"}:
        poul = pf.create_department(eid, {"name": "Птицефабрика (демо)", "kind": "poultry", "head": "Учебный птицевод (демо)", "notes": "Агрегированные учебные данные"})
        eq = pf.create_equipment(eid, {"name": "Клеточная линия учебная (демо)", "department_id": poul["id"], "category": "poultry_equipment", "manufacturer": "Учебный производитель", "model": "PL-1", "inventory_no": "DEMO-PL-1", "source": "demo-seed", "external_id": "demo:poultry:line", "meta": {"synthetic": True}})
        for idx, days in enumerate([21, 14, 7, 1]):
            pf.create_production_record(eid, {"title": "Сбор яйца (учебный агрегат)", "kind": "poultry_eggs", "department_id": poul["id"], "record_date": day(days), "quantity": 28600 + idx * 210, "unit": "шт/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель.", "source": "demo-seed", "responsible": "Учебный птицевод (демо)", "meta": {"synthetic": True}})
            pf.create_production_record(eid, {"title": "Средний привес птицы (учебный агрегат)", "kind": "poultry_gain", "department_id": poul["id"], "record_date": day(days), "quantity": 62.4 + idx * 0.8, "unit": "г/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель.", "source": "demo-seed", "responsible": "Учебный птицевод (демо)", "meta": {"synthetic": True}})
        pf.create_production_record(eid, {"title": "Корма и содержание птицы (учебный расход)", "kind": "expense", "department_id": poul["id"], "record_date": day(7), "value_rub": 89000, "description": "Учебный расход.", "source": "demo-seed", "meta": {"synthetic": True, "category": "Корма"}})
        add_mem("Контроль микроклимата (демо)", "Учебная запись: следить за температурой и влажностью в птичнике по импортированным показаниям.", "recommendation", "equipment", [{"entity_type": "equipment", "entity_id": eq["id"]}, {"entity_type": "department", "entity_id": poul["id"]}], days=4)
    if scenario == "land":
        p = pf.create_parcel(eid, {"name": "Заливной луг (демо, под освоение)", "area_ha": 14.6, "status": "candidate", "purpose": "Освоение участка", "description": "Учебный залежный участок.", "history_notes": "Не обрабатывался около 6 лет (учебная история).", "geo": {"coordinates_approx": [83.64, 57.12], "feature": {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[83.62, 57.11], [83.66, 57.11], [83.66, 57.13], [83.62, 57.13], [83.62, 57.11]]]}, "properties": {"name": "Заливной луг (учебный участок)"}}}, "assets": ["terrain/field_surface_educational.ply", "satellite/landsat_kansas_crops.jpg"], "known": ["Площадь 14,6 га", "pH 5,4 (одно учебное измерение)"], "missing": ["Полный агрохимический анализ", "Оценка дренажа"], "cost_assumptions": {"Агрохимическое обследование": 28000, "Расчистка и выравнивание": 42000, "Известкование": 36000, "Дискование и посев": 24000}, "economics": {"yield_t_ha": 2.8, "price_rub_t": 18000, "production_cost_rub_ha": 24000, "lease_rub_ha": 2000, "purchase_rub": 1200000, "horizon_years": 7}})
        p2 = pf.create_parcel(eid, {"name": "Южный склон (демо, под освоение)", "area_ha": 22.0, "status": "candidate", "purpose": "Освоение участка", "description": "Учебный участок с известными ограничениями.", "history_notes": "Использовался под картофель (учебная история).", "geo": {"coordinates_approx": [83.7, 57.16], "feature": {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[83.68, 57.15], [83.72, 57.15], [83.72, 57.18], [83.68, 57.18], [83.68, 57.15]]]}, "properties": {"name": "Южный склон (учебный участок)"}}}, "known": ["Площадь 22 га", "Суглинок (учебно)"], "missing": ["Лабораторный анализ почвы", "Уточнение границ"], "cost_assumptions": {"Агрохимическое обследование": 36000, "Дискование": 40000, "Известкование": 52000}, "economics": {"yield_t_ha": 3.4, "price_rub_t": 16000, "production_cost_rub_ha": 29000, "lease_rub_ha": 2600, "purchase_rub": 1900000, "horizon_years": 7}})
        crop = pf.create_department(eid, {"name": "Служба развития земель (демо)", "kind": "crop", "head": "Учебный агроном (демо)"})
        add_mem("История участка «Заливной луг» (демо)", "По учебным записям участок не обрабатывался около 6 лет; ранее использовался под многолетние травы. Сведения требуют проверки.", "observation", "field", [{"entity_type": "parcel", "entity_id": p["id"]}], days=8)
        add_mem("Решение: провести обследование (демо)", "Перед освоением необходимо агрохимическое обследование и оценка дренажа.", "decision", "field", [{"entity_type": "parcel", "entity_id": p["id"]}], days=4)
        add_mem("Проверить южный склон (предположение)", "Возможен риск переувлажнения; требуется уточнение после осмотра.", "assumption", "field", [{"entity_type": "parcel", "entity_id": p2["id"]}], days=2)
    if scenario == "education":
        ent = pf.get_enterprise(eid) or ent
    log_event(eid, "demo", "info", "Создано учебное хозяйство", f"Сценарий: {DEMO_SCENARIOS[scenario]['label']}")
    return {"enterprise_id": eid, "seeded": True, "scenario": scenario, "profile": profile}

# ------------------------------------------------------- Foundation: passport


def enterprise_passport(enterprise_id: str) -> dict[str, Any]:
    """Digital enterprise passport generated only from stored records."""
    from kardon.version import __version__

    overview = pf.enterprise_overview(enterprise_id)
    ent = overview["enterprise"]
    docs = pf.list_documents(enterprise_id)
    memory = pf.list_memory(enterprise_id, status="all", limit=1000)["items"]
    events = list_events(enterprise_id, limit=200)["items"]
    economics = compare_parcels(enterprise_id)
    memory_kinds: dict[str, int] = {}
    for item in memory:
        key = str(item.get("kind") or "other")
        memory_kinds[key] = memory_kinds.get(key, 0) + 1
    equipment = overview["equipment"]
    states = overview["equipment_state_counts"]
    maintenance_total = 0.0
    with pf.get_db() as (db, mode):
        for row in pf._q(db, "SELECT m.cost FROM platform_maintenance m JOIN platform_equipment e ON e.id = m.equipment_id WHERE e.enterprise_id = ?", (enterprise_id,)):
            maintenance_total += pf._num(row.get("cost"))
        records = pf._q(db, "SELECT kind, COUNT(*) AS c, COALESCE(SUM(quantity),0) AS qty, COALESCE(SUM(value_rub),0) AS val FROM platform_production_records WHERE enterprise_id = ? GROUP BY kind", (enterprise_id,))
    return {
        "schema": "kardon.enterprise-passport/1.0",
        "version": __version__,
        "generated_at": _now(),
        "source": "Сформирован автоматически из сохранённых записей KARDON; ручной ввод не требуется.",
        "enterprise": {k: ent.get(k) for k in ("id", "name", "description", "region", "profile", "is_demo", "created_at")},
        "profile": pf.profile_info(str(ent.get("profile") or "mixed")),
        "departments": overview["departments"],
        "land": {
            "fields_count": len(overview["fields"]), "fields_area_ha": round(sum(float(f.get("area_ha") or 0) for f in overview["fields"]), 2),
            "parcels_count": len(overview["parcels"]),
            "parcels": [{"id": p["id"], "name": p["name"], "area_ha": p.get("area_ha"), "status": p.get("status"), "missing_count": len(p.get("missing") or [])} for p in overview["parcels"]],
            "economics": economics,
        },
        "equipment": {"count": len(equipment), "states": states, "items": [{"id": e["id"], "name": e["name"], "category": e.get("category"), "inventory_no": e.get("inventory_no"), "health_state": e.get("health_state"), "health_label": e.get("health_label")} for e in equipment], "maintenance_cost_rub": round(maintenance_total, 2)},
        "production": {"records_total": sum(int(r["c"]) for r in records), "by_kind": [{"kind": r["kind"], "count": int(r["c"]), "quantity": float(r["qty"]), "value_rub": float(r["val"])} for r in records], "expenses": overview["expenses"]},
        "documents": {"count": len(docs), "items": [{"id": d["id"], "title": d["title"], "doc_date": d.get("doc_date"), "source": d.get("source"), "engine": d.get("engine")} for d in docs[:50]]},
        "knowledge": {"memory_total": len(memory), "by_kind": memory_kinds, "active": sum(1 for m in memory if m.get("status") == "active"), "archived": sum(1 for m in memory if m.get("status") == "archived"), "recent": [{"id": m["id"], "title": m["title"], "kind": m.get("kind"), "observed_at": m.get("observed_at"), "author": m.get("author")} for m in memory[:20]]},
        "history": {"events_total": len(events), "recent": events[:30]},
        "limitations": "Паспорт отражает только сохранённые сведения предприятия; учебные/демо-данные помечены is_demo и не являются фактическими показателями хозяйства.",
    }


def enterprise_passport_pdf(enterprise_id: str) -> bytes:
    data = enterprise_passport(enterprise_id)
    ent = data["enterprise"]
    land = data["land"]
    exp = data["production"]["expenses"]
    econ = land["economics"]
    sections: list[tuple[str, list[str]]] = [
        ("Основные сведения", [f"{ent.get('name')} · {ent.get('region') or 'регион не указан'} · профиль: {data['profile'].get('label')}", str(ent.get("description") or ""), f"Учебное предприятие: {'да' if ent.get('is_demo') else 'нет'} · создано {ent.get('created_at')}"]),
        ("Подразделения", [f"{d['name']} · {d['kind']} · руководитель: {d.get('head') or '—'}" for d in data["departments"]] or ["Подразделения не добавлены."]),
        ("Земля", [f"Полей: {land['fields_count']} на {land['fields_area_ha']} га; участков: {land['parcels_count']}"] + [f"{p['name']} · {p['area_ha']} га · {p['status']} · недостающих сведений: {p['missing_count']}" for p in land["parcels"]] + [f"Экономика участков: {econ.get('count', 0)} расчёт(ов) по введённым допущениям."]),
        ("Оборудование", [f"Всего: {data['equipment']['count']} · расходы на обслуживание: {data['equipment']['maintenance_cost_rub']:,.2f} ₽".replace(",", " ")] + [f"{e['name']} · {e.get('category')} · {e.get('inventory_no') or '—'} · {e.get('health_label')}" for e in data["equipment"]["items"]] or ["Оборудование не учтено."]),
        ("Производство и экономика", [f"Записей по видам: {len(data['production']['by_kind'])}; расходы: {exp.get('total', 0):,.2f} ₽".replace(",", " ")] + [f"{k}: {v:,.2f} ₽".replace(",", " ") for k, v in (exp.get("by_category") or {}).items()]),
        ("Документы", [f"Всего: {data['documents']['count']}"] + [f"{d.get('doc_date') or '—'} · {d['title']} · {d.get('source') or ''}" for d in data["documents"]["items"][:20]]),
        ("Корпоративная память", [f"Всего записей: {data['knowledge']['memory_total']} · активных: {data['knowledge']['active']} · архив: {data['knowledge']['archived']}", "По типам: " + ", ".join(f"{k}={v}" for k, v in data["knowledge"]["by_kind"].items())] + [f"{m.get('observed_at') or ''} · {m.get('kind')}: {m['title']}" for m in data["knowledge"]["recent"][:12]]),
        ("История изменений", [f"Событий: {data['history']['events_total']}"] + [f"{e.get('created_at')} · {e.get('title')} · {e.get('detail') or ''}" for e in data["history"]["recent"][:12]]),
        ("Ограничения", [data["limitations"]]),
    ]
    return pf.build_platform_pdf(f"Цифровой паспорт предприятия: {ent.get('name')}", f"KARDON {data['version']} · сформирован автоматически {data['generated_at']}", sections)


# ------------------------------------------- Foundation: entity resolution


def _entity_key(text: str) -> str:
    value = str(text or "").lower().replace("ё", "е")
    value = re.sub(r"[«»\"'„“”]", "", value)
    value = re.sub(r"№", " ", value)
    tokens = [tok for tok in re.findall(r"[a-zа-я0-9]+", value) if tok not in {"поле", "участок", "земельный", "отделение", "массив", "им", "имени", "the", "field"}]
    digits = [tok.lstrip("0") or "0" for tok in tokens if tok.isdigit()]
    words = sorted(tok for tok in tokens if not tok.isdigit())
    return " ".join(words + sorted(digits))


def _similarity(a: str, b: str) -> float:
    import difflib

    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return round(difflib.SequenceMatcher(None, a, b).ratio(), 3)


def _load_entity_links(db: Any, enterprise_id: str) -> list[dict[str, Any]]:
    return pf._q(db, "SELECT * FROM platform_entity_links WHERE enterprise_id = ? ORDER BY created_at DESC", (enterprise_id,))


def entity_resolution_candidates(enterprise_id: str) -> dict[str, Any]:
    """Suggest possible same-object name variants; never merges automatically."""
    items: list[dict[str, Any]] = []
    for f in pf.list_fields(enterprise_id):
        items.append({"type": "field", "id": f["id"], "name": f["name"], "crop": f.get("crop") or ""})
    for p in pf.list_parcels(enterprise_id):
        items.append({"type": "parcel", "id": p["id"], "name": p["name"], "status": p.get("status") or ""})
    for e in pf.list_equipment(enterprise_id):
        items.append({"type": "equipment", "id": e["id"], "name": e["name"], "inventory_no": e.get("inventory_no") or ""})
    for d in pf.list_departments(enterprise_id):
        items.append({"type": "department", "id": d["id"], "name": d["name"], "kind": d.get("kind") or ""})
    with pf.get_db() as (db, mode):
        confirmed = _load_entity_links(db, enterprise_id)
    confirmed_keys = {frozenset([(c["source_type"], c["source_id"]), (c["target_type"], c["target_id"])]) for c in confirmed}
    candidates: list[dict[str, Any]] = []
    for i in range(len(items)):
        a = items[i]
        ka = _entity_key(a["name"])
        if not ka:
            continue
        for j in range(i + 1, len(items)):
            b = items[j]
            kb = _entity_key(b["name"])
            if not kb:
                continue
            score = _similarity(ka, kb)
            same_type = a["type"] == b["type"]
            strong_cross = {a["type"], b["type"]} == {"field", "parcel"} and (ka in kb or kb in ka or score >= 0.82)
            if score < 0.72 and not strong_cross:
                continue
            pair = frozenset([(a["type"], a["id"]), (b["type"], b["id"])])
            candidates.append({
                "source": {"type": a["type"], "id": a["id"], "name": a["name"]},
                "target": {"type": b["type"], "id": b["id"], "name": b["name"]},
                "normalized": [ka, kb],
                "score": max(score, 0.9 if strong_cross else score),
                "reason": "Совпадение нормализованных названий" if ka == kb else ("Возможное старое/новое название или поле-участок" if strong_cross else "Похожие названия"),
                "same_type": same_type,
                "already_confirmed": pair in confirmed_keys,
                "requires_confirmation": True,
            })
    candidates.sort(key=lambda x: (x["already_confirmed"], x["score"]), reverse=True)
    return {
        "schema": "kardon.entity-links/1.0",
        "items": candidates[:100],
        "count": len(candidates),
        "confirmed": confirmed,
        "note": "Автоматического объединения нет. Исходные названия сохраняются; пользователь подтверждает возможную связь, после чего она фиксируется в истории связей.",
    }


def confirm_entity_link(enterprise_id: str, payload: dict[str, Any], actor: str = "") -> dict[str, Any]:
    source_type = str(payload.get("source_type") or "").strip()
    source_id = str(payload.get("source_id") or "").strip()
    target_type = str(payload.get("target_type") or "").strip()
    target_id = str(payload.get("target_id") or "").strip()
    if not all([source_type, source_id, target_type, target_id]):
        raise ValueError("Укажите source/target type и id.")
    if (source_type, source_id) == (target_type, target_id):
        raise ValueError("Нельзя связать объект сам с собой.")
    allowed = {"field", "parcel", "equipment", "department"}
    if source_type not in allowed or target_type not in allowed:
        raise ValueError("Тип объекта: field, parcel, equipment, department.")
    link_id = pf._new_id("elnk")
    with pf.get_db() as (db, mode):
        pf._require_enterprise(db, enterprise_id)
        existing = pf._q(db, "SELECT id FROM platform_entity_links WHERE enterprise_id = ? AND source_type = ? AND source_id = ? AND target_type = ? AND target_id = ?", (enterprise_id, source_type, source_id, target_type, target_id))
        if existing:
            link_id = existing[0]["id"]
        else:
            pf._x(db, "INSERT INTO platform_entity_links (id, enterprise_id, source_type, source_id, target_type, target_id, status, note, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (link_id, enterprise_id, source_type, source_id, target_type, target_id, "confirmed", str(payload.get("note") or "")[:1000], (actor or str(payload.get("actor") or ""))[:160], _now()))
    log_event(enterprise_id, "knowledge", "info", "Подтверждена возможная связь объектов", f"{source_type}:{source_id} ↔ {target_type}:{target_id}", actor)
    return {"ok": True, "id": link_id, "source_type": source_type, "source_id": source_id, "target_type": target_type, "target_id": target_id, "status": "confirmed", "note": "Связь сохранена; исходные записи и названия не изменены."}


# ------------------------------------------- Product intelligence: evidence-based insights


def _insight_tokens(text: str) -> set[str]:
    stop = {"это", "для", "или", "при", "как", "что", "учебный", "учебная", "учебное", "после", "более", "менее", "также", "было", "были"}
    return {tok for tok in re.findall(r"[a-zа-яё0-9]{3,}", str(text or "").lower()) if tok not in stop}


def knowledge_insights(enterprise_id: str) -> dict[str, Any]:
    """Deterministic review candidates with provenance; never invents conclusions.

    Looks only at stored records: conflicting equipment state/incidents,
    recurring incidents, missing parcel facts, and memory entries that disagree
    by kind or repeat the same theme. Every item links to its source records and
    requires a specialist's review.
    """
    overview = pf.enterprise_overview(enterprise_id)
    incidents = pf.list_incidents(enterprise_id)
    equipment = {item["id"]: item for item in overview.get("equipment", [])}
    items: list[dict[str, Any]] = []

    def add(kind: str, title: str, statement: str, evidence: list[dict[str, Any]], route: dict[str, str], score: float = 0.0) -> None:
        items.append({
            "id": pf._new_id("ins"),
            "kind": kind,
            "title": title,
            "statement": statement,
            "evidence": evidence,
            "route": route,
            "priority": round(score, 3),
            "requires_review": True,
        })

    # 1) Open incident while equipment is shown as operational.
    for inc in incidents:
        status = str(inc.get("verification_status") or "unverified")
        eq = equipment.get(str(inc.get("equipment_id") or ""))
        if status in {"closed", "rejected"} or not eq:
            continue
        if eq.get("health_state") == "operational":
            add(
                "contradiction",
                f"{eq.get('name')}: открытый инцидент при статусе «исправно»",
                "В журнале есть незакрытый инцидент, но расчёт состояния оборудования показывает «исправно». Проверьте актуальность записей.",
                [
                    {"type": "incident", "id": inc.get("id"), "title": inc.get("title"), "date": inc.get("date"), "status": status},
                    {"type": "equipment", "id": eq.get("id"), "title": eq.get("name"), "state": eq.get("health_state")},
                ],
                {"section": "equipment", "tab": "equipment", "item": str(eq.get("id") or "")},
                0.9,
            )

    # 2) Recurring incidents for the same equipment.
    by_equipment: dict[str, list[dict[str, Any]]] = {}
    for inc in incidents:
        by_equipment.setdefault(str(inc.get("equipment_id") or ""), []).append(inc)
    for eq_id, rows in by_equipment.items():
        if len(rows) < 2:
            continue
        eq = equipment.get(eq_id)
        if not eq:
            continue
        add(
            "recurring",
            f"{eq.get('name')}: повторяющиеся инциденты ({len(rows)})",
            "По одной единице оборудования зафиксировано несколько инцидентов. Стоит проверить общую причину, а не только отдельные случаи.",
            [{"type": "equipment", "id": eq_id, "title": eq.get("name"), "state": eq.get("health_state")}]
            + [{"type": "incident", "id": row.get("id"), "title": row.get("title"), "date": row.get("date"), "status": row.get("verification_status")} for row in rows[:6]],
            {"section": "equipment", "tab": "equipment", "item": eq_id},
            0.7 + min(0.2, 0.05 * len(rows)),
        )

    # 3) Missing facts for land parcels under evaluation.
    for parcel in overview.get("parcels", []):
        missing = parcel.get("missing") or []
        if parcel.get("status") == "candidate" and missing:
            add(
                "missing_information",
                f"Участок «{parcel.get('name')}»: не хватает {len(missing)} сведений",
                "Для предварительной оценки освоения не хватает данных. Они не подменяются предположениями.",
                [{"type": "parcel", "id": parcel.get("id"), "title": parcel.get("name"), "missing": missing[:8]}],
                {"section": "land", "tab": "fields", "item": str(parcel.get("id") or "")},
                0.6,
            )

    # 4) Memory entries linking to the same entity with conflicting kinds.
    memory = pf.list_memory(enterprise_id, status="all", limit=500)["items"]
    entity_names: dict[tuple[str, str], str] = {}
    for f in overview.get("fields", []):
        entity_names[("field", f["id"])] = f.get("name") or "Поле"
    for p in overview.get("parcels", []):
        entity_names[("parcel", p["id"])] = p.get("name") or "Участок"
    for e in overview.get("equipment", []):
        entity_names[("equipment", e["id"])] = e.get("name") or "Оборудование"
    for d in overview.get("departments", []):
        entity_names[("department", d["id"])] = d.get("name") or "Подразделение"

    def entity_keys(entry: dict[str, Any]) -> set[tuple[str, str]]:
        return {(str(link.get("entity_type")), str(link.get("entity_id"))) for link in entry.get("links") or [] if link.get("entity_id")}

    tokens_by_id = {m["id"]: _insight_tokens(f"{m.get('title', '')} {m.get('body', '')}") for m in memory}
    contradiction_pairs = 0
    for i in range(len(memory)):
        a = memory[i]
        for j in range(i + 1, len(memory)):
            b = memory[j]
            kinds = {str(a.get("kind") or ""), str(b.get("kind") or "")}
            if not ({"confirmed_fact", "assumption"} <= kinds):
                continue
            ta, tb = tokens_by_id[a["id"]], tokens_by_id[b["id"]]
            union = ta | tb
            overlap = len(ta & tb) / len(union) if union else 0.0
            shared = entity_keys(a) & entity_keys(b)
            same_title = str(a.get("title") or "").strip().lower() == str(b.get("title") or "").strip().lower()
            if not (same_title or (shared and overlap >= 0.35) or overlap >= 0.62):
                continue
            place = ", ".join(entity_names.get(key, key[1]) for key in sorted(shared)) or "общая тема"
            add(
                "contradiction",
                f"Факт и предположение: {a.get('title') or b.get('title')}",
                f"Две записи по одной теме ({place}) имеют разные типы: подтверждённый факт и предположение. Проверьте, какая запись актуальна.",
                [
                    {"type": "memory", "id": a["id"], "title": a.get("title"), "kind": a.get("kind"), "observed_at": a.get("observed_at"), "author": a.get("author")},
                    {"type": "memory", "id": b["id"], "title": b.get("title"), "kind": b.get("kind"), "observed_at": b.get("observed_at"), "author": b.get("author")},
                ],
                {"section": "memory", "tab": "entries", "item": str(a["id"])},
                0.65 + min(0.25, overlap * 0.25),
            )
            contradiction_pairs += 1
            if contradiction_pairs >= 8:
                break
        if contradiction_pairs >= 8:
            break

    # 5) Recurring themes: the same tag appears in several active memory entries.
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for entry in memory:
        if entry.get("status") != "active":
            continue
        for tag in dict.fromkeys(str(t).strip().lower() for t in (entry.get("tags") or []) if len(str(t).strip()) >= 3):
            by_tag.setdefault(tag, []).append(entry)
    for tag, rows in sorted(by_tag.items(), key=lambda pair: len(pair[1]), reverse=True)[:5]:
        if len(rows) < 3:
            continue
        add(
            "recurring",
            f"Повторяющаяся тема «{tag}»: {len(rows)} записей",
            "Тема встречается в нескольких записях памяти. Возможно, проблема повторяется — проверьте связанные объекты и решения.",
            [{"type": "memory", "id": row["id"], "title": row.get("title"), "kind": row.get("kind"), "observed_at": row.get("observed_at")} for row in rows[:6]],
            {"section": "memory", "tab": "entries", "item": str(rows[0]["id"])},
            0.55 + min(0.2, 0.03 * len(rows)),
        )

    items.sort(key=lambda item: item["priority"], reverse=True)
    summary: dict[str, int] = {}
    for item in items:
        summary[item["kind"]] = summary.get(item["kind"], 0) + 1
    return {
        "schema": "kardon.knowledge-insights/1.0",
        "items": items[:40],
        "count": len(items),
        "summary": summary,
        "note": "Автоматические выводы не являются медицинским, юридическим или экономическим заключением: каждый пункт ссылается на сохранённые записи и требует проверки специалистом.",
    }
