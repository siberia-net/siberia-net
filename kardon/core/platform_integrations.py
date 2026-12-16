"""KARDON 3.0 integrations: PostgreSQL corporate mode and 1C exchange.

PostgreSQL stores the new KARDON platform tables (enterprises, land, equipment,
production, memory, documents) while legacy tables remain on SQLite in desktop
mode. 1C exchange supports a local labelled test stand and a configurable
OData endpoint; nothing connects to external systems without explicit settings.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from kardon.core import platform as pf

PLATFORM_TABLES = [
    "platform_enterprises",
    "platform_departments",
    "platform_land_parcels",
    "platform_fields",
    "platform_equipment",
    "platform_maintenance",
    "platform_metrics",
    "platform_incidents",
    "platform_state_history",
    "platform_production_records",
    "platform_observations",
    "platform_memory_entries",
    "platform_memory_links",
    "platform_memory_history",
    "platform_documents",
    "platform_exchange_journal",
    "platform_1c_stand",
    "platform_demo_ops",
    "platform_notifications",
    "platform_table_imports",
    "platform_users",
    "platform_sessions",
    "platform_system_events",
    "platform_exchange_profiles",
    "platform_import_jobs",
    "platform_entity_links",
]

ONE_C_ENTITIES: dict[str, dict[str, str]] = {
    "equipment": {"label": "Справочник оборудования", "odata": "Catalog_Оборудование"},
    "production_records": {"label": "Производственные записи", "odata": "Document_ПроизводственнаяЗапись"},
    "expenses": {"label": "Расходы", "odata": "Document_Расход"},
    "documents": {"label": "Документы", "odata": "Catalog_Документ"},
    "maintenance": {"label": "Сведения об обслуживании", "odata": "Document_ОбслуживаниеОборудования"},
    "directories": {"label": "Справочники хозяйства", "odata": "Catalog_Подразделение"},
}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# --------------------------------------------------------------- PostgreSQL


def _pg_fields(config: dict[str, Any], payload: dict[str, Any] | None = None) -> dict[str, Any]:
    source = dict(config)
    override = payload or {}
    for key in ("host", "port", "dbname", "user", "sslmode"):
        if override.get(key) not in (None, ""):
            source[key] = override[key]
    password = override.get("password")
    if password not in (None, ""):
        source["password"] = str(password)
    elif not source.get("password"):
        source["password"] = pf.decrypt_secret(str(config.get("password_enc") or ""))
    return {
        "host": str(source.get("host") or "127.0.0.1"),
        "port": int(source.get("port") or 5432),
        "dbname": str(source.get("dbname") or "kardon"),
        "user": str(source.get("user") or "kardon"),
        "password": str(source.get("password") or ""),
        "sslmode": str(source.get("sslmode") or ""),
    }


def _pg_connect(fields: dict[str, Any], timeout: int = 5):
    import psycopg

    kwargs = {
        "host": fields["host"],
        "port": int(fields["port"]),
        "dbname": fields["dbname"],
        "user": fields["user"],
        "password": fields["password"],
        "connect_timeout": timeout,
        "application_name": "kardon-platform",
    }
    if fields.get("sslmode"):
        kwargs["sslmode"] = fields["sslmode"]
    return psycopg.connect(**kwargs)


def postgres_status() -> dict[str, Any]:
    cfg = pf.load_config()
    pg = cfg.get("postgres") or {}
    try:
        import psycopg  # noqa: F401

        installed = True
    except ImportError:
        installed = False
    return {
        "mode": pf.active_mode(),
        "psycopg_installed": installed,
        "configured": bool(pg.get("host") and pg.get("dbname")),
        "host": str(pg.get("host") or ""),
        "port": int(pg.get("port") or 5432),
        "dbname": str(pg.get("dbname") or ""),
        "user": str(pg.get("user") or ""),
        "sslmode": str(pg.get("sslmode") or ""),
        "password_set": bool(pg.get("password_enc")),
        "note": "SQLite используется для автономной desktop-редакции; PostgreSQL — дополнительный корпоративный режим.",
    }


def postgres_test(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = pf.load_config().get("postgres") or {}
    fields = _pg_fields(cfg, payload or {})
    try:
        import psycopg  # noqa: F401
    except ImportError:
        return {"ok": False, "error": "Драйвер psycopg не установлен. Установите пакет psycopg[binary] из requirements."}
    try:
        conn = _pg_connect(fields, timeout=5)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT version()")
                version = str(cur.fetchone()[0])
        finally:
            conn.close()
        return {"ok": True, "version": version[:180], "detail": f"Подключение к {fields['host']}:{fields['port']}/{fields['dbname']} успешно."}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"PostgreSQL недоступен: {str(exc)[:280]}"}


def postgres_save(payload: dict[str, Any]) -> dict[str, Any]:
    cfg = pf.load_config()
    existing = cfg.get("postgres") or {}
    fields = _pg_fields(existing, payload)
    test = postgres_test(payload)
    if not test.get("ok"):
        raise ValueError(str(test.get("error") or "Не удалось подключиться к PostgreSQL."))
    password_enc = existing.get("password_enc") or ""
    if payload.get("password"):
        password_enc = pf.encrypt_secret(str(payload["password"]))
    new_pg = {
        "host": fields["host"],
        "port": fields["port"],
        "dbname": fields["dbname"],
        "user": fields["user"],
        "sslmode": fields["sslmode"],
        "password_enc": password_enc,
    }
    cfg["postgres"] = new_pg
    activate = bool(payload.get("activate", True))
    previous_mode = str(cfg.get("mode") or "sqlite")
    if activate:
        cfg["mode"] = "postgres"
    pf.save_config(cfg)
    if activate:
        try:
            # Ensure schema exists on PostgreSQL; on failure revert to SQLite config.
            with pf.get_db() as (db, mode):
                if mode != "postgres":
                    raise RuntimeError("Не удалось переключиться на PostgreSQL.")
            pf._SCHEMA_READY.discard(("postgres", pf._dialect_key("postgres")))
            with pf.get_db() as (db, mode):
                pass
        except Exception as exc:  # noqa: BLE001
            cfg["mode"] = previous_mode
            pf.save_config(cfg)
            raise ValueError(f"Схема PostgreSQL не инициализирована, режим возвращён на {previous_mode}: {str(exc)[:260]}") from exc
    return {"ok": True, "test": test, "status": postgres_status(), "mode": pf.active_mode()}


def postgres_switch(target: str) -> dict[str, Any]:
    if target not in {"sqlite", "postgres"}:
        raise ValueError("Режим должен быть sqlite или postgres.")
    cfg = pf.load_config()
    if target == "postgres":
        pg = cfg.get("postgres") or {}
        if not (pg.get("host") and pg.get("dbname")):
            raise ValueError("Сначала укажите и проверьте параметры подключения PostgreSQL.")
        test = postgres_test({})
        if not test.get("ok"):
            raise ValueError(str(test.get("error") or "PostgreSQL недоступен."))
        cfg["mode"] = "postgres"
        pf.save_config(cfg)
        try:
            with pf.get_db() as (db, mode):
                if mode != "postgres":
                    raise RuntimeError("Режим не переключился.")
        except Exception as exc:  # noqa: BLE001
            cfg["mode"] = "sqlite"
            pf.save_config(cfg)
            raise ValueError(f"Не удалось открыть PostgreSQL: {str(exc)[:260]}") from exc
    else:
        cfg["mode"] = "sqlite"
        pf.save_config(cfg)
    return {"ok": True, "mode": pf.active_mode(), "status": postgres_status()}


def postgres_migrate(preview: bool = False) -> dict[str, Any]:
    """Preview or copy platform tables SQLite -> PostgreSQL additively without overwriting existing rows."""
    import shutil
    import sqlite3
    from kardon.core import storage

    cfg = pf.load_config()
    pg_cfg = cfg.get("postgres") or {}
    if not (pg_cfg.get("host") and pg_cfg.get("dbname")):
        raise ValueError("PostgreSQL не настроен.")
    test = postgres_test({})
    if not test.get("ok"):
        raise ValueError(str(test.get("error") or "PostgreSQL недоступен."))
    fields = _pg_fields(pg_cfg)
    sqlite_path = Path(storage.DEFAULT_DB)
    if not sqlite_path.is_file():
        raise ValueError("Файл SQLite не найден.")
    src = sqlite3.connect(str(sqlite_path))
    src.row_factory = sqlite3.Row
    counts: dict[str, int] = {}
    conflicts: dict[str, int] = {}
    try:
        conn = _pg_connect(fields, timeout=8)
        try:
            with conn.cursor() as cur:
                for statement in pf.SCHEMA_STATEMENTS + pf.INDEXES:
                    cur.execute(statement)
            conn.commit()
            pf._migrate_columns(conn, "postgres")
            for table in PLATFORM_TABLES:
                try:
                    rows = src.execute(f"SELECT * FROM {table}").fetchall()
                except sqlite3.OperationalError:
                    continue
                columns = [col for col in (list(rows[0].keys()) if rows else []) if col not in {"profile", "economics_json", "import_job_id"} or True]
                if rows and "id" in columns:
                    columns = [col for col in columns if col in _pg_table_columns(conn, table)]
                with conn.cursor() as cur:
                    cur.execute(f"SELECT id FROM {table}")
                    existing_ids = {str(r[0]) for r in cur.fetchall()} if table in _platform_tables(conn, "postgres") else set()
                if not rows or "id" not in columns:
                    counts[table] = 0
                    conflicts[table] = 0
                    continue
                placeholders = ", ".join(["%s"] * len(columns))
                cols_sql = ", ".join(columns)
                sql = f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders}) ON CONFLICT (id) DO NOTHING"
                copied = 0
                skipped = 0
                with conn.cursor() as cur:
                    for row in rows:
                        if str(row["id"]) in existing_ids:
                            skipped += 1
                            continue
                        if not preview:
                            cur.execute(sql, [row[col] for col in columns])
                        copied += 1
                counts[table] = copied
                conflicts[table] = skipped
            if not preview:
                conn.commit()
        finally:
            conn.close()
    finally:
        src.close()
    if preview:
        return {"ok": True, "preview": True, "tables": counts, "conflicts": conflicts, "total": sum(counts.values()), "skipped": sum(conflicts.values()), "backup": "", "note": "Предпросмотр переноса: новые строки будут добавлены, существующие с тем же id не перезаписываются."}
    backup_target = pf.data_dir() / "backups"
    backup_target.mkdir(parents=True, exist_ok=True)
    backup_name = f"KARDON-SQLite-before-pg-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.db"
    safety = backup_target / backup_name
    shutil.copy2(sqlite_path, safety)
    return {"ok": True, "preview": False, "tables": counts, "conflicts": conflicts, "total": sum(counts.values()), "skipped": sum(conflicts.values()), "backup": str(safety), "backup_name": backup_name, "note": "Перенос выполнен аддитивно без перезаписи существующих строк; исходная SQLite сохранена в резервной копии."}


def _platform_tables(conn: Any, mode: str) -> set[str]:
    if mode == "postgres":
        with conn.cursor() as cur:
            cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
            return {str(row[0]) for row in cur.fetchall()}
    return set()


def _pg_table_columns(conn: Any, table: str) -> set[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s", (table,))
        return {str(row[0]) for row in cur.fetchall()}


def postgres_backup() -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        payload: dict[str, Any] = {"schema": "kardon.platform-backup/1", "mode": mode, "created_at": _now(), "tables": {}}
        for table in PLATFORM_TABLES:
            try:
                payload["tables"][table] = pf._q(db, f"SELECT * FROM {table}")
            except Exception:  # noqa: BLE001
                payload["tables"][table] = []
    target_dir = pf.data_dir() / "backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"KARDON-platform-{mode}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.zip"
    target = target_dir / name
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("platform-backup.json", json.dumps(payload, ensure_ascii=False, indent=2))
    return {"ok": True, "name": name, "path": str(target), "bytes": target.stat().st_size, "mode": mode}


# ----------------------------------------------------------------------- 1C


def _one_c_config() -> dict[str, Any]:
    cfg = pf.load_config()
    one_c = cfg.get("one_c") or {}
    return {
        "mode": str(one_c.get("mode") or "stand"),
        "base_url": str(one_c.get("base_url") or ""),
        "username": str(one_c.get("username") or ""),
        "password_enc": str(one_c.get("password_enc") or ""),
        "timeout": float(one_c.get("timeout") or 12.0),
        "enabled": bool(one_c.get("enabled", False)),
    }


def one_c_status(enterprise_id: str) -> dict[str, Any]:
    config = _one_c_config()
    with pf.get_db() as (db, mode):
        stand_rows = pf._q(db, "SELECT entity, COUNT(*) AS c FROM platform_1c_stand WHERE enterprise_id = ? GROUP BY entity", (enterprise_id,))
        counts = {row["entity"]: int(row["c"]) for row in stand_rows}
        journal = pf._q(db, "SELECT * FROM platform_exchange_journal WHERE enterprise_id = ? ORDER BY created_at DESC LIMIT 30", (enterprise_id,))
    return {
        "mode": config["mode"],
        "base_url": config["base_url"],
        "username": config["username"],
        "password_set": bool(config["password_enc"]),
        "timeout": config["timeout"],
        "enabled": config["enabled"],
        "stand_counts": counts,
        "journal": journal,
        "entities": ONE_C_ENTITIES,
        "note": "Учебный стенд 1С — локальная имитация для проверки обмена. Реальная 1С не подключена; OData используется только после явной настройки реквизитов.",
    }


def save_one_c_config(payload: dict[str, Any]) -> dict[str, Any]:
    cfg = pf.load_config()
    existing = cfg.get("one_c") or {}
    mode = str(payload.get("mode") or existing.get("mode") or "stand")
    if mode not in {"stand", "odata"}:
        raise ValueError("Режим 1С: stand или odata.")
    base_url = str(payload.get("base_url") if payload.get("base_url") is not None else existing.get("base_url") or "").strip()
    if mode == "odata" and not base_url:
        raise ValueError("Для режима OData укажите base_url (например, http://host/base).")
    password_enc = existing.get("password_enc") or ""
    if payload.get("password"):
        password_enc = pf.encrypt_secret(str(payload["password"]))
    one_c = {
        "mode": mode,
        "base_url": base_url[:400],
        "username": str(payload.get("username") if payload.get("username") is not None else existing.get("username") or "")[:200],
        "password_enc": password_enc,
        "timeout": float(payload.get("timeout") or existing.get("timeout") or 12.0),
        "enabled": bool(payload.get("enabled") if payload.get("enabled") is not None else existing.get("enabled", mode == "stand")),
    }
    cfg["one_c"] = one_c
    pf.save_config(cfg)
    return one_c_status(str(payload.get("enterprise_id") or ""))


def test_one_c(enterprise_id: str) -> dict[str, Any]:
    config = _one_c_config()
    if config["mode"] == "stand":
        return {"ok": True, "detail": "Учебный стенд 1С доступен (локальная имитация, не реальная 1С)."}
    if not config["base_url"]:
        return {"ok": False, "detail": "Не указан base_url для OData."}
    try:
        import httpx

        auth = (config["username"], pf.decrypt_secret(config["password_enc"])) if config["username"] else None
        url = config["base_url"].rstrip("/") + "/odata/standard.odata/"
        with httpx.Client(timeout=min(8.0, config["timeout"]), auth=auth) as client:
            response = client.get(url)
        if response.status_code < 500:
            return {"ok": True, "detail": f"OData endpoint ответил HTTP {response.status_code}; проверьте доступ к нужным справочникам в 1С."}
        return {"ok": False, "detail": f"OData endpoint вернул HTTP {response.status_code}."}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"1С OData недоступна: {str(exc)[:240]}"}


def seed_1c_stand(enterprise_id: str) -> dict[str, Any]:
    samples = [
        ("equipment", "1C-EQ-101", {"external_id": "1C-EQ-101", "name": "Пресс-подборщик учебный (из 1С)", "category": "ground_machinery", "manufacturer": "Учебный завод", "model": "ПП-1", "serial": "PP-101", "inventory_no": "1C-INV-101", "acquired_at": "2021-05-10", "responsible": "Сергей Смирнов (учебный)", "location": "Машинный двор", "notes": "Запись учебного стенда 1С; не реальная номенклатура."}),
        ("equipment", "1C-EQ-102", {"external_id": "1C-EQ-102", "name": "Датчик температуры птичника (из 1С)", "category": "stationary_sensor", "manufacturer": "Учебный производитель Д", "model": "T-2", "serial": "T-102", "inventory_no": "1C-INV-102", "acquired_at": "2024-01-15", "responsible": "Ольга Соколова (учебная)", "location": "Птичник №1", "notes": "Учебная запись стенда 1С."}),
        ("production_records", "1C-PRD-101", {"external_id": "1C-PRD-101", "title": "Уборка ячменя (историческая запись из 1С)", "record_date": "2025-08-12", "kind": "harvest", "quantity": 120, "unit": "т", "value_rub": 1800000, "description": "Учебная историческая запись из стенда 1С.", "responsible": "Учебный агроном (демо)"}),
        ("expenses", "1C-EXP-101", {"external_id": "1C-EXP-101", "title": "Электроэнергия (1С, учебная)", "record_date": "2025-07-31", "value_rub": 45000, "category": "Энергия и топливо", "description": "Учебный расход из стенда 1С."}),
        ("maintenance", "1C-MNT-101", {"external_id": "1C-MNT-101", "equipment_external_id": "1C-EQ-101", "equipment_name": "Пресс-подборщик учебный (из 1С)", "date": "2025-09-10", "kind": "maintenance", "description": "Замена подшипника (учебная запись стенда 1С).", "cost": 8200, "hours": 3, "responsible": "Сергей Смирнов (учебный)"}),
        ("documents", "1C-DOC-101", {"external_id": "1C-DOC-101", "title": "Акт сверки (учебный, из 1С)", "filename": "act_1c_stand.txt", "sha256": "", "source": "Учебный стенд 1С", "doc_date": "2025-12-31", "ocr_text": "Учебный документ из имитационного стенда 1С. Не является документом реальной организации."}),
        ("directories", "1C-DEP-101", {"external_id": "1C-DEP-101", "type": "department", "name": "Кормопроизводство (из 1С, учебное)", "kind": "crop", "head": "Учебный руководитель (демо)"}),
    ]
    with pf.get_db() as (db, mode):
        pf._x(db, "DELETE FROM platform_1c_stand WHERE enterprise_id = ?", (enterprise_id,))
        for entity, external_id, payload in samples:
            pf._x(db, "INSERT INTO platform_1c_stand (id, enterprise_id, entity, external_id, payload_json, updated_at) VALUES (?, ?, ?, ?, ?, ?)", (pf._new_id("st1"), enterprise_id, entity, external_id, pf._dump(payload), _now()))
    return {"ok": True, "rows": len(samples), "note": "Заполнен учебный стенд 1С (имитация). Реальная 1С не используется."}


def _export_rows(enterprise_id: str, entity: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if entity == "equipment":
        for item in pf.list_equipment(enterprise_id):
            rows.append({"external_id": item.get("external_id") or item["id"], "name": item["name"], "category": item["category"], "manufacturer": item.get("manufacturer"), "model": item.get("model"), "serial": item.get("serial"), "inventory_no": item.get("inventory_no"), "acquired_at": item.get("acquired_at"), "responsible": item.get("responsible"), "location": item.get("location"), "state": item.get("health_label"), "notes": item.get("notes")})
    elif entity == "production_records":
        for item in pf.list_production(enterprise_id, limit=2000):
            if item.get("kind") == "expense":
                continue
            rows.append({"external_id": item.get("external_id") or item["id"], "title": item["title"], "record_date": item["record_date"], "kind": item["kind"], "quantity": item["quantity"], "unit": item["unit"], "value_rub": item["value_rub"], "description": item.get("description"), "department": item.get("department_name"), "field": item.get("field_name"), "responsible": item.get("responsible")})
    elif entity == "expenses":
        for item in pf.list_production(enterprise_id, kind="expense", limit=2000):
            rows.append({"external_id": item.get("external_id") or item["id"], "title": item["title"], "record_date": item["record_date"], "value_rub": item["value_rub"], "category": (item.get("meta") or {}).get("category") or "Прочее", "description": item.get("description")})
    elif entity == "documents":
        for item in pf.list_documents(enterprise_id):
            rows.append({"external_id": item["id"], "title": item["title"], "filename": item.get("filename"), "sha256": item.get("sha256"), "source": item.get("source"), "doc_date": item.get("doc_date"), "ocr_text": (item.get("ocr_text") or "")[:2000]})
    elif entity == "maintenance":
        data = pf.export_platform(enterprise_id)
        equip = {item["id"]: item for item in data["equipment"]}
        for item in data["maintenance"]:
            eq = equip.get(item["equipment_id"]) or {}
            rows.append({"external_id": item["id"], "equipment_external_id": eq.get("external_id") or item["equipment_id"], "equipment_name": eq.get("name"), "date": item.get("date"), "kind": item.get("kind"), "description": item.get("description"), "cost": item.get("cost"), "hours": item.get("hours"), "responsible": item.get("responsible")})
    elif entity == "directories":
        for dep in pf.list_departments(enterprise_id):
            rows.append({"external_id": dep["id"], "type": "department", "name": dep["name"], "kind": dep["kind"], "head": dep.get("head")})
        for field in pf.list_fields(enterprise_id):
            rows.append({"external_id": field["id"], "type": "field", "name": field["name"], "crop": field.get("crop"), "area_ha": field.get("area_ha")})
    else:
        raise ValueError("Неизвестная сущность обмена.")
    return rows


def _serialize_rows(entity: str, rows: list[dict[str, Any]], format: str) -> tuple[bytes, str, str]:
    fmt = format.lower()
    if fmt == "xml":
        parts = [f'<KARDONExchange entity="{escape(entity)}" generated="{_now()}">']
        for row in rows:
            attrs = " ".join(f'{key}="{escape(str(value if value is not None else ""))}"' for key, value in row.items() if not isinstance(value, (dict, list)))
            parts.append(f"  <Row {attrs} />")
        parts.append("</KARDONExchange>")
        return "\n".join(parts).encode("utf-8"), "application/xml; charset=utf-8", f"kardon-{entity}.xml"
    if fmt == "csv":
        if not rows:
            return b"", "text/csv; charset=utf-8", f"kardon-{entity}.csv"
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})
        return ("\ufeff" + buffer.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", f"kardon-{entity}.csv"
    return json.dumps({"schema": "kardon.1c-exchange/1.0", "entity": entity, "rows": rows}, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8", f"kardon-{entity}.json"


def _profile_public(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["mapping"] = pf._json(item.pop("mapping_json", None), {})
    item["filters"] = pf._json(item.pop("filters_json", None), {})
    return item


def list_exchange_profiles(enterprise_id: str) -> list[dict[str, Any]]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_exchange_profiles WHERE enterprise_id = ? OR enterprise_id = '' ORDER BY name", (enterprise_id,))
    return [_profile_public(row) for row in rows]


def save_exchange_profile(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название профиля обмена.")
    entity = str(payload.get("entity") or "equipment")
    if entity not in ONE_C_ENTITIES:
        raise ValueError("Неизвестная сущность профиля обмена.")
    direction = str(payload.get("direction") or "import")
    if direction not in {"import", "export"}:
        raise ValueError("Направление профиля: import или export.")
    mapping = payload.get("mapping") if isinstance(payload.get("mapping"), dict) else {}
    clean_mapping = {str(k): str(v) for k, v in mapping.items() if str(k).strip() and str(v).strip()}
    filters = payload.get("filters") if isinstance(payload.get("filters"), dict) else {}
    profile_id = str(payload.get("id") or "") or pf._new_id("xpr")
    now = _now()
    with pf.get_db() as (db, mode):
        existing = pf._q(db, "SELECT id FROM platform_exchange_profiles WHERE id = ? AND enterprise_id = ?", (profile_id, enterprise_id))
        if existing:
            pf._x(db, "UPDATE platform_exchange_profiles SET name=?, direction=?, entity=?, mode=?, format=?, mapping_json=?, filters_json=?, updated_at=? WHERE id=?", (name[:160], direction, entity, str(payload.get("mode") or "stand")[:40], str(payload.get("format") or "json")[:20], pf._dump(clean_mapping), pf._dump(filters), now, profile_id))
        else:
            pf._x(db, "INSERT INTO platform_exchange_profiles (id, enterprise_id, name, direction, entity, mode, format, mapping_json, filters_json, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (profile_id, enterprise_id, name[:160], direction, entity, str(payload.get("mode") or "stand")[:40], str(payload.get("format") or "json")[:20], pf._dump(clean_mapping), pf._dump(filters), now))
        row = pf._q(db, "SELECT * FROM platform_exchange_profiles WHERE id = ?", (profile_id,))[0]
    return _profile_public(row)


def delete_exchange_profile(profile_id: str, enterprise_id: str) -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        pf._x(db, "DELETE FROM platform_exchange_profiles WHERE id = ? AND enterprise_id = ?", (profile_id, enterprise_id))
    return {"ok": True}


def export_1c(enterprise_id: str, entity: str, *, format: str = "json", confirm: bool = False, actor: str = "", selected_ids: list[str] | None = None, profile_id: str = "") -> dict[str, Any]:
    if entity not in ONE_C_ENTITIES:
        raise ValueError("Неподдерживаемая сущность 1С.")
    rows = _export_rows(enterprise_id, entity)
    mapping: dict[str, str] = {}
    profile_name = ""
    if profile_id:
        profile = next((p for p in list_exchange_profiles(enterprise_id) if p["id"] == profile_id), None)
        if not profile:
            raise LookupError("Профиль обмена не найден.")
        if profile["entity"] != entity:
            raise ValueError("Профиль обмена относится к другой сущности.")
        mapping = profile.get("mapping") or {}
        profile_name = str(profile.get("name") or "")
    if selected_ids:
        selected = {str(item) for item in selected_ids}
        rows = [row for row in rows if str(row.get("external_id") or "") in selected]
    if mapping:
        mapped_rows = []
        for row in rows:
            out: dict[str, Any] = {row.get(k): None for k in []}
            for target, source in mapping.items():
                if target in row:
                    out[source] = row[target]
            for key, value in row.items():
                if key not in mapping:
                    out.setdefault(key, value)
            if "external_id" in row:
                out["external_id"] = row["external_id"]
            mapped_rows.append(out)
        rows = mapped_rows
    content, media_type, filename = _serialize_rows(entity, rows, format if not confirm or format else "json")
    payload_hash = pf.sha256_bytes(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    config = _one_c_config()
    journal_id = pf._new_id("exj")
    with pf.get_db() as (db, mode):
        if not confirm:
            pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "export", entity, format, config["mode"], "preview", len(rows), "Предпросмотр выгрузки в 1С; требуется подтверждение.", payload_hash, _now()))
            return {"preview": True, "entity": entity, "format": format, "rows": rows[:100], "rows_total": len(rows), "selected_ids": selected_ids or [], "profile_id": profile_id, "profile_name": profile_name, "mapping": mapping, "content": content.decode("utf-8", errors="replace")[:20000], "media_type": media_type, "filename": filename, "hash": payload_hash, "journal_id": journal_id, "mode": config["mode"], "note": "Подтвердите выгрузку вручную; повторная отправка с тем же hash отслеживается в журнале."}
        if not config["enabled"] and config["mode"] != "stand":
            raise ValueError("Интеграция с 1С отключена в настройках.")
        if config["mode"] == "stand":
            for row in rows:
                external_id = str(row.get("external_id") or pf._new_id("row"))
                existing = pf._q(db, "SELECT id FROM platform_1c_stand WHERE enterprise_id = ? AND entity = ? AND external_id = ?", (enterprise_id, entity, external_id))
                if existing:
                    pf._x(db, "UPDATE platform_1c_stand SET payload_json=?, updated_at=? WHERE id=?", (pf._dump(row), _now(), existing[0]["id"]))
                else:
                    pf._x(db, "INSERT INTO platform_1c_stand (id, enterprise_id, entity, external_id, payload_json, updated_at) VALUES (?, ?, ?, ?, ?, ?)", (pf._new_id("st1"), enterprise_id, entity, external_id, pf._dump(row), _now()))
            pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "export", entity, format, "stand", "exported", len(rows), "Выгружено в учебный стенд 1С (имитация; не реальная 1С).", payload_hash, _now()))
            return {"preview": False, "ok": True, "entity": entity, "rows": len(rows), "mode": "stand", "journal_id": journal_id, "note": "Данные записаны в учебный стенд 1С. Это не реальная система 1С."}
        # Real OData endpoint configured explicitly by the user.
        try:
            import httpx

            auth = (config["username"], pf.decrypt_secret(config["password_enc"])) if config["username"] else None
            odata = ONE_C_ENTITIES[entity]["odata"]
            url = config["base_url"].rstrip("/") + f"/odata/standard.odata/{odata}?$format=json"
            sent = 0
            errors: list[str] = []
            with httpx.Client(timeout=config["timeout"], auth=auth) as client:
                for row in rows:
                    response = client.post(url, json=row)
                    if response.is_success:
                        sent += 1
                    else:
                        errors.append(f"HTTP {response.status_code}: {response.text[:120]}")
            status = "exported" if not errors else "partial"
            message = f"OData: отправлено {sent} из {len(rows)}." + (f" Ошибки: {errors[:2]}" if errors else "")
            pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "export", entity, format, "odata", status, sent, message, payload_hash, _now()))
            return {"preview": False, "ok": not errors, "entity": entity, "rows": sent, "errors": errors, "mode": "odata", "journal_id": journal_id, "note": message}
        except Exception as exc:  # noqa: BLE001
            message = f"1С OData недоступна: {str(exc)[:250]}"
            pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "export", entity, format, "odata", "error", 0, message, payload_hash, _now()))
            return {"preview": False, "ok": False, "entity": entity, "rows": 0, "mode": "odata", "journal_id": journal_id, "error": message}


ALIASES: dict[str, dict[str, list[str]]] = {
    "equipment": {"external_id": ["external_id", "id", "Код", "code"], "name": ["name", "Наименование", "title"], "category": ["category", "Категория"], "manufacturer": ["manufacturer", "Производитель"], "model": ["model", "Модель"], "serial": ["serial", "СерийныйНомер"], "inventory_no": ["inventory_no", "inventory", "ИнвентарныйНомер"], "acquired_at": ["acquired_at", "ДатаПриобретения"], "responsible": ["responsible", "Ответственный"], "location": ["location", "Расположение"], "notes": ["notes", "Примечание", "description"]},
    "production_records": {"external_id": ["external_id", "id", "Код"], "title": ["title", "Наименование", "name"], "record_date": ["record_date", "date", "Дата"], "kind": ["kind", "Вид", "Тип"], "quantity": ["quantity", "Количество"], "unit": ["unit", "Единица"], "value_rub": ["value_rub", "amount", "Сумма"], "description": ["description", "Описание"], "department": ["department", "Подразделение"], "field": ["field", "Поле"], "responsible": ["responsible", "Ответственный"]},
    "expenses": {"external_id": ["external_id", "id", "Код"], "title": ["title", "Наименование", "name"], "record_date": ["record_date", "date", "Дата"], "value_rub": ["value_rub", "amount", "Сумма"], "category": ["category", "Категория"], "description": ["description", "Описание"]},
    "maintenance": {"external_id": ["external_id", "id", "Код"], "equipment_external_id": ["equipment_external_id", "КодОборудования", "equipment_id"], "equipment_name": ["equipment_name", "Оборудование"], "date": ["date", "Дата"], "kind": ["kind", "Вид"], "description": ["description", "Описание"], "cost": ["cost", "Стоимость"], "hours": ["hours", "Часы"], "responsible": ["responsible", "Ответственный"]},
    "documents": {"external_id": ["external_id", "id", "Код"], "title": ["title", "Наименование", "name"], "filename": ["filename", "Файл", "file"], "sha256": ["sha256", "Хеш"], "source": ["source", "Источник"], "doc_date": ["doc_date", "date", "Дата"], "ocr_text": ["ocr_text", "Текст", "text"]},
    "directories": {"external_id": ["external_id", "id", "Код"], "type": ["type", "Тип"], "name": ["name", "Наименование"], "kind": ["kind", "Вид"], "head": ["head", "Руководитель"]},
}


def _normalize_row(entity: str, raw: dict[str, Any], profile_mapping: dict[str, str] | None = None) -> dict[str, Any]:
    mapping = ALIASES.get(entity, {})
    out: dict[str, Any] = {}
    for target, names in mapping.items():
        candidates: list[str] = []
        if profile_mapping and profile_mapping.get(target):
            candidates.append(str(profile_mapping[target]))
        candidates.extend(names)
        for name in candidates:
            if name in raw and raw[name] not in (None, ""):
                out[target] = raw[name]
                break
    return out


def _fetch_1c_source(enterprise_id: str, entity: str) -> tuple[str, list[dict[str, Any]]]:
    config = _one_c_config()
    if config["mode"] == "stand":
        with pf.get_db() as (db, mode):
            rows = pf._q(db, "SELECT payload_json FROM platform_1c_stand WHERE enterprise_id = ? AND entity = ? ORDER BY external_id", (enterprise_id, entity))
        return "stand", [pf._json(row["payload_json"], {}) for row in rows]
    if not config["base_url"]:
        raise ValueError("Не указан base_url для OData 1С.")
    try:
        import httpx

        auth = (config["username"], pf.decrypt_secret(config["password_enc"])) if config["username"] else None
        odata = ONE_C_ENTITIES[entity]["odata"]
        url = config["base_url"].rstrip("/") + f"/odata/standard.odata/{odata}?$format=json"
        with httpx.Client(timeout=config["timeout"], auth=auth) as client:
            response = client.get(url)
        if not response.is_success:
            raise ValueError(f"1С OData вернула HTTP {response.status_code}: {response.text[:180]}")
        data = response.json()
        rows = data.get("value") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Ответ OData не содержит массив value.")
        return "odata", [row for row in rows if isinstance(row, dict)]
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"1С OData недоступна: {str(exc)[:250]}") from exc


def _is_duplicate(db: Any, enterprise_id: str, entity: str, normalized: dict[str, Any]) -> bool:
    ext = str(normalized.get("external_id") or "")
    if not ext:
        return False
    if entity == "equipment":
        return bool(pf._q(db, "SELECT id FROM platform_equipment WHERE enterprise_id = ? AND external_id = ?", (enterprise_id, ext)))
    if entity in {"production_records", "expenses"}:
        return bool(pf._q(db, "SELECT id FROM platform_production_records WHERE enterprise_id = ? AND external_id = ?", (enterprise_id, ext)))
    if entity == "documents":
        return bool(pf._q(db, "SELECT id FROM platform_documents WHERE enterprise_id = ? AND title = ? AND source LIKE '%1С%'", (enterprise_id, str(normalized.get("title") or ""))))
    if entity == "maintenance":
        return bool(pf._q(db, "SELECT id FROM platform_maintenance WHERE date = ? AND description = ?", (str(normalized.get("date") or ""), str(normalized.get("description") or ""))))
    if entity == "directories" and normalized.get("name"):
        if normalized.get("type") == "department":
            return bool(pf._q(db, "SELECT id FROM platform_departments WHERE enterprise_id = ? AND name = ?", (enterprise_id, normalized["name"])))
        if normalized.get("type") == "field":
            return bool(pf._q(db, "SELECT id FROM platform_fields WHERE enterprise_id = ? AND name = ?", (enterprise_id, normalized["name"])))
    return False


def preview_1c_import(enterprise_id: str, entity: str, *, profile_id: str = "") -> dict[str, Any]:
    if entity not in ONE_C_ENTITIES:
        raise ValueError("Неподдерживаемая сущность 1С.")
    mapping: dict[str, str] = {}
    if profile_id:
        profile = next((p for p in list_exchange_profiles(enterprise_id) if p["id"] == profile_id), None)
        if not profile:
            raise LookupError("Профиль обмена не найден.")
        if profile["entity"] != entity:
            raise ValueError("Профиль обмена относится к другой сущности.")
        mapping = profile.get("mapping") or {}
    source, raw_rows = _fetch_1c_source(enterprise_id, entity)
    with pf.get_db() as (db, mode):
        preview_rows = []
        new_count = 0
        dup_count = 0
        invalid_count = 0
        for raw in raw_rows:
            normalized = _normalize_row(entity, raw, mapping)
            duplicate = _is_duplicate(db, enterprise_id, entity, normalized)
            issues: list[str] = []
            if entity == "equipment" and not normalized.get("name"):
                issues.append("Не указано наименование оборудования")
            if entity in {"production_records", "expenses"} and not normalized.get("title"):
                issues.append("Не указано название записи")
            if entity == "maintenance" and not (normalized.get("equipment_external_id") or normalized.get("equipment_name")):
                issues.append("Не указано оборудование для обслуживания")
            if entity == "documents" and not normalized.get("title"):
                issues.append("Не указано название документа")
            if entity == "directories" and not (normalized.get("name") and normalized.get("type")):
                issues.append("Не указаны тип и наименование справочника")
            status = "invalid" if issues else ("duplicate" if duplicate else "new")
            if status == "duplicate":
                dup_count += 1
            elif status == "new":
                new_count += 1
            else:
                invalid_count += 1
            preview_rows.append({"source": raw, "normalized": normalized, "status": status, "issues": issues})
        preview_id = pf._new_id("imp")
        pf._x(db, "INSERT INTO platform_table_imports (id, enterprise_id, entity, filename, rows, status, mapping_json, preview_json, source_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (preview_id, enterprise_id, entity, f"1C:{source}", len(preview_rows), "preview", pf._dump({"source": source, "mapping": mapping, "profile_id": profile_id}), pf._dump(preview_rows), pf.sha256_bytes(pf._dump(raw_rows).encode("utf-8")), _now()))
        journal_id = pf._new_id("exj")
        pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "import", entity, "json", source, "preview", len(preview_rows), f"Предпросмотр импорта из 1С ({source}); новых: {new_count}, дублей: {dup_count}, требуют исправления: {invalid_count}.", pf.sha256_bytes(pf._dump(raw_rows).encode("utf-8")), _now()))
    return {"preview_id": preview_id, "entity": entity, "source": source, "rows_total": len(preview_rows), "new": new_count, "duplicates": dup_count, "invalid": invalid_count, "mapping": mapping, "profile_id": profile_id, "rows": preview_rows, "journal_id": journal_id, "note": "Импорт только добавляет новые записи после ручного подтверждения; дубли по external_id не перезаписываются.", "stand_warning": "Источник: учебный стенд 1С (имитация)." if source == "stand" else "Источник: настроенный OData 1С."}


def confirm_1c_import(enterprise_id: str, preview_id: str, *, actor: str = "") -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_table_imports WHERE id = ? AND enterprise_id = ?", (preview_id, enterprise_id))
        if not rows:
            raise LookupError("Предпросмотр импорта не найден.")
        if rows[0]["status"] not in {"preview", "partial"}:
            raise ValueError("Этот импорт уже подтверждён или недоступен.")
        entity = str(rows[0]["entity"])
        preview_rows = pf._json(rows[0].get("preview_json"), [])
        source_hash = str(rows[0].get("source_hash") or "")
    created = 0
    skipped = 0
    errors: list[str] = []
    for item in preview_rows:
        if item.get("status") in {"duplicate", "invalid"}:
            skipped += 1
            continue
        normalized = item.get("normalized") or {}
        try:
            with pf.get_db() as (db, mode):
                if _is_duplicate(db, enterprise_id, entity, normalized):
                    skipped += 1
                    continue
                if entity == "equipment":
                    if not normalized.get("name"):
                        skipped += 1
                        continue
                    payload = dict(normalized)
                    payload["source"] = "1C"
                    payload["external_id"] = str(normalized.get("external_id") or "")
                    pf.create_equipment(enterprise_id, payload)
                elif entity in {"production_records", "expenses"}:
                    payload = {"title": str(normalized.get("title") or "Запись из 1С"), "record_date": str(normalized.get("record_date") or _now()[:10])[:40], "kind": "expense" if entity == "expenses" else str(normalized.get("kind") or "record"), "quantity": pf._num(normalized.get("quantity")), "unit": str(normalized.get("unit") or ""), "value_rub": pf._num(normalized.get("value_rub")), "description": str(normalized.get("description") or ""), "source": "1C", "responsible": str(normalized.get("responsible") or ""), "external_id": str(normalized.get("external_id") or ""), "meta": {"from_1c": True, "category": normalized.get("category", "Прочее")}}
                    pf.create_production_record(enterprise_id, payload)
                elif entity == "maintenance":
                    ext = str(normalized.get("equipment_external_id") or "")
                    equip = pf._q(db, "SELECT id FROM platform_equipment WHERE enterprise_id = ? AND (external_id = ? OR id = ? OR inventory_no = ?) LIMIT 1", (enterprise_id, ext, ext, ext))
                    if not equip:
                        errors.append(f"Оборудование {ext or normalized.get('equipment_name') or '—'} не найдено")
                        skipped += 1
                        continue
                    pf.add_maintenance(equip[0]["id"], normalized)
                elif entity == "documents":
                    payload = dict(normalized)
                    payload["source"] = str(normalized.get("source") or "1С")
                    pf.add_document(enterprise_id, payload)
                elif entity == "directories":
                    if normalized.get("type") == "department" and normalized.get("name"):
                        if not pf._q(db, "SELECT id FROM platform_departments WHERE enterprise_id = ? AND name = ?", (enterprise_id, normalized["name"])):
                            pf.create_department(enterprise_id, {"name": normalized["name"], "kind": normalized.get("kind") or "other", "head": normalized.get("head") or ""})
                        else:
                            skipped += 1
                            continue
                    elif normalized.get("type") == "field" and normalized.get("name"):
                        if not pf._q(db, "SELECT id FROM platform_fields WHERE enterprise_id = ? AND name = ?", (enterprise_id, normalized["name"])):
                            pf.create_field(enterprise_id, {"name": normalized["name"], "crop": normalized.get("crop") or "", "area_ha": pf._num(normalized.get("area_ha"))})
                        else:
                            skipped += 1
                            continue
                else:
                    skipped += 1
                    continue
            created += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc)[:180])
            skipped += 1
    with pf.get_db() as (db, mode):
        next_status = "partial" if errors else "applied"
        pf._x(db, "UPDATE platform_table_imports SET status=? WHERE id=?", (next_status, preview_id))
        journal_id = pf._new_id("exj")
        message = f"Импорт из 1С подтверждён: создано {created}, пропущено {skipped}." + (f" Ошибки: {errors[:2]}" if errors else "")
        pf._x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (journal_id, enterprise_id, "import", entity, "json", "confirmed", "partial" if errors else "exported", created, message, source_hash, _now()))
    return {"ok": not errors, "created": created, "skipped": skipped, "errors": errors, "retryable": bool(errors), "status": "partial" if errors else "applied", "journal_id": journal_id, "message": message, "actor": actor}
