"""KARDON 3.0 platform domain: farm model, equipment, health, memory, land, production.

The platform uses a small dialect-neutral SQL layer over SQLite (desktop default)
or PostgreSQL (corporate mode configured in Integrations). Existing KARDON
analysis, OCR, model runtime and report helpers are reused; new tables are
prefixed with ``platform_`` and added without touching legacy tables.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
import sqlite3
import uuid
import zipfile
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[2]
DEMO_ROOT = ROOT / "platform_demo"

SCHEMA_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS platform_config (key TEXT PRIMARY KEY, value TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_enterprises (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
        region TEXT NOT NULL DEFAULT '', is_demo INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_departments (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'crop',
        head TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_land_parcels (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, name TEXT NOT NULL, area_ha REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'candidate', purpose TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
        history_notes TEXT NOT NULL DEFAULT '', soil_json TEXT NOT NULL DEFAULT '{}', climate_json TEXT NOT NULL DEFAULT '{}',
        geo_json TEXT NOT NULL DEFAULT '{}', cost_json TEXT NOT NULL DEFAULT '{}', known_json TEXT NOT NULL DEFAULT '[]',
        missing_json TEXT NOT NULL DEFAULT '[]', assets_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_fields (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, department_id TEXT NOT NULL DEFAULT '', parcel_id TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL, crop TEXT NOT NULL DEFAULT '', area_ha REAL NOT NULL DEFAULT 0, soil TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_equipment (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, department_id TEXT NOT NULL DEFAULT '', name TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'other', manufacturer TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
        serial TEXT NOT NULL DEFAULT '', inventory_no TEXT NOT NULL DEFAULT '', acquired_at TEXT NOT NULL DEFAULT '',
        responsible TEXT NOT NULL DEFAULT '', location TEXT NOT NULL DEFAULT '', status_override TEXT NOT NULL DEFAULT '',
        retired_at TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
        external_id TEXT NOT NULL DEFAULT '', meta_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_maintenance (
        id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, date TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT 'maintenance',
        description TEXT NOT NULL DEFAULT '', cost REAL NOT NULL DEFAULT 0, hours REAL NOT NULL DEFAULT 0,
        responsible TEXT NOT NULL DEFAULT '', document_id TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_metrics (
        id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, recorded_at TEXT NOT NULL, metric TEXT NOT NULL,
        value REAL NOT NULL, unit TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', meta_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_incidents (
        id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, date TEXT NOT NULL, title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', severity TEXT NOT NULL DEFAULT 'medium',
        verification_status TEXT NOT NULL DEFAULT 'reported', responsible TEXT NOT NULL DEFAULT '',
        conclusion TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_state_history (
        id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, changed_at TEXT NOT NULL, previous_state TEXT NOT NULL DEFAULT '',
        new_state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
        incident_id TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_production_records (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, department_id TEXT NOT NULL DEFAULT '', field_id TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT 'record', title TEXT NOT NULL, record_date TEXT NOT NULL, quantity REAL NOT NULL DEFAULT 0,
        unit TEXT NOT NULL DEFAULT '', value_rub REAL NOT NULL DEFAULT 0, description TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT '', responsible TEXT NOT NULL DEFAULT '', external_id TEXT NOT NULL DEFAULT '',
        meta_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_observations (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, department_id TEXT NOT NULL DEFAULT '', field_id TEXT NOT NULL DEFAULT '',
        parcel_id TEXT NOT NULL DEFAULT '', equipment_id TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT 'plant',
        title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', observed_at TEXT NOT NULL, author TEXT NOT NULL DEFAULT '',
        evidence_type TEXT NOT NULL DEFAULT 'observation', payload_json TEXT NOT NULL DEFAULT '{}',
        image_path TEXT NOT NULL DEFAULT '', review_status TEXT NOT NULL DEFAULT 'pending', reviewer TEXT NOT NULL DEFAULT '',
        review_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_memory_entries (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'observation',
        category TEXT NOT NULL DEFAULT 'general', title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '',
        author TEXT NOT NULL DEFAULT '', observed_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active',
        tags TEXT NOT NULL DEFAULT '', linked_json TEXT NOT NULL DEFAULT '[]', source_document_id TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_memory_links (
        id TEXT PRIMARY KEY, entry_id TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_memory_history (
        id TEXT PRIMARY KEY, entry_id TEXT NOT NULL, action TEXT NOT NULL, changed_at TEXT NOT NULL,
        actor TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', snapshot_json TEXT NOT NULL DEFAULT '{}')""",
    """CREATE TABLE IF NOT EXISTS platform_documents (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, title TEXT NOT NULL, filename TEXT NOT NULL DEFAULT '',
        file_path TEXT NOT NULL DEFAULT '', sha256 TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
        doc_date TEXT NOT NULL DEFAULT '', ocr_text TEXT NOT NULL DEFAULT '', engine TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'new', linked_json TEXT NOT NULL DEFAULT '[]', material_id TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_exchange_journal (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL DEFAULT '', direction TEXT NOT NULL, entity TEXT NOT NULL, format TEXT NOT NULL DEFAULT 'json',
        mode TEXT NOT NULL DEFAULT 'stand', status TEXT NOT NULL DEFAULT 'preview', rows INTEGER NOT NULL DEFAULT 0,
        message TEXT NOT NULL DEFAULT '', external_id TEXT NOT NULL DEFAULT '', payload_hash TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_1c_stand (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL DEFAULT '', entity TEXT NOT NULL, external_id TEXT NOT NULL, payload_json TEXT NOT NULL, updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_demo_ops (
        id TEXT PRIMARY KEY, equipment_id TEXT NOT NULL, name TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'stopped',
        reason TEXT NOT NULL DEFAULT '', responsible TEXT NOT NULL DEFAULT '', confirmed_by TEXT NOT NULL DEFAULT '',
        confirmed_at TEXT NOT NULL DEFAULT '', started_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
        log_json TEXT NOT NULL DEFAULT '[]')""",
    """CREATE TABLE IF NOT EXISTS platform_notifications (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '',
        target TEXT NOT NULL DEFAULT '', read INTEGER NOT NULL DEFAULT 0, meta_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_table_imports (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, entity TEXT NOT NULL, filename TEXT NOT NULL DEFAULT '',
        rows INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'preview', mapping_json TEXT NOT NULL DEFAULT '{}',
        preview_json TEXT NOT NULL DEFAULT '[]', source_hash TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_users (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, username TEXT NOT NULL, display_name TEXT NOT NULL DEFAULT '',
        role TEXT NOT NULL DEFAULT 'observer', password_hash TEXT NOT NULL DEFAULT '', salt TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, last_login TEXT NOT NULL DEFAULT '')""",
    """CREATE TABLE IF NOT EXISTS platform_sessions (
        id TEXT PRIMARY KEY, user_id TEXT NOT NULL, token_hash TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_system_events (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT 'system',
        level TEXT NOT NULL DEFAULT 'info', title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        actor TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_exchange_profiles (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL DEFAULT '', name TEXT NOT NULL, direction TEXT NOT NULL DEFAULT 'import',
        entity TEXT NOT NULL, mode TEXT NOT NULL DEFAULT 'stand', format TEXT NOT NULL DEFAULT 'json',
        mapping_json TEXT NOT NULL DEFAULT '{}', filters_json TEXT NOT NULL DEFAULT '{}', updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_import_jobs (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'documents',
        filename TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'applied', report_json TEXT NOT NULL DEFAULT '{}',
        created_ids_json TEXT NOT NULL DEFAULT '[]', created_by TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS platform_entity_links (
        id TEXT PRIMARY KEY, enterprise_id TEXT NOT NULL, source_type TEXT NOT NULL, source_id TEXT NOT NULL,
        target_type TEXT NOT NULL, target_id TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'confirmed',
        note TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)""",
]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_pf_ent ON platform_fields(enterprise_id)",
    "CREATE INDEX IF NOT EXISTS idx_pe_ent ON platform_equipment(enterprise_id)",
    "CREATE INDEX IF NOT EXISTS idx_pm_equip ON platform_metrics(equipment_id, recorded_at)",
    "CREATE INDEX IF NOT EXISTS idx_pi_equip ON platform_incidents(equipment_id)",
    "CREATE INDEX IF NOT EXISTS idx_psh_equip ON platform_state_history(equipment_id, changed_at)",
    "CREATE INDEX IF NOT EXISTS idx_pr_ent ON platform_production_records(enterprise_id, record_date)",
    "CREATE INDEX IF NOT EXISTS idx_pobs_ent ON platform_observations(enterprise_id, observed_at)",
    "CREATE INDEX IF NOT EXISTS idx_pmem_ent ON platform_memory_entries(enterprise_id, observed_at)",
    "CREATE INDEX IF NOT EXISTS idx_pml_entry ON platform_memory_links(entry_id)",
    "CREATE INDEX IF NOT EXISTS idx_pdoc_ent ON platform_documents(enterprise_id)",
    "CREATE INDEX IF NOT EXISTS idx_pmaint_equip ON platform_maintenance(equipment_id, date)",
    "CREATE INDEX IF NOT EXISTS idx_pevents_ent ON platform_system_events(enterprise_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_pusers_ent ON platform_users(enterprise_id, username)",
    "CREATE INDEX IF NOT EXISTS idx_pjobs_ent ON platform_import_jobs(enterprise_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_pelinks_ent ON platform_entity_links(enterprise_id, created_at)",
]

EQUIPMENT_CATEGORIES: dict[str, str] = {
    "agri_drone": "Сельскохозяйственный беспилотник",
    "ground_machinery": "Наземная сельскохозяйственная техника",
    "livestock_equipment": "Оборудование животноводческого комплекса",
    "poultry_equipment": "Оборудование птицефабрики",
    "feeding": "Система кормления",
    "cleaning": "Оборудование уборки помещений",
    "stationary_sensor": "Стационарный датчик",
    "other": "Прочее производственное оборудование",
}

HEALTH_STATES: dict[str, str] = {
    "operational": "Исправно",
    "attention": "Требуется внимание",
    "check": "Требуется проверка",
    "fault": "Зарегистрирована неисправность",
    "retired": "Выведено из эксплуатации",
    "insufficient_data": "Недостаточно данных",
}

MEMORY_KINDS: dict[str, str] = {
    "observation": "Наблюдение",
    "assumption": "Предположение",
    "confirmed_fact": "Подтверждённый факт",
    "decision": "Принятое решение",
    "recommendation": "Рекомендация",
}

MEMORY_CATEGORIES: dict[str, str] = {
    "field": "Поле и земля",
    "equipment": "Оборудование",
    "crop": "Растениеводство",
    "livestock": "Животноводство",
    "poultry": "Птицеводство",
    "economics": "Экономика",
    "documents": "Документы",
    "general": "Общее",
}

ENTERPRISE_PROFILES: dict[str, dict[str, Any]] = {
    "mixed": {"label": "Смешанное хозяйство", "departments": ["crop", "livestock", "poultry", "other"], "sections": ["farm", "equipment", "land", "production", "memory", "integrations"], "description": "Растениеводство, животноводство, птицеводство и служба техники."},
    "crop": {"label": "Растениеводческое хозяйство", "departments": ["crop", "other"], "sections": ["farm", "equipment", "land", "production", "memory", "integrations"], "description": "Поля, участки, техника, растениеводство и склад/обслуживание."},
    "livestock": {"label": "Животноводческое хозяйство", "departments": ["livestock", "other"], "sections": ["farm", "equipment", "production", "memory", "integrations"], "description": "Ферма, кормление, оборудование и производственные показатели."},
    "poultry": {"label": "Птицеводческое хозяйство", "departments": ["poultry", "other"], "sections": ["farm", "equipment", "production", "memory", "integrations"], "description": "Птичники, клеточные линии, корма и агрегированные показатели."},
    "education": {"label": "Научно-образовательное хозяйство", "departments": ["crop", "livestock", "poultry", "other"], "sections": ["farm", "equipment", "land", "production", "memory", "integrations"], "description": "Учебное предприятие с лабораторными и демонстрационными материалами."},
}


def profile_info(profile: str) -> dict[str, Any]:
    key = profile if profile in ENTERPRISE_PROFILES else "mixed"
    return {"id": key, **ENTERPRISE_PROFILES[key]}

# Health rules operate on imported diagnostic measurements; they are threshold
# rules over available data, not a certified condition monitor or an invented
# "health index".
METRIC_RULES: dict[str, dict[str, Any]] = {
    "vibration": {"label": "Вибрация", "unit": "g", "attention": 0.30, "check": 0.50, "direction": "high"},
    "motor_temp": {"label": "Температура двигателя", "unit": "°C", "attention": 70.0, "check": 82.0, "direction": "high"},
    "battery_voltage": {"label": "Напряжение батареи", "unit": "В", "attention": 44.0, "check": 40.0, "direction": "low"},
    "current": {"label": "Ток", "unit": "А", "attention": 18.0, "check": 24.0, "direction": "high"},
    "temperature": {"label": "Температура", "unit": "°C", "attention": 32.0, "check": 38.0, "direction": "high"},
    "humidity": {"label": "Влажность", "unit": "%", "attention": 75.0, "check": 85.0, "direction": "high"},
    "soil_moisture": {"label": "Влажность почвы", "unit": "д.е.", "attention": 0.15, "check": 0.10, "direction": "low"},
    "load": {"label": "Нагрузка", "unit": "д.е.", "attention": 0.80, "check": 0.95, "direction": "high"},
}

_SCHEMA_READY: set[tuple[str, str]] = set()


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def config_path() -> Path:
    return data_dir() / "platform" / "config.json"


def media_dir() -> Path:
    path = data_dir() / "platform" / "media"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def load_config() -> dict[str, Any]:
    path = config_path()
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except (OSError, ValueError):
            pass
    return {"mode": "sqlite"}


def save_config(config: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _fernet():
    from cryptography.fernet import Fernet

    key_path = data_dir() / "keys" / "platform.key"
    if not key_path.exists():
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_bytes(Fernet.generate_key())
    return Fernet(key_path.read_bytes().strip())


def encrypt_secret(value: str) -> str:
    if not value:
        return ""
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    if not value:
        return ""
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except Exception:  # noqa: BLE001
        return ""


def active_mode() -> str:
    env = os.environ.get("KARDON_PLATFORM_MODE", "").strip().lower()
    if env in {"sqlite", "postgres"}:
        return env
    mode = str(load_config().get("mode") or "sqlite").lower()
    return mode if mode in {"sqlite", "postgres"} else "sqlite"


def _connect_backend(mode: str):
    if mode == "postgres":
        import psycopg

        cfg = load_config().get("postgres") or {}
        password = decrypt_secret(str(cfg.get("password_enc") or ""))
        kwargs = {
            "host": str(cfg.get("host") or "127.0.0.1"),
            "port": int(cfg.get("port") or 5432),
            "dbname": str(cfg.get("dbname") or "kardon"),
            "user": str(cfg.get("user") or "kardon"),
            "password": password,
            "connect_timeout": 5,
            "application_name": "kardon-platform",
        }
        if cfg.get("sslmode"):
            kwargs["sslmode"] = str(cfg["sslmode"])
        conn = psycopg.connect(**kwargs)
        return conn, "postgres"
    from kardon.core import storage

    path = Path(storage.DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn, "sqlite"


def _row_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return dict(row)
    return dict(row)


MIGRATION_COLUMNS = [
    ("platform_enterprises", "profile", "TEXT NOT NULL DEFAULT 'mixed'"),
    ("platform_land_parcels", "economics_json", "TEXT NOT NULL DEFAULT '{}'"),
    ("platform_documents", "import_job_id", "TEXT NOT NULL DEFAULT ''"),
    ("platform_production_records", "import_job_id", "TEXT NOT NULL DEFAULT ''"),
    ("platform_memory_entries", "context_json", "TEXT NOT NULL DEFAULT '{}'"),
    ("platform_memory_entries", "outcome_json", "TEXT NOT NULL DEFAULT '{}'"),
]


def _migrate_columns(conn: Any, mode: str) -> None:
    """Additive column migrations for databases created by earlier 3.0 builds."""
    if mode == "postgres":
        with conn.cursor() as cur:
            for table, column, ddl in MIGRATION_COLUMNS:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {ddl}")
        conn.commit()
        return
    for table, column, ddl in MIGRATION_COLUMNS:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        except sqlite3.OperationalError as exc:
            if "duplicate column" not in str(exc).lower():
                raise
    conn.commit()


def _prepare(conn, mode: str, key: str) -> None:
    if (mode, key) in _SCHEMA_READY:
        return
    if mode == "postgres":
        with conn.cursor() as cur:
            for statement in SCHEMA_STATEMENTS + INDEXES:
                cur.execute(statement)
        conn.commit()
    else:
        conn.executescript(";\n".join(SCHEMA_STATEMENTS + INDEXES))
        conn.commit()
    _migrate_columns(conn, mode)
    _SCHEMA_READY.add((mode, key))


def _dialect_key(mode: str) -> str:
    if mode == "postgres":
        cfg = load_config().get("postgres") or {}
        return f"{cfg.get('host')}:{cfg.get('port')}:{cfg.get('dbname')}:{cfg.get('user')}"
    from kardon.core import storage

    return str(Path(storage.DEFAULT_DB).resolve())


@contextmanager
def get_db() -> Iterator[tuple[Any, str]]:
    mode = active_mode()
    conn, mode = _connect_backend(mode)
    key = _dialect_key(mode)
    if mode == "postgres":
        _prepare(conn, mode, key)
    else:
        _prepare(conn, mode, key)
    try:
        yield conn, mode
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _q(db: Any, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> list[dict[str, Any]]:
    mode = active_mode()
    text = sql.replace("?", "%s") if mode == "postgres" else sql
    if mode == "postgres":
        from psycopg.rows import dict_row

        with db.cursor(row_factory=dict_row) as cur:
            cur.execute(text, params)
            if cur.description is None:
                return []
            return [dict(row) for row in cur.fetchall()]
    cur = db.execute(text, params)
    return [dict(row) for row in cur.fetchall()]


def _x(db: Any, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> None:
    mode = active_mode()
    text = sql.replace("?", "%s") if mode == "postgres" else sql
    if mode == "postgres":
        with db.cursor() as cur:
            cur.execute(text, params)
    else:
        db.execute(text, params)


def _json(value: Any, default: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value) if value else default
    except (TypeError, ValueError):
        return default


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _demo_root() -> Path:
    candidates = []
    if os.environ.get("KARDON_PLATFORM_DEMO"):
        candidates.append(Path(os.environ["KARDON_PLATFORM_DEMO"]))
    meipass = getattr(os.sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "platform_demo")
    candidates.append(ROOT / "platform_demo")
    for path in candidates:
        if path.is_dir():
            return path
    return ROOT / "platform_demo"


def demo_asset(relative: str) -> Path | None:
    root = _demo_root().resolve()
    target = (root / relative).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


# ---------------------------------------------------------------- enterprise


def ensure_default_enterprise() -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_enterprises WHERE is_demo = 0 ORDER BY created_at LIMIT 1")
        if rows:
            return rows[0]
        enterprise = {
            "id": _new_id("ent"),
            "name": "Моё хозяйство",
            "description": "Рабочее пространство предприятия. Добавьте подразделения, поля и оборудование или откройте демонстрационное хозяйство.",
            "region": "",
            "is_demo": 0,
            "profile": "mixed",
            "created_at": now_iso(),
        }
        _x(
            db,
            "INSERT INTO platform_enterprises (id, name, description, region, is_demo, profile, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (enterprise["id"], enterprise["name"], enterprise["description"], enterprise["region"], 0, "mixed", enterprise["created_at"]),
        )
        return enterprise


def list_enterprises() -> list[dict[str, Any]]:
    ensure_default_enterprise()
    with get_db() as (db, mode):
        return _q(db, "SELECT * FROM platform_enterprises ORDER BY is_demo, created_at")


def get_enterprise(enterprise_id: str) -> dict[str, Any] | None:
    ensure_default_enterprise()
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_enterprises WHERE id = ?", (enterprise_id,))
        return rows[0] if rows else None


def create_enterprise(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название предприятия.")
    profile = str(payload.get("profile") or "mixed")
    if profile not in ENTERPRISE_PROFILES:
        profile = "mixed"
    enterprise = {
        "id": _new_id("ent"),
        "name": name[:160],
        "description": str(payload.get("description") or "")[:2000],
        "region": str(payload.get("region") or "")[:160],
        "is_demo": 0,
        "profile": profile,
        "created_at": now_iso(),
    }
    with get_db() as (db, mode):
        _x(
            db,
            "INSERT INTO platform_enterprises (id, name, description, region, is_demo, profile, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (enterprise["id"], enterprise["name"], enterprise["description"], enterprise["region"], 0, profile, enterprise["created_at"]),
        )
    return enterprise


def update_enterprise(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        current = _require_enterprise(db, enterprise_id)
        name = str(payload.get("name") if payload.get("name") is not None else current.get("name")).strip()
        if not name:
            raise ValueError("Укажите название предприятия.")
        profile = str(payload.get("profile") if payload.get("profile") is not None else current.get("profile") or "mixed")
        if profile not in ENTERPRISE_PROFILES:
            raise ValueError("Неизвестный профиль предприятия.")
        description = str(payload.get("description") if payload.get("description") is not None else current.get("description") or "")[:2000]
        region = str(payload.get("region") if payload.get("region") is not None else current.get("region") or "")[:160]
        _x(db, "UPDATE platform_enterprises SET name=?, description=?, region=?, profile=? WHERE id=?", (name[:160], description, region, profile, enterprise_id))
        return _require_enterprise(db, enterprise_id)


def _require_enterprise(db: Any, enterprise_id: str) -> dict[str, Any]:
    rows = _q(db, "SELECT * FROM platform_enterprises WHERE id = ?", (enterprise_id,))
    if not rows:
        raise LookupError("Предприятие не найдено.")
    return rows[0]


# --------------------------------------------------------------- departments


def list_departments(enterprise_id: str) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        return _q(db, "SELECT * FROM platform_departments WHERE enterprise_id = ? ORDER BY kind, name", (enterprise_id,))


def create_department(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название подразделения.")
    kind = str(payload.get("kind") or "crop")
    if kind not in {"crop", "livestock", "poultry", "other"}:
        kind = "other"
    item = {
        "id": _new_id("dep"),
        "enterprise_id": enterprise_id,
        "name": name[:160],
        "kind": kind,
        "head": str(payload.get("head") or "")[:160],
        "notes": str(payload.get("notes") or "")[:2000],
        "created_at": now_iso(),
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_departments (id, enterprise_id, name, kind, head, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["name"], kind, item["head"], item["notes"], item["created_at"]),
        )
    return item


# --------------------------------------------------------------------- land


def _public_parcel(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    for key, out in (("soil_json", "soil"), ("climate_json", "climate"), ("geo_json", "geo"), ("cost_json", "cost_assumptions"), ("economics_json", "economics"), ("known_json", "known"), ("missing_json", "missing"), ("assets_json", "assets")):
        item[out] = _json(item.pop(key, None), {} if out in ("soil", "climate", "geo", "cost_assumptions", "economics") else [])
    item["is_demo"] = bool(item.get("is_demo"))
    item["total_cost"] = _sum_costs(item.get("cost_assumptions") or {})
    return item


def list_parcels(enterprise_id: str) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_land_parcels WHERE enterprise_id = ? ORDER BY status, name", (enterprise_id,))
        return [_public_parcel(row) for row in rows]


def _parcel_raw(db: Any, parcel_id: str) -> dict[str, Any] | None:
    rows = _q(db, "SELECT * FROM platform_land_parcels WHERE id = ?", (parcel_id,))
    return rows[0] if rows else None


def get_parcel(parcel_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        row = _parcel_raw(db, parcel_id)
        if not row:
            return None
        item = _public_parcel(row)
        item["fields"] = _q(db, "SELECT * FROM platform_fields WHERE parcel_id = ?", (parcel_id,))
        item["documents"] = _list_documents_for(db, "parcel", parcel_id)
        item["memory"] = _memory_for_entity(db, "parcel", parcel_id)
        item["observations"] = _q(db, "SELECT * FROM platform_observations WHERE parcel_id = ? ORDER BY observed_at DESC LIMIT 30", (parcel_id,))
        for obs in item["observations"]:
            obs["payload"] = _json(obs.get("payload_json"), {})
        return item


PARCEL_TERRAIN_PREFIX = "terrain:"


def _terrain_for_parcel_assets(assets: list[Any]) -> list[dict[str, Any]]:
    from kardon.core import terrain

    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in assets:
        value = str(raw or "")
        if not value.startswith(PARCEL_TERRAIN_PREFIX):
            continue
        model_id = value[len(PARCEL_TERRAIN_PREFIX):]
        if model_id in seen:
            continue
        seen.add(model_id)
        model = terrain.get_model(model_id)
        if model is not None:
            result.append(model)
    return result


def parcel_materials(parcel_id: str) -> dict[str, Any]:
    """Linked 3D/terrain materials of a real parcel; no demo substitution."""
    parcel = get_parcel(parcel_id)
    if parcel is None:
        raise LookupError("Участок не найден.")
    assets = list(parcel.get("assets") or [])
    return {
        "parcel_id": parcel_id,
        "items": _terrain_for_parcel_assets(assets),
        "assets": assets,
        "documents": parcel.get("documents") or [],
        "total_assets": len(assets),
    }


def _save_parcel_assets(db: Any, parcel_id: str, assets: list[Any]) -> None:
    _x(
        db,
        "UPDATE platform_land_parcels SET assets_json = ?, updated_at = ? WHERE id = ?",
        (_dump(assets), now_iso(), parcel_id),
    )


def import_parcel_material(parcel_id: str, incoming_path: Path, filename: str, *, name: str = "", source: str = "") -> dict[str, Any]:
    """Import a real terrain/material file and link it to one parcel."""
    from kardon.core import terrain

    parcel = get_parcel(parcel_id)
    if parcel is None:
        incoming_path.unlink(missing_ok=True)
        raise LookupError("Участок не найден.")
    model = terrain.import_file(incoming_path, filename, name=name, source=source)
    try:
        assets = [item for item in (parcel.get("assets") or []) if str(item) != f"{PARCEL_TERRAIN_PREFIX}{model['id']}"]
        assets.append(f"{PARCEL_TERRAIN_PREFIX}{model['id']}")
        with get_db() as (db, mode):
            _require_parcel_row(db, parcel_id)
            _save_parcel_assets(db, parcel_id, assets)
    except Exception:
        terrain.delete_model(str(model["id"]))
        raise
    return model


def link_parcel_material(parcel_id: str, model_id: str) -> dict[str, Any]:
    from kardon.core import terrain

    model = terrain.get_model(model_id)
    if model is None:
        raise LookupError("Материал не найден.")
    parcel = get_parcel(parcel_id)
    if parcel is None:
        raise LookupError("Участок не найден.")
    assets = list(parcel.get("assets") or [])
    marker = f"{PARCEL_TERRAIN_PREFIX}{model_id}"
    if marker not in assets:
        assets.append(marker)
        with get_db() as (db, mode):
            _require_parcel_row(db, parcel_id)
            _save_parcel_assets(db, parcel_id, assets)
    return {"parcel_id": parcel_id, "item": model}


def unlink_parcel_material(parcel_id: str, model_id: str) -> dict[str, Any]:
    parcel = get_parcel(parcel_id)
    if parcel is None:
        raise LookupError("Участок не найден.")
    marker = f"{PARCEL_TERRAIN_PREFIX}{model_id}"
    assets = [item for item in (parcel.get("assets") or []) if str(item) != marker]
    with get_db() as (db, mode):
        _require_parcel_row(db, parcel_id)
        _save_parcel_assets(db, parcel_id, assets)
    return {"ok": True, "parcel_id": parcel_id, "removed": model_id}


def _require_parcel_row(db: Any, parcel_id: str) -> None:
    if not _parcel_raw(db, parcel_id):
        raise LookupError("Участок не найден.")


def create_parcel(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название участка.")
    now = now_iso()
    parcel = {
        "id": _new_id("par"),
        "enterprise_id": enterprise_id,
        "name": name[:160],
        "area_ha": float(payload.get("area_ha") or 0),
        "status": str(payload.get("status") or "candidate"),
        "purpose": str(payload.get("purpose") or "")[:300],
        "description": str(payload.get("description") or "")[:3000],
        "history_notes": str(payload.get("history_notes") or "")[:4000],
        "soil_json": _dump(payload.get("soil") or {}),
        "climate_json": _dump(payload.get("climate") or {}),
        "geo_json": _dump(payload.get("geo") or {}),
        "cost_json": _dump(payload.get("cost_assumptions") or {}),
        "economics_json": _dump(payload.get("economics") or {}),
        "known_json": _dump(payload.get("known") or []),
        "missing_json": _dump(payload.get("missing") or []),
        "assets_json": _dump(payload.get("assets") or []),
        "created_at": now,
        "updated_at": now,
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_land_parcels (id, enterprise_id, name, area_ha, status, purpose, description, history_notes, soil_json, climate_json, geo_json, cost_json, economics_json, known_json, missing_json, assets_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (parcel["id"], enterprise_id, parcel["name"], parcel["area_ha"], parcel["status"], parcel["purpose"], parcel["description"], parcel["history_notes"], parcel["soil_json"], parcel["climate_json"], parcel["geo_json"], parcel["cost_json"], parcel["economics_json"], parcel["known_json"], parcel["missing_json"], parcel["assets_json"], now, now),
        )
        return _public_parcel(parcel)


def update_parcel(parcel_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        row = _parcel_raw(db, parcel_id)
        if not row:
            raise LookupError("Участок не найден.")
        current = _public_parcel(row)
        merged = {
            "name": str(payload.get("name") or current["name"]),
            "area_ha": float(payload.get("area_ha") if payload.get("area_ha") is not None else current["area_ha"]),
            "status": str(payload.get("status") or current["status"]),
            "purpose": str(payload.get("purpose") if payload.get("purpose") is not None else current["purpose"]),
            "description": str(payload.get("description") if payload.get("description") is not None else current["description"]),
            "history_notes": str(payload.get("history_notes") if payload.get("history_notes") is not None else current["history_notes"]),
            "soil": payload.get("soil") if payload.get("soil") is not None else current["soil"],
            "climate": payload.get("climate") if payload.get("climate") is not None else current["climate"],
            "geo": payload.get("geo") if payload.get("geo") is not None else current["geo"],
            "cost_assumptions": payload.get("cost_assumptions") if payload.get("cost_assumptions") is not None else current["cost_assumptions"],
            "economics": payload.get("economics") if payload.get("economics") is not None else current.get("economics") or {},
            "known": payload.get("known") if payload.get("known") is not None else current["known"],
            "missing": payload.get("missing") if payload.get("missing") is not None else current["missing"],
            "assets": payload.get("assets") if payload.get("assets") is not None else current["assets"],
        }
        _x(
            db,
            "UPDATE platform_land_parcels SET name=?, area_ha=?, status=?, purpose=?, description=?, history_notes=?, soil_json=?, climate_json=?, geo_json=?, cost_json=?, economics_json=?, known_json=?, missing_json=?, assets_json=?, updated_at=? WHERE id=?",
            (merged["name"][:160], merged["area_ha"], merged["status"], merged["purpose"][:300], merged["description"][:3000], merged["history_notes"][:4000], _dump(merged["soil"]), _dump(merged["climate"]), _dump(merged["geo"]), _dump(merged["cost_assumptions"]), _dump(merged["economics"]), _dump(merged["known"]), _dump(merged["missing"]), _dump(merged["assets"]), now_iso(), parcel_id),
        )
        return _public_parcel(_parcel_raw(db, parcel_id) or row)


# ------------------------------------------------------------------- fields


def list_fields(enterprise_id: str) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        rows = _q(
            db,
            "SELECT f.*, d.name AS department_name, p.name AS parcel_name FROM platform_fields f LEFT JOIN platform_departments d ON d.id = f.department_id LEFT JOIN platform_land_parcels p ON p.id = f.parcel_id WHERE f.enterprise_id = ? ORDER BY f.name",
            (enterprise_id,),
        )
        return rows


def create_field(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название поля.")
    now = now_iso()
    item = {
        "id": _new_id("fld"),
        "enterprise_id": enterprise_id,
        "department_id": str(payload.get("department_id") or ""),
        "parcel_id": str(payload.get("parcel_id") or ""),
        "name": name[:160],
        "crop": str(payload.get("crop") or "")[:120],
        "area_ha": float(payload.get("area_ha") or 0),
        "soil": str(payload.get("soil") or "")[:300],
        "notes": str(payload.get("notes") or "")[:3000],
        "created_at": now,
        "updated_at": now,
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_fields (id, enterprise_id, department_id, parcel_id, name, crop, area_ha, soil, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["department_id"], item["parcel_id"], item["name"], item["crop"], item["area_ha"], item["soil"], item["notes"], now, now),
        )
    return item


def get_field(field_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        rows = _q(
            db,
            "SELECT f.*, d.name AS department_name, p.name AS parcel_name FROM platform_fields f LEFT JOIN platform_departments d ON d.id = f.department_id LEFT JOIN platform_land_parcels p ON p.id = f.parcel_id WHERE f.id = ?",
            (field_id,),
        )
        if not rows:
            return None
        field = rows[0]
        field["parcel"] = _public_parcel(_parcel_raw(db, field["parcel_id"])) if field.get("parcel_id") and _parcel_raw(db, field["parcel_id"]) else None
        field["observations"] = _list_observations_for(db, field_id=field_id)
        field["memory"] = _memory_for_entity(db, "field", field_id)
        field["documents"] = _list_documents_for(db, "field", field_id)
        field["production"] = _q(db, "SELECT * FROM platform_production_records WHERE field_id = ? ORDER BY record_date DESC LIMIT 100", (field_id,))
        field["equipment"] = _q(
            db,
            "SELECT e.* FROM platform_equipment e WHERE e.enterprise_id = ? AND e.department_id = ? ORDER BY e.name",
            (field["enterprise_id"], field["department_id"]),
        ) if field.get("department_id") else []
        return field


# ---------------------------------------------------------------- equipment


def _public_equipment(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["meta"] = _json(item.pop("meta_json", None), {})
    item["category_label"] = EQUIPMENT_CATEGORIES.get(str(item.get("category")), str(item.get("category")))
    return item


def _latest_metrics(db: Any, equipment_id: str) -> dict[str, dict[str, Any]]:
    rows = _q(db, "SELECT * FROM platform_metrics WHERE equipment_id = ? ORDER BY recorded_at DESC, created_at DESC", (equipment_id,))
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        metric = str(row["metric"])
        if metric not in latest:
            latest[metric] = row
    return latest


def evaluate_health(db: Any, equipment: dict[str, Any], *, record_history: bool = True, source: str = "platform") -> dict[str, Any]:
    equipment_id = str(equipment["id"])
    latest = _latest_metrics(db, equipment_id)
    incidents = _q(db, "SELECT * FROM platform_incidents WHERE equipment_id = ? ORDER BY date DESC, created_at DESC", (equipment_id,))
    open_incidents = [item for item in incidents if str(item.get("verification_status")) not in {"closed", "rejected"}]
    reasons: list[str] = []
    state = "operational"
    if equipment.get("retired_at") or equipment.get("status_override") == "retired":
        state = "retired"
        reasons.append("Оборудование выведено из эксплуатации ответственным специалистом.")
    elif any(item["verification_status"] == "confirmed" for item in open_incidents):
        state = "fault"
        confirmed = [item for item in open_incidents if item["verification_status"] == "confirmed"]
        reasons.append(f"Зарегистрирована подтверждённая неисправность: {confirmed[0]['title']}.")
    elif open_incidents:
        state = "check"
        reasons.append(f"Есть запись о неисправности, требующая проверки: {open_incidents[0]['title']}.")
    else:
        level = 0
        for metric, rule in METRIC_RULES.items():
            row = latest.get(metric)
            if not row:
                continue
            value = float(row["value"])
            direction = rule.get("direction", "high")
            att = float(rule["attention"])
            chk = float(rule["check"])
            if direction == "low":
                if value <= chk:
                    level = max(level, 2)
                    reasons.append(f"{rule['label']} {value:g} {rule['unit']} ниже порога проверки {chk:g} {rule['unit']}.")
                elif value <= att:
                    level = max(level, 1)
                    reasons.append(f"{rule['label']} {value:g} {rule['unit']} приближается к нижнему порогу ({att:g} {rule['unit']}).")
            else:
                if value >= chk:
                    level = max(level, 2)
                    reasons.append(f"{rule['label']} {value:g} {rule['unit']} выше порога проверки {chk:g} {rule['unit']}.")
                elif value >= att:
                    level = max(level, 1)
                    reasons.append(f"{rule['label']} {value:g} {rule['unit']} приближается к верхнему порогу ({att:g} {rule['unit']}).")
        if level >= 2:
            state = "check"
        elif level == 1:
            state = "attention"
            if not reasons:
                reasons.append("Отдельные показатели приближаются к пороговым значениям.")
        elif not latest:
            state = "insufficient_data"
            reasons.append("Нет импортированных диагностических измерений для оценки состояния.")
        else:
            state = "operational"
            reasons.append("Импортированные показатели находятся в пределах заданных порогов; неисправностей не зарегистрировано.")
    metrics_out = []
    for metric, row in latest.items():
        rule = METRIC_RULES.get(metric)
        metrics_out.append(
            {
                "metric": metric,
                "label": (rule or {}).get("label", metric),
                "value": float(row["value"]),
                "unit": row.get("unit") or (rule or {}).get("unit", ""),
                "recorded_at": row["recorded_at"],
                "source": row.get("source") or "",
                "attention_limit": (rule or {}).get("attention"),
                "check_limit": (rule or {}).get("check"),
                "direction": (rule or {}).get("direction", "high"),
            }
        )
    history = _q(db, "SELECT * FROM platform_state_history WHERE equipment_id = ? ORDER BY changed_at DESC, created_at DESC LIMIT 50", (equipment_id,))
    previous_state = history[0]["new_state"] if history else ""
    if record_history and previous_state != state:
        changed_at = now_iso()
        _x(
            db,
            "INSERT INTO platform_state_history (id, equipment_id, changed_at, previous_state, new_state, reason, source, incident_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (_new_id("sth"), equipment_id, changed_at, previous_state, state, "; ".join(reasons[:2]), source, open_incidents[0]["id"] if open_incidents else "", changed_at),
        )
    return {
        "equipment_id": equipment_id,
        "state": state,
        "label": HEALTH_STATES.get(state, state),
        "previous_state": previous_state,
        "reasons": reasons,
        "metrics": metrics_out,
        "incidents": incidents,
        "open_incidents": open_incidents,
        "history": history,
        "method_note": (
            "Состояние рассчитано по правилам порогов на импортированных показателях и зарегистрированных инцидентах. "
            "Это не сертифицированная техническая диагностика и не измеренный «индекс здоровья»; "
            "окончательное решение принимает ответственный специалист."
        ),
        "evaluated_at": now_iso(),
    }


def list_equipment(enterprise_id: str, *, category: str | None = None) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        if category:
            rows = _q(db, "SELECT e.*, d.name AS department_name FROM platform_equipment e LEFT JOIN platform_departments d ON d.id = e.department_id WHERE e.enterprise_id = ? AND e.category = ? ORDER BY e.name", (enterprise_id, category))
        else:
            rows = _q(db, "SELECT e.*, d.name AS department_name FROM platform_equipment e LEFT JOIN platform_departments d ON d.id = e.department_id WHERE e.enterprise_id = ? ORDER BY e.name", (enterprise_id,))
        result = []
        for row in rows:
            item = _public_equipment(row)
            health = evaluate_health(db, row, record_history=False)
            item["health_state"] = health["state"]
            item["health_label"] = health["label"]
            item["health_reasons"] = health["reasons"]
            result.append(item)
        return result


def get_equipment(equipment_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT e.*, d.name AS department_name FROM platform_equipment e LEFT JOIN platform_departments d ON d.id = e.department_id WHERE e.id = ?", (equipment_id,))
        if not rows:
            return None
        row = rows[0]
        item = _public_equipment(row)
        health = evaluate_health(db, row, record_history=True, source="detail-view")
        item["health"] = health
        item["maintenance"] = _q(db, "SELECT * FROM platform_maintenance WHERE equipment_id = ? ORDER BY date DESC, created_at DESC", (equipment_id,))
        item["metrics"] = _q(db, "SELECT * FROM platform_metrics WHERE equipment_id = ? ORDER BY recorded_at ASC, created_at ASC", (equipment_id,))
        item["documents"] = _list_documents_for(db, "equipment", equipment_id)
        item["memory"] = _memory_for_entity(db, "equipment", equipment_id)
        item["operation"] = _q(db, "SELECT * FROM platform_demo_ops WHERE equipment_id = ? ORDER BY updated_at DESC LIMIT 1", (equipment_id,))[0:1]
        if item["operation"]:
            item["operation"] = item["operation"][0]
            item["operation"]["log"] = _json(item["operation"].get("log_json"), [])
        return item


def create_equipment(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Укажите название оборудования.")
    category = str(payload.get("category") or "other")
    if category not in EQUIPMENT_CATEGORIES:
        category = "other"
    now = now_iso()
    item = {
        "id": _new_id("eqp"),
        "enterprise_id": enterprise_id,
        "department_id": str(payload.get("department_id") or ""),
        "name": name[:160],
        "category": category,
        "manufacturer": str(payload.get("manufacturer") or "")[:120],
        "model": str(payload.get("model") or "")[:120],
        "serial": str(payload.get("serial") or "")[:120],
        "inventory_no": str(payload.get("inventory_no") or "")[:120],
        "acquired_at": str(payload.get("acquired_at") or "")[:40],
        "responsible": str(payload.get("responsible") or "")[:160],
        "location": str(payload.get("location") or "")[:200],
        "status_override": str(payload.get("status_override") or "")[:40],
        "retired_at": str(payload.get("retired_at") or "")[:40],
        "notes": str(payload.get("notes") or "")[:3000],
        "source": str(payload.get("source") or "manual")[:160],
        "external_id": str(payload.get("external_id") or "")[:160],
        "meta_json": _dump(payload.get("meta") or {}),
        "created_at": now,
        "updated_at": now,
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_equipment (id, enterprise_id, department_id, name, category, manufacturer, model, serial, inventory_no, acquired_at, responsible, location, status_override, retired_at, notes, source, external_id, meta_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["department_id"], item["name"], category, item["manufacturer"], item["model"], item["serial"], item["inventory_no"], item["acquired_at"], item["responsible"], item["location"], item["status_override"], item["retired_at"], item["notes"], item["source"], item["external_id"], item["meta_json"], now, now),
        )
        evaluate_health(db, {"id": item["id"], "retired_at": item["retired_at"], "status_override": item["status_override"]}, record_history=True, source="equipment-created")
        return _public_equipment(item)


def update_equipment(equipment_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        current = rows[0]
        fields = ["department_id", "name", "category", "manufacturer", "model", "serial", "inventory_no", "acquired_at", "responsible", "location", "status_override", "retired_at", "notes"]
        values = {key: (payload.get(key) if payload.get(key) is not None else current.get(key)) for key in fields}
        if values["category"] not in EQUIPMENT_CATEGORIES:
            values["category"] = current.get("category") or "other"
        _x(
            db,
            "UPDATE platform_equipment SET department_id=?, name=?, category=?, manufacturer=?, model=?, serial=?, inventory_no=?, acquired_at=?, responsible=?, location=?, status_override=?, retired_at=?, notes=?, updated_at=? WHERE id=?",
            (values["department_id"], str(values["name"])[:160], values["category"], str(values["manufacturer"])[:120], str(values["model"])[:120], str(values["serial"])[:120], str(values["inventory_no"])[:120], str(values["acquired_at"])[:40], str(values["responsible"])[:160], str(values["location"])[:200], str(values["status_override"])[:40], str(values["retired_at"])[:40], str(values["notes"])[:3000], now_iso(), equipment_id),
        )
        fresh = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))[0]
        evaluate_health(db, fresh, record_history=True, source="equipment-updated")
        return _public_equipment(fresh)


def add_maintenance(equipment_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        item = {
            "id": _new_id("mnt"),
            "equipment_id": equipment_id,
            "date": str(payload.get("date") or now_iso()[:10])[:40],
            "kind": str(payload.get("kind") or "maintenance")[:40],
            "description": str(payload.get("description") or "")[:1000],
            "cost": float(payload.get("cost") or 0),
            "hours": float(payload.get("hours") or 0),
            "responsible": str(payload.get("responsible") or rows[0].get("responsible") or "")[:160],
            "document_id": str(payload.get("document_id") or "")[:120],
            "created_at": now_iso(),
        }
        _x(
            db,
            "INSERT INTO platform_maintenance (id, equipment_id, date, kind, description, cost, hours, responsible, document_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], equipment_id, item["date"], item["kind"], item["description"], item["cost"], item["hours"], item["responsible"], item["document_id"], item["created_at"]),
        )
        evaluate_health(db, rows[0], record_history=True, source="maintenance")
        return item


def add_metric(equipment_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        metric = str(payload.get("metric") or "").strip()
        if not metric:
            raise ValueError("Укажите показатель.")
        try:
            value = float(payload.get("value"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Значение показателя должно быть числом.") from exc
        rule = METRIC_RULES.get(metric) or {}
        item = {
            "id": _new_id("met"),
            "equipment_id": equipment_id,
            "recorded_at": str(payload.get("recorded_at") or now_iso())[:40],
            "metric": metric[:80],
            "value": value,
            "unit": str(payload.get("unit") or rule.get("unit") or "")[:40],
            "source": str(payload.get("source") or "manual")[:160],
            "meta_json": _dump(payload.get("meta") or {}),
            "created_at": now_iso(),
        }
        _x(
            db,
            "INSERT INTO platform_metrics (id, equipment_id, recorded_at, metric, value, unit, source, meta_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], equipment_id, item["recorded_at"], item["metric"], item["value"], item["unit"], item["source"], item["meta_json"], item["created_at"]),
        )
        evaluate_health(db, rows[0], record_history=True, source="metric:" + item["source"])
        return item


def create_incident(equipment_id: str, payload: dict[str, Any], *, actor: str = "") -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        equipment = rows[0]
        now = now_iso()
        incident = {
            "id": _new_id("inc"),
            "equipment_id": equipment_id,
            "date": str(payload.get("date") or now[:10])[:40],
            "title": str(payload.get("title") or "Технический инцидент")[:240],
            "description": str(payload.get("description") or "")[:3000],
            "source": str(payload.get("source") or "manual")[:160],
            "severity": str(payload.get("severity") or "medium")[:40],
            "verification_status": str(payload.get("verification_status") or "reported")[:40],
            "responsible": str(payload.get("responsible") or equipment.get("responsible") or "")[:160],
            "conclusion": str(payload.get("conclusion") or "")[:2000],
            "created_at": now,
            "updated_at": now,
        }
        _x(
            db,
            "INSERT INTO platform_incidents (id, equipment_id, date, title, description, source, severity, verification_status, responsible, conclusion, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (incident["id"], equipment_id, incident["date"], incident["title"], incident["description"], incident["source"], incident["severity"], incident["verification_status"], incident["responsible"], incident["conclusion"], now, now),
        )
        health = evaluate_health(db, equipment, record_history=True, source="incident:" + incident["source"])
        if incident["verification_status"] not in {"closed", "rejected"} and health["state"] in {"check", "fault"}:
            create_notification(
                db,
                str(equipment["enterprise_id"]),
                f"Внимание: {equipment['name']} — {HEALTH_STATES.get(health['state'], health['state'])}",
                f"{incident['title']}. Ответственный: {incident['responsible'] or 'не назначен'}. Проверьте карточку инцидента.",
                target=incident["responsible"],
                meta={"equipment_id": equipment_id, "incident_id": incident["id"]},
            )
            active_ops = _q(db, "SELECT * FROM platform_demo_ops WHERE equipment_id = ? AND state = 'running'", (equipment_id,))
            for op in active_ops:
                pause_demo_operation(db, op, reason=incident["title"], incident_id=incident["id"])
        incident["health_state"] = health["state"]
        return incident


def update_incident(incident_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_incidents WHERE id = ?", (incident_id,))
        if not rows:
            raise LookupError("Инцидент не найден.")
        current = rows[0]
        verification = str(payload.get("verification_status") or current["verification_status"])
        conclusion = str(payload.get("conclusion") if payload.get("conclusion") is not None else current.get("conclusion") or "")
        responsible = str(payload.get("responsible") if payload.get("responsible") is not None else current.get("responsible") or "")
        description = str(payload.get("description") if payload.get("description") is not None else current.get("description") or "")
        _x(
            db,
            "UPDATE platform_incidents SET verification_status=?, conclusion=?, responsible=?, description=?, updated_at=? WHERE id=?",
            (verification, conclusion[:2000], responsible[:160], description[:3000], now_iso(), incident_id),
        )
        equipment = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (current["equipment_id"],))[0]
        health = evaluate_health(db, equipment, record_history=True, source="incident-updated")
        fresh = _q(db, "SELECT * FROM platform_incidents WHERE id = ?", (incident_id,))[0]
        fresh["health_state"] = health["state"]
        return fresh


def list_incidents(enterprise_id: str) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        return _q(
            db,
            "SELECT i.*, e.name AS equipment_name, e.responsible AS equipment_responsible FROM platform_incidents i JOIN platform_equipment e ON e.id = i.equipment_id WHERE e.enterprise_id = ? ORDER BY i.date DESC, i.created_at DESC",
            (enterprise_id,),
        )


def create_notification(db: Any, enterprise_id: str, title: str, body: str, *, target: str = "", meta: dict[str, Any] | None = None) -> dict[str, Any]:
    item = {
        "id": _new_id("ntf"),
        "enterprise_id": enterprise_id,
        "title": title[:240],
        "body": body[:2000],
        "target": target[:160],
        "read": 0,
        "meta_json": _dump(meta or {}),
        "created_at": now_iso(),
    }
    _x(
        db,
        "INSERT INTO platform_notifications (id, enterprise_id, title, body, target, read, meta_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (item["id"], enterprise_id, item["title"], item["body"], item["target"], 0, item["meta_json"], item["created_at"]),
    )
    return item


def list_notifications(enterprise_id: str, limit: int = 30) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_notifications WHERE enterprise_id = ? ORDER BY created_at DESC LIMIT ?", (enterprise_id, limit))
        for row in rows:
            row["meta"] = _json(row.pop("meta_json", None), {})
            row["read"] = bool(row["read"])
        return rows


def mark_notification(notification_id: str) -> None:
    with get_db() as (db, mode):
        _x(db, "UPDATE platform_notifications SET read = 1 WHERE id = ?", (notification_id,))


# ----------------------------------------------------------- safety demo ops


def _get_demo_op(db: Any, equipment_id: str) -> dict[str, Any] | None:
    rows = _q(db, "SELECT * FROM platform_demo_ops WHERE equipment_id = ? ORDER BY updated_at DESC LIMIT 1", (equipment_id,))
    if not rows:
        return None
    item = rows[0]
    item["log"] = _json(item.get("log_json"), [])
    return item


def _log_op(db: Any, op: dict[str, Any], state: str, reason: str, actor: str = "") -> dict[str, Any]:
    log = _json(op.get("log_json"), [])
    log.append({"at": now_iso(), "state": state, "reason": reason, "actor": actor})
    _x(
        db,
        "UPDATE platform_demo_ops SET state=?, reason=?, updated_at=?, log_json=? WHERE id=?",
        (state, reason[:500], now_iso(), _dump(log[-40:]), op["id"]),
    )
    op = _get_demo_op(db, str(op["equipment_id"])) or op
    return op


def demo_operation(equipment_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        return _get_demo_op(db, equipment_id)


def start_demo_operation(equipment_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        equipment = rows[0]
        health = evaluate_health(db, equipment, record_history=False)
        if health["state"] in {"check", "fault", "retired"}:
            raise ValueError(f"Учебная операция не запущена: состояние оборудования — {health['label']}")
        existing = _get_demo_op(db, equipment_id)
        now = now_iso()
        if existing:
            _x(db, "UPDATE platform_demo_ops SET name=?, state='running', reason=?, responsible=?, started_at=?, updated_at=?, confirmed_by='', confirmed_at='' WHERE id=?", (str(payload.get("name") or existing["name"])[:160], "Учебная программная операция запущена (синтетика, не связана с физическими аппаратами).", str(payload.get("responsible") or equipment.get("responsible") or "")[:160], now, now, existing["id"]))
            op = _get_demo_op(db, equipment_id) or existing
        else:
            item = {
                "id": _new_id("dop"),
                "equipment_id": equipment_id,
                "name": str(payload.get("name") or "Учебная операция: плановый осмотр поля (программная симуляция)")[:160],
                "state": "running",
                "reason": "Учебная программная операция запущена (синтетика, не связана с физическими аппаратами).",
                "responsible": str(payload.get("responsible") or equipment.get("responsible") or "")[:160],
                "confirmed_by": "",
                "confirmed_at": "",
                "started_at": now,
                "updated_at": now,
                "log_json": "[]",
            }
            _x(db, "INSERT INTO platform_demo_ops (id, equipment_id, name, state, reason, responsible, confirmed_by, confirmed_at, started_at, updated_at, log_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (item["id"], equipment_id, item["name"], item["state"], item["reason"], item["responsible"], "", "", now, now, "[]"))
            op = _get_demo_op(db, equipment_id) or item
        op = _log_op(db, op, "running", "Запуск учебной программной операции.", str(payload.get("actor") or "Учебный оператор"))
        return op


def pause_demo_operation(db: Any, op: dict[str, Any], *, reason: str, incident_id: str = "") -> dict[str, Any]:
    _x(db, "UPDATE platform_demo_ops SET state='awaiting_confirmation', reason=?, updated_at=? WHERE id=?", (reason[:500], now_iso(), op["id"]))
    fresh = _get_demo_op(db, str(op["equipment_id"])) or op
    return _log_op(db, fresh, "awaiting_confirmation", f"Операция приостановлена: {reason}. Возобновление требует подтверждения специалиста.", "KARDON Health")


def simulate_fault(equipment_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        equipment = rows[0]
    op_existing = demo_operation(equipment_id)
    if op_existing is None:
        start_demo_operation(equipment_id, {"responsible": equipment.get("responsible")})
    stamp = now_iso()
    for metric, value, unit in (("vibration", 0.64, "g"), ("motor_temp", 88.0, "°C")):
        add_metric(equipment_id, {"metric": metric, "value": value, "unit": unit, "recorded_at": stamp, "source": "учебный диагностический журнал (синтетика)", "meta": {"synthetic": True}})
    incident = create_incident(
        equipment_id,
        {
            "date": stamp[:10],
            "title": "Несоответствие оборотов и повышенная вибрация (учебный инцидент)",
            "description": "Синтетическая запись диагностического журнала: вибрация 0,64 g и температура двигателя 88 °C превышают пороги проверки. Физическое оборудование не затронуто.",
            "source": "учебная демонстрация защитного механизма (синтетика)",
            "severity": "high",
            "verification_status": "reported",
            "responsible": str(payload.get("responsible") or equipment.get("responsible") or ""),
        },
    )
    detail = get_equipment(equipment_id) or {}
    return {"incident": incident, "operation": demo_operation(equipment_id), "health": detail.get("health") or {}, "synthetic": True}


def resume_demo_operation(equipment_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    confirmed_by = str(payload.get("confirmed_by") or "").strip()
    if not confirmed_by or not payload.get("confirm"):
        raise PermissionError("Возобновление учебной операции требует явного подтверждения ответственного специалиста.")
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        op = _get_demo_op(db, equipment_id)
        if not op:
            raise LookupError("Учебная операция не найдена.")
        if op["state"] != "awaiting_confirmation":
            raise ValueError("Учебная операция не находится в состоянии ожидания подтверждения.")
        now = now_iso()
        incidents = _q(db, "SELECT * FROM platform_incidents WHERE equipment_id = ? AND verification_status NOT IN ('closed','rejected') ORDER BY created_at DESC", (equipment_id,))
        for inc in incidents:
            _x(db, "UPDATE platform_incidents SET verification_status='closed', conclusion=?, responsible=?, updated_at=? WHERE id=?", (str(payload.get("conclusion") or "Проверено ответственным специалистом; учебная операция возобновлена.")[:2000], confirmed_by[:160], now, inc["id"]))
        for metric, value, unit in (("vibration", 0.14, "g"), ("motor_temp", 44.0, "°C")):
            _x(db, "INSERT INTO platform_metrics (id, equipment_id, recorded_at, metric, value, unit, source, meta_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (_new_id("met"), equipment_id, now, metric, value, unit, "учебная проверка после инцидента (синтетика)", _dump({"synthetic": True, "after_inspection": True}), now))
        _x(db, "INSERT INTO platform_maintenance (id, equipment_id, date, kind, description, cost, hours, responsible, document_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (_new_id("mnt"), equipment_id, now[:10], "inspection", "Учебная проверка и подтверждение возобновления операции (синтетика).", 0, 1.0, confirmed_by[:160], "", now))
        _x(db, "UPDATE platform_demo_ops SET confirmed_by=?, confirmed_at=?, updated_at=? WHERE id=?", (confirmed_by[:160], now, now, op["id"]))
        health = evaluate_health(db, _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))[0], record_history=True, source="safety-demo-resume")
        fresh = _get_demo_op(db, equipment_id) or op
        fresh = _log_op(db, fresh, "running", f"Возобновление подтверждено специалистом: {confirmed_by}.", confirmed_by)
        return {"operation": fresh, "health": health, "confirmed_by": confirmed_by, "synthetic": True}


def reset_safety_demo(equipment_id: str) -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))
        if not rows:
            raise LookupError("Оборудование не найдено.")
        _x(db, "DELETE FROM platform_demo_ops WHERE equipment_id = ?", (equipment_id,))
        _x(db, "DELETE FROM platform_incidents WHERE equipment_id = ? AND source LIKE '%учебная демонстрация%'", (equipment_id,))
        _x(db, "DELETE FROM platform_metrics WHERE equipment_id = ? AND (source LIKE '%учебный%' OR source LIKE '%учебная%')", (equipment_id,))
        for metric, value, unit in (("battery_voltage", 48.2, "В"), ("vibration", 0.12, "g"), ("motor_temp", 42.0, "°C"), ("current", 11.5, "А")):
            _x(db, "INSERT INTO platform_metrics (id, equipment_id, recorded_at, metric, value, unit, source, meta_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (_new_id("met"), equipment_id, now_iso(), metric, value, unit, "учебный базовый журнал (синтетика)", _dump({"synthetic": True}), now_iso()))
        health = evaluate_health(db, _q(db, "SELECT * FROM platform_equipment WHERE id = ?", (equipment_id,))[0], record_history=True, source="safety-demo-reset")
        return {"operation": None, "health": health, "synthetic": True}


# ------------------------------------------------------------------- memory


def _fts_available(db: Any, mode: str) -> bool:
    return mode == "sqlite"


def _ensure_memory_fts(db: Any, mode: str) -> None:
    if mode != "sqlite":
        return
    try:
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS platform_memory_fts USING fts5(entry_id UNINDEXED, title, body, tags, tokenize='unicode61')")
    except sqlite3.OperationalError:
        pass


def _index_memory_entry(db: Any, mode: str, entry: dict[str, Any]) -> None:
    _ensure_memory_fts(db, mode)
    if mode != "sqlite":
        return
    try:
        db.execute("DELETE FROM platform_memory_fts WHERE entry_id = ?", (entry["id"],))
        db.execute("INSERT INTO platform_memory_fts(entry_id, title, body, tags) VALUES (?, ?, ?, ?)", (entry["id"], entry["title"], entry["body"], entry.get("tags") or ""))
    except sqlite3.OperationalError:
        pass


def _memory_row(db: Any, row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["linked"] = _json(item.get("linked_json"), [])
    item["context"] = _json(item.pop("context_json", None), {})
    item["outcome"] = _json(item.pop("outcome_json", None), {})
    item["kind_label"] = MEMORY_KINDS.get(item.get("kind", ""), item.get("kind", ""))
    item["category_label"] = MEMORY_CATEGORIES.get(item.get("category", ""), item.get("category", ""))
    item["tags"] = [tag.strip() for tag in str(item.get("tags") or "").split(",") if tag.strip()]
    return item


def _memory_links(db: Any, entry_id: str) -> list[dict[str, Any]]:
    return _q(db, "SELECT * FROM platform_memory_links WHERE entry_id = ?", (entry_id,))


def _memory_for_entity(db: Any, entity_type: str, entity_id: str) -> list[dict[str, Any]]:
    rows = _q(
        db,
        "SELECT e.* FROM platform_memory_entries e JOIN platform_memory_links l ON l.entry_id = e.id WHERE l.entity_type = ? AND l.entity_id = ? AND e.status != 'archived' ORDER BY e.observed_at DESC, e.created_at DESC",
        (entity_type, entity_id),
    )
    return [_memory_row(db, row) for row in rows]


def list_memory(enterprise_id: str, *, query: str = "", kind: str = "", category: str = "", status: str = "active", entity_type: str = "", entity_id: str = "", author: str = "", date_from: str = "", date_to: str = "", has_document: bool = False, limit: int = 100) -> dict[str, Any]:
    with get_db() as (db, mode):
        _ensure_memory_fts(db, mode)
        where = ["e.enterprise_id = ?"]
        params: list[Any] = [enterprise_id]
        if status and status != "all":
            where.append("e.status = ?")
            params.append(status)
        if kind:
            where.append("e.kind = ?")
            params.append(kind)
        if category:
            where.append("e.category = ?")
            params.append(category)
        if author.strip():
            where.append("LOWER(e.author) LIKE ?")
            params.append(f"%{author.strip().lower()}%")
        if date_from.strip():
            where.append("e.observed_at >= ?")
            params.append(date_from.strip())
        if date_to.strip():
            where.append("e.observed_at <= ?")
            params.append(date_to.strip())
        if has_document:
            where.append("COALESCE(e.source_document_id, '') != ''")
        if entity_type and entity_id:
            where.append("EXISTS (SELECT 1 FROM platform_memory_links l WHERE l.entry_id = e.id AND l.entity_type = ? AND l.entity_id = ?)")
            params.extend([entity_type, entity_id])
        if entity_type and not entity_id:
            where.append("EXISTS (SELECT 1 FROM platform_memory_links l WHERE l.entry_id = e.id AND l.entity_type = ?)")
            params.append(entity_type)
        search_hit = False
        if query.strip():
            q = query.strip()
            if mode == "sqlite":
                try:
                    like_tokens = [token for token in q.replace('"', " ").split() if token]
                    match = " AND ".join(f'"{token}"*' for token in like_tokens[:8]) if like_tokens else q
                    fts_rows = _q(db, "SELECT entry_id FROM platform_memory_fts WHERE platform_memory_fts MATCH ? LIMIT 200", (match,))
                    ids = [str(row["entry_id"]) for row in fts_rows]
                    if ids:
                        placeholders = ",".join("?" for _ in ids)
                        where.append(f"e.id IN ({placeholders})")
                        params.extend(ids)
                        search_hit = True
                    else:
                        where.append("(LOWER(e.title) LIKE ? OR LOWER(e.body) LIKE ? OR LOWER(e.tags) LIKE ?)")
                        like = f"%{q.lower()}%"
                        params.extend([like, like, like])
                except sqlite3.OperationalError:
                    where.append("(LOWER(e.title) LIKE ? OR LOWER(e.body) LIKE ? OR LOWER(e.tags) LIKE ?)")
                    like = f"%{q.lower()}%"
                    params.extend([like, like, like])
            else:
                where.append("(to_tsvector('russian', COALESCE(e.title,'') || ' ' || COALESCE(e.body,'') || ' ' || COALESCE(e.tags,'')) @@ plainto_tsquery('russian', ?) OR e.title ILIKE ? OR e.body ILIKE ? OR e.tags ILIKE ?)")
                like = f"%{q}%"
                params.extend([q, like, like, like])
                search_hit = True
        sql = "SELECT e.* FROM platform_memory_entries e WHERE " + " AND ".join(where) + " ORDER BY e.observed_at DESC, e.created_at DESC LIMIT ?"
        params.append(max(1, min(500, limit)))
        rows = _q(db, sql, params)
        items = [_memory_row(db, row) for row in rows]
        for item in items:
            item["links"] = _memory_links(db, item["id"])
        return {"items": items, "total": len(items), "mode": ("fts" if mode == "sqlite" else "postgres-fts") + "+links" if search_hit else "filter", "backend": mode}


def get_memory(entry_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_memory_entries WHERE id = ?", (entry_id,))
        if not rows:
            return None
        item = _memory_row(db, rows[0])
        item["links"] = _memory_links(db, entry_id)
        item["history"] = _q(db, "SELECT * FROM platform_memory_history WHERE entry_id = ? ORDER BY changed_at DESC, CASE action WHEN 'updated' THEN 0 WHEN 'created' THEN 1 ELSE 2 END, id DESC", (entry_id,))
        for row in item["history"]:
            row["snapshot"] = _json(row.get("snapshot_json"), {})
        doc_id = str(item.get("source_document_id") or "")
        item["document"] = _get_document(db, doc_id) if doc_id else None
        return item


def create_memory(enterprise_id: str, payload: dict[str, Any], *, actor: str = "") -> dict[str, Any]:
    title = str(payload.get("title") or "").strip()
    body = str(payload.get("body") or "").strip()
    if not title and not body:
        raise ValueError("Заполните заголовок или текст записи.")
    kind = str(payload.get("kind") or "observation")
    if kind not in MEMORY_KINDS:
        kind = "observation"
    category = str(payload.get("category") or "general")
    if category not in MEMORY_CATEGORIES:
        category = "general"
    now = now_iso()
    entry = {
        "id": _new_id("mem"),
        "enterprise_id": enterprise_id,
        "kind": kind,
        "category": category,
        "title": (title or body[:80])[:240],
        "body": body[:8000],
        "author": str(payload.get("author") or actor or "")[:160],
        "observed_at": str(payload.get("observed_at") or now[:10])[:40],
        "status": "active",
        "tags": ",".join(str(tag).strip() for tag in (payload.get("tags") or []) if str(tag).strip()) if isinstance(payload.get("tags"), list) else str(payload.get("tags") or "")[:300],
        "linked_json": _dump(payload.get("linked") or []),
        "source_document_id": str(payload.get("source_document_id") or "")[:120],
        "context_json": _dump(payload.get("context") if isinstance(payload.get("context"), dict) else {}),
        "outcome_json": _dump(payload.get("outcome") if isinstance(payload.get("outcome"), dict) else {}),
        "created_at": now,
        "updated_at": now,
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_memory_entries (id, enterprise_id, kind, category, title, body, author, observed_at, status, tags, linked_json, source_document_id, context_json, outcome_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (entry["id"], enterprise_id, kind, category, entry["title"], entry["body"], entry["author"], entry["observed_at"], entry["status"], entry["tags"], entry["linked_json"], entry["source_document_id"], entry["context_json"], entry["outcome_json"], now, now),
        )
        _index_memory_entry(db, mode, entry)
        for link in payload.get("linked") or []:
            add_memory_link_internal(db, entry["id"], link)
        _memory_history(db, entry["id"], "created", entry["author"], "Запись создана", entry)
        return _memory_row(db, entry)


def add_memory_link_internal(db: Any, entry_id: str, link: dict[str, Any]) -> None:
    entity_type = str(link.get("entity_type") or "").strip()
    entity_id = str(link.get("entity_id") or "").strip()
    if not entity_type or not entity_id:
        return
    _x(db, "INSERT INTO platform_memory_links (id, entry_id, entity_type, entity_id, created_at) VALUES (?, ?, ?, ?, ?)", (_new_id("mlk"), entry_id, entity_type, entity_id, now_iso()))


def _memory_history(db: Any, entry_id: str, action: str, actor: str, note: str, snapshot: dict[str, Any]) -> None:
    _x(db, "INSERT INTO platform_memory_history (id, entry_id, action, changed_at, actor, note, snapshot_json) VALUES (?, ?, ?, ?, ?, ?, ?)", (_new_id("mhs"), entry_id, action, now_iso(), actor[:160], note[:500], _dump(snapshot)))


def update_memory(entry_id: str, payload: dict[str, Any], *, actor: str = "") -> dict[str, Any]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_memory_entries WHERE id = ?", (entry_id,))
        if not rows:
            raise LookupError("Запись памяти не найдена.")
        current = rows[0]
        updated = {
            "title": str(payload.get("title") if payload.get("title") is not None else current["title"])[:240],
            "body": str(payload.get("body") if payload.get("body") is not None else current["body"])[:8000],
            "kind": str(payload.get("kind") or current["kind"]),
            "category": str(payload.get("category") or current["category"]),
            "author": str(payload.get("author") if payload.get("author") is not None else current["author"])[:160],
            "observed_at": str(payload.get("observed_at") if payload.get("observed_at") is not None else current["observed_at"])[:40],
            "tags": payload.get("tags") if isinstance(payload.get("tags"), str) else (",".join(payload.get("tags")) if isinstance(payload.get("tags"), list) else current["tags"]),
            "status": str(payload.get("status") or current["status"]),
            "context": payload.get("context") if isinstance(payload.get("context"), dict) else _json(current.get("context_json"), {}),
            "outcome": payload.get("outcome") if isinstance(payload.get("outcome"), dict) else _json(current.get("outcome_json"), {}),
        }
        if updated["kind"] not in MEMORY_KINDS:
            updated["kind"] = current["kind"]
        if updated["category"] not in MEMORY_CATEGORIES:
            updated["category"] = current["category"]
        _x(db, "UPDATE platform_memory_entries SET title=?, body=?, kind=?, category=?, author=?, observed_at=?, tags=?, status=?, context_json=?, outcome_json=?, updated_at=? WHERE id=?", (updated["title"], updated["body"], updated["kind"], updated["category"], updated["author"], updated["observed_at"], str(updated["tags"])[:300], updated["status"], _dump(updated["context"]), _dump(updated["outcome"]), now_iso(), entry_id))
        if "linked" in payload:
            _x(db, "DELETE FROM platform_memory_links WHERE entry_id = ?", (entry_id,))
            for link in payload.get("linked") or []:
                add_memory_link_internal(db, entry_id, link)
        fresh = _q(db, "SELECT * FROM platform_memory_entries WHERE id = ?", (entry_id,))[0]
        _index_memory_entry(db, mode, fresh)
        _memory_history(db, entry_id, "updated", actor, "Запись изменена", fresh)
        return _memory_row(db, fresh)


def archive_memory(entry_id: str, *, actor: str = "") -> dict[str, Any]:
    return update_memory(entry_id, {"status": "archived"}, actor=actor)


def restore_memory(entry_id: str, *, actor: str = "") -> dict[str, Any]:
    return update_memory(entry_id, {"status": "active"}, actor=actor)


def export_memory(enterprise_id: str, format: str = "json") -> tuple[bytes, str, str]:
    data = list_memory(enterprise_id, limit=500, status="all")
    if format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(["id", "kind", "category", "title", "body", "author", "observed_at", "status", "tags"])
        for item in data["items"]:
            writer.writerow([item["id"], item["kind"], item["category"], item["title"], item["body"], item["author"], item["observed_at"], item["status"], item["tags"]])
        return ("\ufeff" + buffer.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", "kardon-memory.csv"
    return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8", "kardon-memory.json"


# --------------------------------------------------------------- documents


def _get_document(db: Any, doc_id: str) -> dict[str, Any] | None:
    rows = _q(db, "SELECT * FROM platform_documents WHERE id = ?", (doc_id,))
    if not rows:
        return None
    item = dict(rows[0])
    item["linked"] = _json(item.pop("linked_json", None), [])
    return item


def _list_documents_for(db: Any, entity_type: str, entity_id: str) -> list[dict[str, Any]]:
    rows = _q(db, "SELECT * FROM platform_documents ORDER BY created_at DESC")
    result = []
    for row in rows:
        item = dict(row)
        linked = _json(item.pop("linked_json", None), [])
        if any(link.get("entity_type") == entity_type and link.get("entity_id") == entity_id for link in linked):
            item["linked"] = linked
            result.append(item)
    return result


def list_documents(enterprise_id: str, query: str = "") -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_documents WHERE enterprise_id = ? ORDER BY created_at DESC", (enterprise_id,))
        result = []
        q = query.strip().lower()
        for row in rows:
            item = dict(row)
            item["linked"] = _json(item.pop("linked_json", None), [])
            if q and q not in (item.get("title", "") + " " + item.get("ocr_text", "") + " " + item.get("filename", "")).lower():
                continue
            result.append(item)
        return result


def get_document(doc_id: str) -> dict[str, Any] | None:
    with get_db() as (db, mode):
        return _get_document(db, doc_id)


def add_document(enterprise_id: str, payload: dict[str, Any], file_path: Path | None = None, *, actor: str = "") -> dict[str, Any]:
    title = str(payload.get("title") or (file_path.name if file_path else "Документ")).strip()
    import_job_id = str(payload.get("import_job_id") or "")[:80]
    text = str(payload.get("ocr_text") or "").strip()
    item = {
        "id": _new_id("pdoc"),
        "enterprise_id": enterprise_id,
        "title": title[:240],
        "filename": str(payload.get("filename") or (file_path.name if file_path else ""))[:200],
        "file_path": str(file_path or payload.get("file_path") or "")[:1000],
        "sha256": str(payload.get("sha256") or (sha256_file(file_path) if file_path else ""))[:80],
        "source": str(payload.get("source") or "upload")[:200],
        "doc_date": str(payload.get("doc_date") or now_iso()[:10])[:40],
        "ocr_text": text[:20000],
        "engine": str(payload.get("engine") or "")[:120],
        "status": str(payload.get("status") or ("recognized" if text else "new"))[:40],
        "linked_json": _dump(payload.get("linked") or []),
        "material_id": str(payload.get("material_id") or "")[:120],
        "import_job_id": import_job_id,
        "created_at": now_iso(),
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_documents (id, enterprise_id, title, filename, file_path, sha256, source, doc_date, ocr_text, engine, status, linked_json, material_id, import_job_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["title"], item["filename"], item["file_path"], item["sha256"], item["source"], item["doc_date"], item["ocr_text"], item["engine"], item["status"], item["linked_json"], item["material_id"], item["import_job_id"], item["created_at"]),
        )
        return {**item, "linked": payload.get("linked") or []}


def link_document(doc_id: str, links: list[dict[str, Any]]) -> dict[str, Any]:
    with get_db() as (db, mode):
        row = _get_document(db, doc_id)
        if not row:
            raise LookupError("Документ не найден.")
        existing = row.get("linked") or []
        existing.extend(links)
        _x(db, "UPDATE platform_documents SET linked_json=? WHERE id=?", (_dump(existing), doc_id))
        return _get_document(db, doc_id) or row


def document_file(doc_id: str) -> Path | None:
    item = get_document(doc_id)
    if not item:
        return None
    path = Path(str(item.get("file_path") or ""))
    if path.is_file():
        return path
    # demo assets by material_id
    if item.get("material_id"):
        asset = demo_asset(str(item["material_id"]))
        if asset:
            return asset
    return None


# -------------------------------------------------------------- production


def list_production(enterprise_id: str, *, department_id: str = "", field_id: str = "", kind: str = "", limit: int = 300) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        where = ["r.enterprise_id = ?"]
        params: list[Any] = [enterprise_id]
        if department_id:
            where.append("r.department_id = ?")
            params.append(department_id)
        if field_id:
            where.append("r.field_id = ?")
            params.append(field_id)
        if kind:
            where.append("r.kind = ?")
            params.append(kind)
        params.append(max(1, min(1000, limit)))
        rows = _q(
            db,
            "SELECT r.*, d.name AS department_name, f.name AS field_name FROM platform_production_records r LEFT JOIN platform_departments d ON d.id = r.department_id LEFT JOIN platform_fields f ON f.id = r.field_id WHERE "
            + " AND ".join(where)
            + " ORDER BY r.record_date DESC, r.created_at DESC LIMIT ?",
            params,
        )
        for row in rows:
            row["meta"] = _json(row.pop("meta_json", None), {})
        return rows


def create_production_record(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title") or "").strip()
    if not title:
        raise ValueError("Укажите название записи.")
    item = {
        "id": _new_id("prd"),
        "enterprise_id": enterprise_id,
        "department_id": str(payload.get("department_id") or "")[:80],
        "field_id": str(payload.get("field_id") or "")[:80],
        "kind": str(payload.get("kind") or "record")[:60],
        "title": title[:240],
        "record_date": str(payload.get("record_date") or now_iso()[:10])[:40],
        "quantity": float(payload.get("quantity") or 0),
        "unit": str(payload.get("unit") or "")[:40],
        "value_rub": float(payload.get("value_rub") or 0),
        "description": str(payload.get("description") or "")[:3000],
        "source": str(payload.get("source") or "manual")[:160],
        "responsible": str(payload.get("responsible") or "")[:160],
        "external_id": str(payload.get("external_id") or "")[:160],
        "meta_json": _dump(payload.get("meta") or {}),
        "import_job_id": str(payload.get("import_job_id") or "")[:80],
        "created_at": now_iso(),
    }
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_production_records (id, enterprise_id, department_id, field_id, kind, title, record_date, quantity, unit, value_rub, description, source, responsible, external_id, meta_json, import_job_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["department_id"], item["field_id"], item["kind"], item["title"], item["record_date"], item["quantity"], item["unit"], item["value_rub"], item["description"], item["source"], item["responsible"], item["external_id"], item["meta_json"], item["import_job_id"], item["created_at"]),
        )
        return {**item, "meta": payload.get("meta") or {}}


# ------------------------------------------------------------- observations


def _public_observation(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    payload = _json(item.pop("payload_json", None), {})
    item["payload"] = payload
    item["source"] = str(payload.get("source") or ("diagnose" if item.get("kind") == "plant_diagnosis" else "observation"))
    if item.get("image_path"):
        item["image_url"] = f"/api/platform/observations/{item['id']}/image"
    return item


def _list_observations_for(db: Any, *, field_id: str = "", parcel_id: str = "", equipment_id: str = "") -> list[dict[str, Any]]:
    if field_id:
        rows = _q(db, "SELECT * FROM platform_observations WHERE field_id = ? ORDER BY observed_at DESC, created_at DESC LIMIT 100", (field_id,))
    elif parcel_id:
        rows = _q(db, "SELECT * FROM platform_observations WHERE parcel_id = ? ORDER BY observed_at DESC, created_at DESC LIMIT 100", (parcel_id,))
    elif equipment_id:
        rows = _q(db, "SELECT * FROM platform_observations WHERE equipment_id = ? ORDER BY observed_at DESC, created_at DESC LIMIT 100", (equipment_id,))
    else:
        rows = []
    return [_public_observation(row) for row in rows]


def list_observations(enterprise_id: str, *, field_id: str = "", kind: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with get_db() as (db, mode):
        where = ["enterprise_id = ?"]
        params: list[Any] = [enterprise_id]
        if field_id:
            where.append("field_id = ?")
            params.append(field_id)
        if kind:
            where.append("kind = ?")
            params.append(kind)
        params.append(max(1, min(1000, limit)))
        rows = _q(db, "SELECT * FROM platform_observations WHERE " + " AND ".join(where) + " ORDER BY observed_at DESC, created_at DESC LIMIT ?", params)
        return [_public_observation(row) for row in rows]


def create_observation(enterprise_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    item = {
        "id": _new_id("obs"),
        "enterprise_id": enterprise_id,
        "department_id": str(payload.get("department_id") or "")[:80],
        "field_id": str(payload.get("field_id") or "")[:80],
        "parcel_id": str(payload.get("parcel_id") or "")[:80],
        "equipment_id": str(payload.get("equipment_id") or "")[:80],
        "kind": str(payload.get("kind") or "note")[:60],
        "title": str(payload.get("title") or "Наблюдение")[:240],
        "body": str(payload.get("body") or "")[:5000],
        "observed_at": str(payload.get("observed_at") or now_iso())[:40],
        "author": str(payload.get("author") or "")[:160],
        "evidence_type": str(payload.get("evidence_type") or "observation")[:40],
        "payload_json": _dump(payload.get("payload") or {}),
        "image_path": str(payload.get("image_path") or "")[:1000],
        "review_status": str(payload.get("review_status") or "pending")[:40],
        "reviewer": str(payload.get("reviewer") or "")[:160],
        "review_note": str(payload.get("review_note") or "")[:1000],
    }
    now = now_iso()
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        _x(
            db,
            "INSERT INTO platform_observations (id, enterprise_id, department_id, field_id, parcel_id, equipment_id, kind, title, body, observed_at, author, evidence_type, payload_json, image_path, review_status, reviewer, review_note, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item["id"], enterprise_id, item["department_id"], item["field_id"], item["parcel_id"], item["equipment_id"], item["kind"], item["title"], item["body"], item["observed_at"], item["author"], item["evidence_type"], item["payload_json"], item["image_path"], item["review_status"], item["reviewer"], item["review_note"], now, now),
        )
        return {**item, "payload": payload.get("payload") or {}, "created_at": now, "updated_at": now}


def review_observation(observation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    action = str(payload.get("action") or "confirm")
    if action not in {"confirm", "correct", "defer"}:
        raise ValueError("Неизвестное действие.")
    with get_db() as (db, mode):
        rows = _q(db, "SELECT * FROM platform_observations WHERE id = ?", (observation_id,))
        if not rows:
            raise LookupError("Наблюдение не найдено.")
        obs = rows[0]
        status = {"confirm": "confirmed", "correct": "corrected", "defer": "pending"}[action]
        data = _json(obs.get("payload_json"), {})
        data["review"] = {"action": action, "reviewer": str(payload.get("reviewer") or "Специалист")[:160], "note": str(payload.get("note") or "")[:1000], "reviewed_at": now_iso(), "original": {"crop": data.get("crop"), "disease": data.get("disease"), "confidence": data.get("confidence")}}
        if action == "correct":
            data["review"]["corrected"] = {"crop": str(payload.get("crop") or data.get("crop") or "")[:120], "disease": str(payload.get("disease") or data.get("disease") or "")[:200]}
        _x(db, "UPDATE platform_observations SET review_status=?, reviewer=?, review_note=?, payload_json=?, updated_at=? WHERE id=?", (status, str(payload.get("reviewer") or "Специалист")[:160], str(payload.get("note") or "")[:1000], _dump(data), now_iso(), observation_id))
        fresh = _q(db, "SELECT * FROM platform_observations WHERE id = ?", (observation_id,))[0]
    result = _public_observation(fresh)
    if action in {"confirm", "correct"} and fresh.get("kind") == "plant_diagnosis":
        result["memory_id"] = _memory_from_reviewed_observation(result)
    return result


def _memory_from_reviewed_observation(observation: dict[str, Any]) -> str:
    """One deduplicated memory fact per reviewed observation, linked to its field/parcel."""
    obs_id = str(observation.get("id"))
    marker = f'"source_observation_id": "{obs_id}"'
    payload = observation.get("payload") or {}
    review = payload.get("review") or {}
    corrected = review.get("corrected") or {}
    crop = str(corrected.get("crop") or payload.get("crop") or "")
    disease = str(corrected.get("disease") or payload.get("disease") or "")
    status_label = "подтверждено" if observation.get("review_status") == "confirmed" else "исправлено"
    linked: list[dict[str, str]] = []
    if observation.get("field_id"):
        linked.append({"entity_type": "field", "entity_id": str(observation["field_id"])})
    if observation.get("parcel_id"):
        linked.append({"entity_type": "parcel", "entity_id": str(observation["parcel_id"])})
    with get_db() as (db, mode):
        existing = _q(db, "SELECT id FROM platform_memory_entries WHERE enterprise_id = ? AND context_json LIKE ? LIMIT 1", (observation["enterprise_id"], f"%{marker}%"))
    if existing:
        return str(existing[0]["id"])
    entry = create_memory(
        str(observation["enterprise_id"]),
        {
            "kind": "confirmed_fact",
            "category": "crop",
            "title": f"Растение: {crop} · {disease} ({status_label})",
            "body": (
                f"Наблюдение #{obs_id} проверено специалистом ({observation.get('reviewer') or '—'}): {status_label}. "
                f"Модель: {payload.get('model') or '—'}, уверенность: {payload.get('confidence') or '—'}. "
                f"Исходный прогноз: {(review.get('original') or {}).get('crop') or '—'} · {(review.get('original') or {}).get('disease') or '—'}. "
                f"Заключение: {crop} · {disease}. Результат модели остаётся предположением до лабораторного подтверждения."
            ),
            "author": observation.get("reviewer") or "Специалист",
            "observed_at": observation.get("observed_at"),
            "tags": ["растения", "диагностика", status_label],
            "linked": linked,
            "context": {"source_observation_id": obs_id, "field_id": observation.get("field_id"), "model": payload.get("model"), "confidence": payload.get("confidence")},
        },
        actor=str(observation.get("reviewer") or ""),
    )
    return str(entry["id"])


# ---------------------------------------------------------- plant diagnosis


def _active_plant_model() -> str:
    from kardon.agro import models as agro_models

    return agro_models.active_model_id()


def plant_model_info() -> dict[str, Any]:
    from kardon.agro import models as agro_models

    current = agro_models.active_model_id()
    directory = agro_models.model_dir(current)
    metrics: dict[str, Any] = {}
    if (directory / "metrics.json").is_file():
        try:
            metrics = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            metrics = {}
    return {
        "active": current,
        "available": (directory / "model.onnx").is_file(),
        "models": [{"id": item["id"], "classes": item["classes"], "size_mb": item["size_mb"]} for item in agro_models.available_models()],
        "metrics": {key: metrics.get(key) for key in ("dataset", "architecture", "test_accuracy", "test_macro_f1", "test_images", "license")},
    }


def select_plant_model(model_id: str) -> dict[str, Any]:
    from kardon.agro import models as agro_models

    selected = agro_models.select_model(model_id)
    return plant_model_info() | {"active": selected}


def _diagnosis_model(enterprise_id: str, payload: dict[str, Any]) -> Path:
    from kardon.agro import models as agro_models

    if field_id := payload.get("field_id"):
        field = get_field(str(field_id))
        if not field or field["enterprise_id"] != enterprise_id:
            raise ValueError("Поле не принадлежит выбранному хозяйству.")
    if department := payload.get("department_id"):
        if not any(item["id"] == department for item in list_departments(enterprise_id)):
            raise ValueError("Подразделение не принадлежит выбранному хозяйству.")
    model_id = str(payload.get("model") or "").strip()
    if model_id and model_id not in {item["id"] for item in agro_models.available_models()}:
        raise ValueError("Выбранная модель не установлена.")
    directory = agro_models.model_dir(model_id)
    if not (directory / "model.onnx").is_file():
        raise RuntimeError("Модель диагностики растений не установлена.")
    return directory


def diagnose_plant_file(enterprise_id: str, payload: dict[str, Any], *, filename: str, content: bytes) -> dict[str, Any]:
    """Run the real installed plant model and store the observation in platform memory model."""
    if len(content) > 10 * 1024 * 1024:
        raise ValueError("Файл больше 10 МБ.")
    try:
        from PIL import Image

        from kardon.agro.vision import AgroVisionModel
        from kardon.vision import quality as quality_mod
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Модуль диагностики недоступен: {exc}") from exc
    model_dir = _diagnosis_model(enterprise_id, payload)
    try:
        import numpy as np

        with Image.open(io.BytesIO(content)) as original:
            suffix = {"PNG": ".png", "WEBP": ".webp", "BMP": ".bmp"}.get(original.format or "", ".jpg")
            image = original.convert("RGB")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Не удалось выполнить диагностику: {exc}") from exc
    sha = sha256_bytes(content)
    dest = media_dir() / f"leaf-{sha[:16]}{suffix}"
    field_id = str(payload.get("field_id") or "")
    with get_db() as (db, mode):
        existing_rows = _q(
            db,
            "SELECT * FROM platform_observations WHERE enterprise_id = ? AND kind = 'plant_diagnosis' AND COALESCE(field_id, '') = ? AND image_path = ? ORDER BY created_at DESC LIMIT 20",
            (enterprise_id, field_id, str(dest)),
        )
        for row in existing_rows:
            existing_payload = _json(row.get("payload_json"), {})
            if str(existing_payload.get("model") or "") == model_dir.name:
                duplicate = _public_observation(row)
                duplicate["duplicate"] = True
                return duplicate
    if not dest.exists():
        dest.write_bytes(content)
    try:
        result = AgroVisionModel(model_dir / "model.onnx").predict(image)
        arr = np.asarray(image.resize((256, 256)), dtype=np.float32) / 255.0
        quality = quality_mod.quality_from_rgb(arr)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Не удалось выполнить диагностику: {exc}") from exc
    diagnosis = result.as_dict()
    payload_obs = {
        "crop": result.crop,
        "disease": result.disease,
        "confidence": result.confidence,
        "raw_confidence": diagnosis.get("raw_confidence"),
        "alternatives": diagnosis.get("alternatives") or [],
        "needs_review": result.needs_review,
        "model": result.model,
        "image_sha256": sha,
        "calibration": diagnosis.get("calibration"),
        "guidance": diagnosis.get("guidance"),
        "quality": quality,
        "source": "diagnose",
        "specialist_review_required": True,
        "domain": "Полевая диагностика PlantDoc Clean; PlantVillage — только лаборатория. Не диагноз, проверка специалиста обязательна.",
    }
    observation = create_observation(
        enterprise_id,
        {
            "department_id": str(payload.get("department_id") or ""),
            "field_id": field_id,
            "kind": "plant_diagnosis",
            "title": f"{result.crop} · {result.disease}",
            "body": "Результат локальной модели диагностики растения. Требуется проверка специалистом.",
            "observed_at": str(payload.get("observed_at") or now_iso()[:10]),
            "author": str(payload.get("author") or "KARDON · модель диагностики"),
            "evidence_type": "assumption",
            "payload": payload_obs,
            "image_path": str(dest),
            "review_status": "pending",
            "source": "diagnose",
        },
    )
    observation["source"] = "diagnose"
    observation["image_url"] = f"/api/platform/observations/{observation['id']}/image"
    return observation


def diagnose_plant_batch(enterprise_id: str, payload: dict[str, Any], files: list[dict[str, Any]]) -> dict[str, Any]:
    """Run real plant inference for several photos with per-file error isolation."""
    if not files:
        raise ValueError("Не переданы фотографии растений.")
    if len(files) > 20:
        raise ValueError("За один раз можно проверить не более 20 фотографий.")
    _diagnosis_model(enterprise_id, payload)
    items: list[dict[str, Any]] = []
    created = duplicates = errors = 0
    for entry in files:
        filename = str(entry.get("filename") or "leaf.jpg")[:300]
        content = entry.get("content") or b""
        if not content:
            errors += 1
            items.append({"file": filename, "ok": False, "error": "Файл пуст."})
            continue
        try:
            observation = diagnose_plant_file(enterprise_id, payload, filename=filename, content=content)
            duplicate = bool(observation.pop("duplicate", False))
            if duplicate:
                duplicates += 1
            else:
                created += 1
            items.append({"file": filename, "ok": True, "observation": observation, "duplicate": duplicate})
        except Exception as exc:  # noqa: BLE001
            errors += 1
            items.append({"file": filename, "ok": False, "error": str(exc)})
    return {"items": items, "total": len(files), "created": created, "duplicates": duplicates, "errors": errors}


def observation_image(observation_id: str) -> Path | None:
    with get_db() as (db, mode):
        rows = _q(db, "SELECT image_path FROM platform_observations WHERE id = ?", (observation_id,))
        if not rows:
            return None
        path = Path(str(rows[0].get("image_path") or ""))
        if path.is_file():
            return path
        return None


# ---------------------------------------------------------- overview / box


def _sum_costs(values: Any) -> float:
    if not isinstance(values, dict):
        return 0.0
    total = 0.0
    for key, value in values.items():
        if key in {"total", "note", "currency"}:
            continue
        if isinstance(value, (int, float)):
            total += float(value)
        elif isinstance(value, str):
            try:
                total += float(value.replace(" ", "").replace(",", "."))
            except ValueError:
                pass
    return round(total, 2)


def enterprise_overview(enterprise_id: str) -> dict[str, Any]:
    ensure_default_enterprise()
    with get_db() as (db, mode):
        enterprise = _require_enterprise(db, enterprise_id)
        departments = _q(db, "SELECT * FROM platform_departments WHERE enterprise_id = ? ORDER BY kind, name", (enterprise_id,))
        fields = _q(db, "SELECT f.*, d.name AS department_name, p.name AS parcel_name FROM platform_fields f LEFT JOIN platform_departments d ON d.id = f.department_id LEFT JOIN platform_land_parcels p ON p.id = f.parcel_id WHERE f.enterprise_id = ? ORDER BY f.name", (enterprise_id,))
        parcels = [_public_parcel(row) for row in _q(db, "SELECT * FROM platform_land_parcels WHERE enterprise_id = ? ORDER BY status, name", (enterprise_id,))]
        equipment_rows = _q(db, "SELECT e.*, d.name AS department_name FROM platform_equipment e LEFT JOIN platform_departments d ON d.id = e.department_id WHERE e.enterprise_id = ? ORDER BY e.name", (enterprise_id,))
        equipment = []
        for row in equipment_rows:
            item = _public_equipment(row)
            health = evaluate_health(db, row, record_history=False)
            item["health_state"] = health["state"]
            item["health_label"] = health["label"]
            item["health_reasons"] = health["reasons"]
            equipment.append(item)
        incidents = _q(db, "SELECT i.*, e.name AS equipment_name FROM platform_incidents i JOIN platform_equipment e ON e.id = i.equipment_id WHERE e.enterprise_id = ? ORDER BY i.date DESC, i.created_at DESC LIMIT 20", (enterprise_id,))
        records = list_production(enterprise_id, limit=80)
        expenses = [item for item in records if item.get("kind") == "expense"]
        by_category: dict[str, float] = {}
        for item in expenses:
            cat = str((item.get("meta") or {}).get("category") or item.get("title") or "Прочее")
            by_category[cat] = round(by_category.get(cat, 0) + float(item.get("value_rub") or 0), 2)
        memory = list_memory(enterprise_id, limit=8)["items"]
        observations = list_observations(enterprise_id, limit=20)
        documents = list_documents(enterprise_id)
        notifications = list_notifications(enterprise_id, limit=10)
        state_counts: dict[str, int] = {}
        for item in equipment:
            state_counts[item["health_state"]] = state_counts.get(item["health_state"], 0) + 1
        production_series = [item for item in records if item.get("kind") != "expense"]
        return {
            "enterprise": enterprise,
            "departments": departments,
            "fields": fields,
            "parcels": parcels,
            "equipment": equipment,
            "equipment_state_counts": state_counts,
            "incidents": incidents,
            "production_records": records[:20],
            "production_series": production_series[:60],
            "expenses": {"total": round(sum(by_category.values()), 2), "by_category": by_category, "count": len(expenses)},
            "memory": memory,
            "observations": observations,
            "documents": documents[:20],
            "documents_count": len(documents),
            "notifications": notifications,
            "storage": {"backend": mode, "edition": "box" if os.environ.get("KARDON_BOX") == "1" else "desktop"},
        }


def box_status() -> dict[str, Any]:
    from kardon.version import __version__
    from kardon.core import model_pack

    cfg = load_config()
    mode = active_mode()
    db_ok = True
    db_detail = "SQLite (локальный файл)"
    counts: dict[str, int] = {}
    try:
        with get_db() as (db, m):
            for table in ("platform_enterprises", "platform_fields", "platform_equipment", "platform_memory_entries", "platform_documents", "platform_production_records"):
                try:
                    counts[table.replace("platform_", "")] = int(_q(db, f"SELECT COUNT(*) AS c FROM {table}")[0]["c"])
                except Exception:  # noqa: BLE001
                    counts[table.replace("platform_", "")] = 0
        if mode == "postgres":
            pg = cfg.get("postgres") or {}
            db_detail = f"PostgreSQL {pg.get('host')}:{pg.get('port')}/{pg.get('dbname')}"
    except Exception as exc:  # noqa: BLE001
        db_ok = False
        db_detail = f"База недоступна: {exc}"
    models_ok = False
    models_count = 0
    active_model = ""
    try:
        info = plant_model_info()
        models_ok = bool(info.get("available"))
        active_model = str(info.get("active") or "")
        models_count = len(info.get("models") or [])
    except Exception:  # noqa: BLE001
        pass
    pack = {"ok": False, "components": 0, "bytes": 0}
    try:
        result = model_pack.verify_pack(verify_hashes=False)
        pack = {"ok": bool(result.get("ok")), "components": len(result.get("components") or []), "bytes": int(result.get("total_bytes") or 0)}
    except Exception:  # noqa: BLE001
        pass
    data_total = 0
    for path in data_dir().rglob("*"):
        try:
            if path.is_file():
                data_total += path.stat().st_size
        except OSError:
            continue
    backups_dir = data_dir() / "backups"
    backups = sorted([p.name for p in backups_dir.glob("*") if p.is_file()], reverse=True)[:10] if backups_dir.exists() else []
    last_backup = None
    if backups:
        try:
            bp = backups_dir / backups[0]
            last_backup = {"name": bp.name, "bytes": bp.stat().st_size, "modified_at": datetime.fromtimestamp(bp.stat().st_mtime, UTC).isoformat(timespec="seconds")}
        except OSError:
            last_backup = None
    disk_free = disk_total = 0
    try:
        usage = shutil.disk_usage(data_dir())
        disk_free, disk_total = int(usage.free), int(usage.total)
    except OSError:
        pass
    events: list[dict[str, Any]] = []
    try:
        with get_db() as (db, m):
            events = _q(db, "SELECT * FROM platform_system_events ORDER BY created_at DESC LIMIT 20")
    except Exception:  # noqa: BLE001
        pass
    ocr_ok = False
    try:
        from kardon.core import documents as docs_mod

        ocr_ok = bool(docs_mod.rapidocr_available())
    except Exception:  # noqa: BLE001
        pass
    one_c_cfg = cfg.get("one_c") or {}
    schedule = cfg.get("backup_schedule") or {"enabled": False, "interval_hours": 24, "keep": 10}
    ready = bool(db_ok and models_ok and pack["ok"] and ocr_ok and disk_free > 500 * 1024 * 1024)
    return {
        "edition": "box" if os.environ.get("KARDON_BOX") == "1" else "desktop-software-box",
        "version": __version__,
        "concept_note": "Программная редакция KARDON BOX. Физическое устройство — концепт; используется то же ядро KARDON.",
        "readiness": {"ready": ready, "summary": "Система готова к работе" if ready else "Требуется внимание: проверьте сервисы и свободное место"},
        "services": [
            {"id": "backend", "label": "Backend KARDON", "ok": True, "detail": f"FastAPI {__version__}"},
            {"id": "database", "label": "База данных", "ok": db_ok, "detail": db_detail},
            {"id": "models", "label": "Локальные модели растений", "ok": models_ok, "detail": f"{active_model or '—'} · {models_count} моделей"},
            {"id": "model_pack", "label": "Комплект моделей", "ok": bool(pack["ok"]), "detail": f"{pack['components']} компонентов · {round(pack['bytes'] / 1048576, 1)} МБ"},
            {"id": "ocr", "label": "OCR документов", "ok": bool(ocr_ok), "detail": "RapidOCR / PP-OCRv5 Cyrillic" if ocr_ok else "недоступен"},
            {"id": "disk", "label": "Дисковое пространство", "ok": disk_free > 500 * 1024 * 1024, "detail": f"свободно {round(disk_free / 1073741824, 1)} из {round(disk_total / 1073741824, 1)} ГБ"},
            {"id": "integrations", "label": "Интеграции", "ok": True, "detail": f"1С: {'настроена' if one_c_cfg.get('enabled') else 'учебный стенд / не подключена'}"},
        ],
        "storage": {"data_dir": str(data_dir()), "bytes": data_total, "media_dir": str(media_dir()), "disk_free_bytes": disk_free, "disk_total_bytes": disk_total},
        "counts": counts,
        "backups": backups,
        "last_backup": last_backup,
        "backup_schedule": schedule,
        "events": events,
        "backend": mode,
        "pack": pack,
        "limits": {"single_file_mb": 60, "postgres_optional": True},
    }


def backup_data(note: str = "") -> dict[str, Any]:
    from kardon.version import __version__

    target_dir = data_dir() / "backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = target_dir / f"KARDON-BOX-{stamp}.zip"
    files: dict[str, dict[str, Any]] = {}
    table_dump: dict[str, Any] = {"schema": "kardon.platform-backup/1", "created_at": now_iso(), "tables": {}}
    with get_db() as (db, mode):
        for table in [s.split("EXISTS ")[1].split(" ")[0] for s in SCHEMA_STATEMENTS if s.startswith("CREATE TABLE IF NOT EXISTS platform_")]:
            try:
                table_dump["tables"][table] = _q(db, f"SELECT * FROM {table}")
            except Exception:  # noqa: BLE001
                table_dump["tables"][table] = []
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in data_dir().rglob("*"):
            if not path.is_file() or target == path:
                continue
            if any(part in {"backups", "cache", "thumbs"} for part in path.parts):
                continue
            if path.stat().st_size > 200 * 1024 * 1024:
                continue
            rel = path.relative_to(data_dir()).as_posix()
            archive.write(path, rel)
            files[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
        archive.writestr("platform-backup.json", json.dumps(table_dump, ensure_ascii=False, indent=2))
        manifest = {"schema": "kardon.backup/1", "version": __version__, "created_at": now_iso(), "note": note[:300], "files": files, "platform_backup": "platform-backup.json"}
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return {"name": target.name, "path": str(target), "bytes": target.stat().st_size, "sha256": sha256_file(target), "created_at": now_iso(), "files": len(files), "platform_tables": len(table_dump["tables"])}


# --------------------------------------------------------- open format I/O


def export_platform(enterprise_id: str) -> dict[str, Any]:
    overview = enterprise_overview(enterprise_id)
    with get_db() as (db, mode):
        memory = list_memory(enterprise_id, limit=1000, status="all")["items"]
        return {
            "schema": "kardon.open-farm/1.0",
            "exported_at": now_iso(),
            "enterprise": overview["enterprise"],
            "departments": overview["departments"],
            "fields": overview["fields"],
            "land_parcels": overview["parcels"],
            "equipment": overview["equipment"],
            "maintenance": _q(db, "SELECT m.* FROM platform_maintenance m JOIN platform_equipment e ON e.id = m.equipment_id WHERE e.enterprise_id = ?", (enterprise_id,)),
            "metrics": _q(db, "SELECT m.* FROM platform_metrics m JOIN platform_equipment e ON e.id = m.equipment_id WHERE e.enterprise_id = ?", (enterprise_id,)),
            "incidents": _q(db, "SELECT i.* FROM platform_incidents i JOIN platform_equipment e ON e.id = i.equipment_id WHERE e.enterprise_id = ?", (enterprise_id,)),
            "production_records": list_production(enterprise_id, limit=2000),
            "observations": [{k: v for k, v in item.items() if k not in {"image_path"}} for item in list_observations(enterprise_id)],
            "memory": memory,
            "documents": [{k: v for k, v in item.items() if k != "file_path"} for item in list_documents(enterprise_id)],
        }


def export_geojson(enterprise_id: str) -> dict[str, Any]:
    features = []
    with get_db() as (db, mode):
        for field in list_fields(enterprise_id):
            features.append({"type": "Feature", "properties": {"kind": "field", "id": field["id"], "name": field["name"], "crop": field.get("crop"), "area_ha": field.get("area_ha")}, "geometry": None})
        for parcel in list_parcels(enterprise_id):
            geo = parcel.get("geo") or {}
            geometry = geo.get("geometry") or geo.get("feature") or None
            features.append({"type": "Feature", "properties": {"kind": "parcel", "id": parcel["id"], "name": parcel["name"], "status": parcel["status"], "area_ha": parcel["area_ha"]}, "geometry": geometry or {"type": "Point", "coordinates": []}})
    return {"type": "FeatureCollection", "schema": "kardon.geojson/1.0", "features": features}


def import_equipment_rows(enterprise_id: str, rows: list[dict[str, Any]], *, source: str = "import", job_id: str = "") -> dict[str, Any]:
    created = 0
    skipped = 0
    created_ids: list[str] = []
    with get_db() as (db, mode):
        _require_enterprise(db, enterprise_id)
        existing = {str(row.get("external_id") or "") for row in _q(db, "SELECT external_id FROM platform_equipment WHERE enterprise_id = ?", (enterprise_id,)) if row.get("external_id")}
    for raw in rows:
        external_id = str(raw.get("external_id") or raw.get("inventory_no") or "").strip()
        if external_id and external_id in existing:
            skipped += 1
            continue
        payload = {
            "name": str(raw.get("name") or "").strip(),
            "department_id": str(raw.get("department_id") or ""),
            "category": str(raw.get("category") or "other"),
            "manufacturer": str(raw.get("manufacturer") or ""),
            "model": str(raw.get("model") or ""),
            "serial": str(raw.get("serial") or ""),
            "inventory_no": str(raw.get("inventory_no") or raw.get("inventory") or ""),
            "acquired_at": str(raw.get("acquired_at") or raw.get("purchase_date") or ""),
            "responsible": str(raw.get("responsible") or ""),
            "location": str(raw.get("location") or ""),
            "notes": str(raw.get("notes") or ""),
            "source": source,
            "external_id": external_id,
            "meta": raw if isinstance(raw, dict) else {},
        }
        if not payload["name"]:
            skipped += 1
            continue
        meta = dict(payload.get("meta") or {})
        if job_id:
            meta["import_job_id"] = job_id
            payload["meta"] = meta
        item = create_equipment(enterprise_id, payload)
        created_ids.append(str(item["id"]))
        existing.add(external_id)
        created += 1
    return {"created": created, "skipped": skipped, "total": len(rows), "created_ids": created_ids}


def parse_tabular(filename: str, content: bytes, entity: str = "equipment") -> tuple[list[str], list[dict[str, Any]]]:
    name = filename.lower()
    if name.endswith(".json"):
        payload = json.loads(content.decode("utf-8-sig"))
        rows = payload.get("rows") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise ValueError("JSON должен содержать массив записей или объект с полем rows.")
        rows = [row for row in rows if isinstance(row, dict)]
        columns = sorted({key for row in rows for key in row})
        return columns, rows
    if name.endswith(".xlsx"):
        try:
            import openpyxl  # type: ignore

            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            values = list(ws.iter_rows(values_only=True))
            if not values:
                return [], []
            headers = [str(item or "").strip() for item in values[0]]
            rows = []
            for row in values[1:]:
                if not any(cell is not None and str(cell).strip() for cell in row):
                    continue
                rows.append({headers[i]: row[i] if i < len(row) else "" for i in range(len(headers))})
            return headers, rows
        except ImportError as exc:
            raise ValueError("Для импорта Excel установите openpyxl или сохраните файл как CSV.") from exc
    text = content.decode("utf-8-sig")
    sample = text[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    rows = [dict(row) for row in reader]
    return list(reader.fieldnames or []), rows


def preview_table_import(enterprise_id: str, entity: str, filename: str, content: bytes) -> dict[str, Any]:
    columns, rows = parse_tabular(filename, content, entity)
    suggestions = {
        "name": "Название оборудования",
        "manufacturer": "Производитель",
        "model": "Модель",
        "category": "Категория (agri_drone, ground_machinery, ...)",
        "inventory_no": "Инвентарный номер",
        "acquired_at": "Дата приобретения",
        "responsible": "Ответственный",
        "location": "Расположение",
        "serial": "Серийный номер",
        "external_id": "Внешний ID (для защиты от дублей)",
        "title": "Название записи",
        "record_date": "Дата записи",
        "kind": "Тип записи",
        "quantity": "Количество",
        "unit": "Единица",
        "value_rub": "Сумма, ₽",
        "description": "Описание",
    }
    mapping = {col: (col if col in suggestions else "") for col in columns}
    return {
        "entity": entity,
        "filename": filename,
        "columns": columns,
        "suggested_mapping": mapping,
        "field_labels": suggestions,
        "preview": rows[:10],
        "total_rows": len(rows),
        "source_hash": sha256_bytes(content),
        "warning": "Импорт только добавляет новые записи и не перезаписывает существующие; дубли определяются по external_id/hash.",
    }


def confirm_table_import(enterprise_id: str, entity: str, filename: str, content: bytes, mapping: dict[str, str], *, job_id: str = "") -> dict[str, Any]:
    _, rows = parse_tabular(filename, content, entity)
    mapped: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for source_col, target in (mapping or {}).items():
            if target and source_col in row:
                item[target] = row[source_col]
        if item:
            mapped.append(item)
    result: dict[str, Any] = {"entity": entity, "rows": len(mapped)}
    job_id = job_id or _new_id("impj")
    if entity == "equipment":
        result |= import_equipment_rows(enterprise_id, mapped, source="historical-import", job_id=job_id)
    elif entity in {"production", "expense"}:
        created = 0
        created_ids: list[str] = []
        for item in mapped:
            if entity == "expense":
                item["kind"] = "expense"
                if not item.get("title"):
                    item["title"] = item.get("description") or "Расход"
                meta = dict(item.get("meta") or {}) if isinstance(item.get("meta"), dict) else {}
                meta["category"] = item.get("category") or item.get("expense_category") or "Прочее"
                item["meta"] = meta
            payload = {
                "department_id": item.get("department_id", ""),
                "field_id": item.get("field_id", ""),
                "kind": item.get("kind") or "record",
                "title": item.get("title") or item.get("name") or "Историческая запись",
                "record_date": str(item.get("record_date") or item.get("date") or "")[:40] or now_iso()[:10],
                "quantity": _num(item.get("quantity")),
                "unit": item.get("unit", ""),
                "value_rub": _num(item.get("value_rub", item.get("amount"))),
                "description": item.get("description", ""),
                "source": f"historical-import:{filename}",
                "responsible": item.get("responsible", ""),
                "external_id": item.get("external_id", ""),
                "meta": item.get("meta") or {},
                "import_job_id": job_id,
            }
            record = create_production_record(enterprise_id, payload)
            created_ids.append(str(record["id"]))
            created += 1
        result["created"] = created
        result["created_ids"] = created_ids
    else:
        raise ValueError("Поддерживаются entity: equipment, production, expense.")
    with get_db() as (db, mode):
        _x(db, "INSERT INTO platform_exchange_journal (id, enterprise_id, direction, entity, format, mode, status, rows, message, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (_new_id("exj"), enterprise_id, "import", entity, "table", "historical", "applied", len(mapped), f"Импортировано из {filename}", sha256_bytes(content), now_iso()))
        _x(db, "INSERT INTO platform_import_jobs (id, enterprise_id, kind, filename, status, report_json, created_ids_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (job_id, enterprise_id, entity, filename[:240], "applied", _dump({"rows": len(mapped), "created": result.get("created", 0), "skipped": result.get("skipped", 0)}), _dump(result.get("created_ids") or []), now_iso()))
    result["job_id"] = job_id
    return result


def _num(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(str(value).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return 0.0


# --------------------------------------------------------------- PDF report


def build_platform_pdf(title: str, subtitle: str, sections: list[tuple[str, list[str]]]) -> bytes:
    from kardon.reports.intelligence import _font_pair, _pdf

    pdf = _pdf()
    sans, bold = _font_pair()
    pdf.set_font("Sans", "B", 18)
    pdf.set_text_color(20, 24, 20)
    pdf.multi_cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=9)
    pdf.set_text_color(100, 100, 92)
    pdf.multi_cell(0, 5, subtitle, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    for heading, lines in sections:
        if pdf.get_y() > 255:
            pdf.add_page()
        pdf.set_font("Sans", "B", 11)
        pdf.set_text_color(20, 24, 20)
        pdf.multi_cell(0, 6, heading, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Sans", size=8.8)
        pdf.set_text_color(40, 44, 40)
        for line in lines:
            if pdf.get_y() > 270:
                pdf.add_page()
            pdf.multi_cell(0, 5, str(line), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
    return bytes(pdf.output())


PARCEL_SOIL_LABELS = {
    "ph_kcl": ("pH KCl", ""),
    "moisture_pct": ("Влажность", "%"),
    "organic_pct": ("Органическое вещество", "%"),
    "n_mg_kg": ("Азот N", "мг/кг"),
    "p_mg_kg": ("Фосфор P", "мг/кг"),
    "k_mg_kg": ("Калий K", "мг/кг"),
    "contamination": ("Загрязнение", ""),
}
PARCEL_CLIMATE_LABELS = {
    "avg_temp_c": ("Средняя температура", "°C"),
    "precipitation_mm_year": ("Осадки", "мм/год"),
}


def parcel_evidence_text(data: dict[str, Any], labels: dict[str, tuple[str, str]]) -> str:
    """Documentary parcel evidence: state, units, source; no inferred soil rating."""
    values = []
    for key, (title, unit) in labels.items():
        value = data.get(key)
        if value is None or value == "":
            continue
        suffix = f" {unit}" if unit else ""
        values.append(f"{title}: {value}{suffix}")
    missing = [title for key, (title, _unit) in labels.items() if data.get(key) is None or data.get(key) == ""]
    if not values:
        return "нет данных" + (f" · не указано: {', '.join(missing)}" if missing else "")
    state = "подтверждено" if data.get("confirmed") else "предварительно"
    parts = [state, *values]
    meta = []
    for key, title in (("source", "источник"), ("method", "метод"), ("measured_at", "дата")):
        if data.get(key):
            meta.append(f"{title}: {data[key]}")
    line = "; ".join(parts)
    if meta:
        line += " · " + "; ".join(meta)
    if missing:
        line += f" · не указано: {', '.join(missing)}"
    if data.get("note"):
        line += f" · примечание: {data['note']}"
    return line


def parcel_report(parcel_id: str) -> bytes:
    parcel = get_parcel(parcel_id)
    if not parcel:
        raise LookupError("Участок не найден.")
    enterprise = get_enterprise(str(parcel["enterprise_id"])) or {}
    costs = parcel.get("cost_assumptions") or {}
    soil = parcel.get("soil") or {}
    climate = parcel.get("climate") or {}
    missing_items = list(parcel.get("missing") or [])
    for prefix, data, labels in (("почва", soil, PARCEL_SOIL_LABELS), ("климат", climate, PARCEL_CLIMATE_LABELS)):
        for key, (title, _unit) in labels.items():
            if key not in data or data.get(key) is None or data.get(key) == "":
                missing_items.append(f"{prefix}: {title} — не указано (не ноль и не норма)")
    sections = [
        ("Что известно об участке", [
            f"Название: {parcel['name']}",
            f"Площадь: {parcel['area_ha']} га · статус: {parcel['status']}",
            f"Назначение: {parcel.get('purpose') or '—'}",
            f"Описание: {parcel.get('description') or '—'}",
            f"История использования: {parcel.get('history_notes') or '—'}",
            f"Почвенные сведения: {parcel_evidence_text(soil, PARCEL_SOIL_LABELS)}",
            f"Климатические ориентиры: {parcel_evidence_text(climate, PARCEL_CLIMATE_LABELS)}",
        ]),
        ("Какие сведения отсутствуют", [f"— {item}" for item in missing_items] or ["— Все заявленные сведения заполнены; полнота требует подтверждения обследованием."]),
        ("Предварительные расходы на освоение (учебные допущения)", [f"{key}: {value}" for key, value in costs.items() if key not in {"note", "currency"}] + [f"ИТОГО: {parcel.get('total_cost', 0):,.2f} ₽".replace(",", " ")] + ([str(costs.get("note"))] if costs.get("note") else [])),
        ("Ограничения", [
            "Отчёт предварительный: сведения получены из импортированных материалов и ручных записей, а не из полного полевого обследования.",
            "Недостающие данные не заменяются предположениями; экономические показатели — редактируемые учебные допущения.",
            "Перед освоением необходимы почвенное обследование, уточнение границ и оценка ограничений.",
        ]),
    ]
    return build_platform_pdf(
        f"Оценка земельного участка: {parcel['name']}",
        f"{enterprise.get('name', '')} · KARDON 3.0 · учебные/предварительные данные",
        sections,
    )


def _observation_report_line(item: dict[str, Any]) -> str:
    payload = item.get("payload") or {}
    confidence = payload.get("confidence")
    confidence_text = f"{round(float(confidence) * 100)}%" if isinstance(confidence, (int, float)) else "—"
    review = payload.get("review") or {}
    corrected = review.get("corrected") if isinstance(review, dict) else None
    status = str(item.get("review_status") or "pending")
    if isinstance(corrected, dict) and corrected:
        status += f"; исправлено: {corrected.get('crop', '')} · {corrected.get('disease', '')}"
    reviewer = item.get("reviewer") or "—"
    source = "локальная модель" if item.get("source") in {"diagnose", "model", ""} else str(item.get("source"))
    return (
        f"#{item.get('id')} · {item.get('observed_at')} · {item.get('title')}"
        f" · уверенность: {confidence_text} · модель: {payload.get('model') or '—'}"
        f" · источник: {source} · проверка: {status} ({reviewer})"
    )


def field_report(field_id: str) -> bytes:
    field = get_field(field_id)
    if not field:
        raise LookupError("Поле не найдено.")
    enterprise = get_enterprise(str(field["enterprise_id"])) or {}
    sections = [
        ("Паспорт поля", [
            f"Поле: {field['name']} · {field.get('crop') or '—'} · {field.get('area_ha') or 0} га",
            f"Подразделение: {field.get('department_name') or '—'}",
            f"Почва: {field.get('soil') or '—'}",
            f"Примечание: {field.get('notes') or '—'}",
        ]),
        ("Наблюдения растений", [_observation_report_line(item) for item in (field.get("observations") or [])[:20]] or ["Наблюдений пока нет."]),
        ("Корпоративная память", [f"{item.get('observed_at')} · {item.get('kind_label')}: {item.get('title')} — {item.get('body')[:160]}" for item in (field.get("memory") or [])[:20]] or ["Записей памяти пока нет."]),
        ("Документы", [f"{item.get('doc_date')} · {item.get('title')}" for item in (field.get("documents") or [])[:20]] or ["Документы не привязаны."]),
        ("Ограничения", ["Отчёт содержит импортированные и учебные сведения; результат модели — предположение, проверка специалистом обязательна."]),
    ]
    return build_platform_pdf(f"Паспорт поля: {field['name']}", f"{enterprise.get('name', '')} · KARDON 3.0", sections)


def field_observations_csv(field_id: str) -> bytes:
    field = get_field(field_id)
    if not field:
        raise LookupError("Поле не найдено.")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "id", "field_id", "observed_at", "kind", "title", "crop", "disease",
        "confidence", "model", "source", "review_status", "reviewer", "review_note",
        "corrected_crop", "corrected_disease", "image_sha256",
    ])
    for item in field.get("observations") or []:
        payload = item.get("payload") or {}
        review = payload.get("review") or {}
        corrected = review.get("corrected") if isinstance(review, dict) else {}
        writer.writerow([
            item.get("id"), field_id, item.get("observed_at"), item.get("kind"), item.get("title"),
            payload.get("crop") or "", payload.get("disease") or "", payload.get("confidence") or "",
            payload.get("model") or "", item.get("source") or "", item.get("review_status") or "",
            item.get("reviewer") or "", item.get("review_note") or "",
            (corrected or {}).get("crop", ""), (corrected or {}).get("disease", ""),
            payload.get("image_sha256") or "",
        ])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def equipment_report(equipment_id: str) -> bytes:
    equipment = get_equipment(equipment_id)
    if not equipment:
        raise LookupError("Оборудование не найдено.")
    enterprise = get_enterprise(str(equipment["enterprise_id"])) or {}
    health = equipment["health"]
    sections = [
        ("Информационный паспорт оборудования", [
            f"{equipment['name']} · {equipment.get('category_label')}",
            f"Производитель: {equipment.get('manufacturer') or '—'} · модель: {equipment.get('model') or '—'}",
            f"Инвентарный номер: {equipment.get('inventory_no') or '—'} · серийный: {equipment.get('serial') or '—'}",
            f"Ответственный: {equipment.get('responsible') or '—'} · расположение: {equipment.get('location') or '—'}",
            f"Состояние: {health['label']}",
            *["— " + reason for reason in health.get("reasons", [])],
        ]),
        ("Технические показатели", [f"{item['recorded_at']} · {item['metric']} = {item['value']} {item.get('unit') or ''} ({item.get('source') or ''})" for item in equipment.get("metrics", [])[-20:]] or ["Импортированных показателей нет."]),
        ("Обслуживание", [f"{item.get('date')} · {item.get('kind')} · {item.get('description')} · {item.get('cost')} ₽" for item in equipment.get("maintenance", [])] or ["Записей обслуживания нет."]),
        ("Инциденты", [f"{item.get('date')} · {item.get('title')} · статус: {item.get('verification_status')} · {item.get('conclusion') or ''}" for item in health.get("incidents", [])] or ["Инцидентов не зарегистрировано."]),
        ("Ограничения", [health["method_note"], "Учебные/демонстрационные данные явно помечены и не являются показаниями реального оборудования."]),
    ]
    return build_platform_pdf(f"Карточка оборудования: {equipment['name']}", f"{enterprise.get('name', '')} · KARDON 3.0", sections)


def enterprise_report(enterprise_id: str) -> bytes:
    overview = enterprise_overview(enterprise_id)
    ent = overview["enterprise"]
    sections = [
        ("Предприятие", [f"{ent['name']} · {ent.get('region') or '—'}", str(ent.get("description") or "")]),
        ("Подразделения", [f"{item['name']} · {item['kind']} · {item.get('head') or '—'}" for item in overview["departments"]] or ["Подразделений нет."]),
        ("Поля и земля", [f"{item['name']} · {item.get('crop') or '—'} · {item.get('area_ha')} га" for item in overview["fields"]] + [f"Участок: {item['name']} · {item['area_ha']} га · {item['status']}" for item in overview["parcels"]]),
        ("Оборудование", [f"{item['name']} · {item['health_label']}" for item in overview["equipment"]] or ["Оборудование не учтено."]),
        ("Производственные записи", [f"{item['record_date']} · {item['title']} · {item.get('quantity')} {item.get('unit')} · {item.get('value_rub')} ₽" for item in overview["production_records"][:20]] or ["Записей нет."]),
        ("Расходы", [f"{key}: {value:,.2f} ₽".replace(",", " ") for key, value in overview["expenses"]["by_category"].items()] + [f"ИТОГО: {overview['expenses']['total']:,.2f} ₽".replace(",", " ")]),
        ("Память предприятия", [f"{item['observed_at']} · {item['kind_label']}: {item['title']}" for item in overview["memory"]] or ["Записей памяти нет."]),
        ("Ограничения", ["Сводка построена по данным предприятия; учебные/демонстрационные значения явно помечены. Не является бухгалтерским или полевым испытанием."]),
    ]
    return build_platform_pdf(f"Обзор предприятия: {ent['name']}", "KARDON 3.0 · сводный отчёт", sections)


# --------------------------------------------------------------- demo seed


def _purge_demo(db: Any, mode: str) -> None:
    demo_rows = _q(db, "SELECT id FROM platform_enterprises WHERE is_demo = 1")
    for row in demo_rows:
        eid = row["id"]
        entry_ids = [r["id"] for r in _q(db, "SELECT id FROM platform_memory_entries WHERE enterprise_id = ?", (eid,))]
        for entry_id in entry_ids:
            _x(db, "DELETE FROM platform_memory_links WHERE entry_id = ?", (entry_id,))
            _x(db, "DELETE FROM platform_memory_history WHERE entry_id = ?", (entry_id,))
        equip_ids = [r["id"] for r in _q(db, "SELECT id FROM platform_equipment WHERE enterprise_id = ?", (eid,))]
        for eq in equip_ids:
            for table in ("platform_metrics", "platform_incidents", "platform_state_history", "platform_maintenance", "platform_demo_ops"):
                _x(db, f"DELETE FROM {table} WHERE equipment_id = ?", (eq,))
        user_ids = [r["id"] for r in _q(db, "SELECT id FROM platform_users WHERE enterprise_id = ?", (eid,))]
        for uid in user_ids:
            _x(db, "DELETE FROM platform_sessions WHERE user_id = ?", (uid,))
        for table in ("platform_observations", "platform_production_records", "platform_memory_entries", "platform_documents", "platform_notifications", "platform_table_imports", "platform_exchange_journal", "platform_system_events", "platform_exchange_profiles", "platform_import_jobs", "platform_entity_links", "platform_users"):
            _x(db, f"DELETE FROM {table} WHERE enterprise_id = ?", (eid,))
        for entry_id in entry_ids:
            if mode == "sqlite":
                try:
                    db.execute("DELETE FROM platform_memory_fts WHERE entry_id = ?", (entry_id,))
                except sqlite3.OperationalError:
                    pass
        _x(db, "DELETE FROM platform_1c_stand WHERE enterprise_id = ?", (eid,))
        _x(db, "DELETE FROM platform_equipment WHERE enterprise_id = ?", (eid,))
        _x(db, "DELETE FROM platform_fields WHERE enterprise_id = ?", (eid,))
        _x(db, "DELETE FROM platform_land_parcels WHERE enterprise_id = ?", (eid,))
        _x(db, "DELETE FROM platform_departments WHERE enterprise_id = ?", (eid,))
        _x(db, "DELETE FROM platform_enterprises WHERE id = ?", (eid,))


def reset_demo() -> dict[str, Any]:
    with get_db() as (db, mode):
        _purge_demo(db, mode)
    return seed_demo(force=False)


def seed_demo(*, force: bool = True) -> dict[str, Any]:
    ensure_default_enterprise()
    with get_db() as (db, mode):
        existing = _q(db, "SELECT * FROM platform_enterprises WHERE is_demo = 1 LIMIT 1")
        if existing and not force:
            return {"enterprise_id": existing[0]["id"], "seeded": False}
    if force:
        with get_db() as (db, mode):
            _purge_demo(db, mode)
    now = now_iso()
    today = datetime.now(UTC)
    enterprise = create_enterprise(
        {
            "name": "Учебное хозяйство KARDON (демо)",
            "description": "Единое учебное предприятие KARDON 3.0: растениеводство, животноводство, птицеводство, оборудование, земля, корпоративная память и интеграции. Все данные синтетические и явно помечены.",
            "region": "Учебный регион · демонстрационные данные",
            "profile": "mixed",
        }
    )
    with get_db() as (db, mode):
        _x(db, "UPDATE platform_enterprises SET is_demo = 1, profile = 'mixed' WHERE id = ?", (enterprise["id"],))
    eid = enterprise["id"]
    crop = create_department(eid, {"name": "Растениеводство «Северное»", "kind": "crop", "head": "Учебный агроном (демо)", "notes": "4 поля, учебные данные"})
    livestock = create_department(eid, {"name": "Молочно-товарная ферма №1", "kind": "livestock", "head": "Учебный зоотехник (демо)", "notes": "Агрегированные учебные показатели"})
    poultry = create_department(eid, {"name": "Птицефабрика «Утренняя»", "kind": "poultry", "head": "Учебный птицевод (демо)", "notes": "Агрегированные учебные показатели"})
    tech = create_department(eid, {"name": "Служба техники и оборудования", "kind": "other", "head": "Учебный инженер (демо)", "notes": "Паспорта и обслуживание"})

    # Land parcels + fields
    parcel_specs = [
        ("parcel-north", "Северный клин", 42.5, "used", "Пшеница яровая (учебная)", "Учебный участок №1", "Поле №1 · Северный клин", "Пшеница яровая (учебная)", "Чернозём выщелоченный", "Плановое поле учебного хозяйства. История: пшеница, контроль влажности."),
        ("parcel-south", "Южный склон", 18.0, "used", "Картофель (учебный)", "Учебный участок №2", "Поле №2 · Южный склон", "Картофель (учебный)", "Суглинок средний", "Плановое поле учебного хозяйства. История: картофель, диагностика листьев."),
        ("parcel-garden", "Огородный участок", 6.5, "used", "Томат (учебный)", "Учебный участок №3", "Поле №3 · Огородный участок", "Томат (учебный)", "Чернозём тучный", "Небольшой участок для томатов и наблюдений."),
        ("parcel-east", "Восточный массив", 28.0, "used", "Кукуруза (учебная)", "Учебный участок №4", "Поле №4 · Восточный массив", "Кукуруза (учебная)", "Чернозём типичный", "Массив кукурузы; плановые производственные записи."),
    ]
    field_ids = {}
    parcel_ids = {}
    for pid, pname, area, status, purpose, desc, fname, crop_name, soil, notes in parcel_specs:
        parcel = create_parcel(
            eid,
            {
                "name": pname,
                "area_ha": area,
                "status": status,
                "purpose": purpose,
                "description": desc,
                "history_notes": notes,
                "soil": {"type": soil, "note": "Учебное описание, не лабораторный анализ"},
                "climate": {"note": "Учебные климатические условия, не метеоданные станции"},
                "geo": {"coordinates_approx": [83.6, 57.1], "note": "Учебные координаты"},
                "known": ["Площадь и назначение", "История использования (учебная)"],
                "missing": ["Полный агрохимический анализ почвы"],
                "cost_assumptions": {"note": "Учебные допущения"},
            },
        )
        parcel_ids[pid] = parcel["id"]
        field = create_field(eid, {"name": fname, "department_id": crop["id"], "parcel_id": parcel["id"], "crop": crop_name, "area_ha": area, "soil": soil, "notes": notes})
        field_ids[pid] = field["id"]

    # Candidate parcel for assessment
    candidate = create_parcel(
        eid,
        {
            "name": "Заливной луг · участок под освоение",
            "area_ha": 14.6,
            "status": "candidate",
            "purpose": "Предварительная оценка сельскохозяйственного участка",
            "description": "Учебный залежный участок для демонстрации предварительной оценки. Часть сведений отсутствует и не подменяется предположениями.",
            "history_notes": "По учебным записям участок не обрабатывался последние 6 лет; ранее использовался под многолетние травы. Сведения требуют проверки.",
            "soil": {"ph_kcl": 5.4, "note": "Одно учебное измерение pH; органическое вещество и питательные элементы не определены"},
            "climate": {"avg_temp_c": 5.8, "precipitation_mm_year": 480, "note": "Учебные климатические ориентиры, не данные станции"},
            "geo": {"coordinates_approx": [83.64, 57.12], "feature": {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[83.62, 57.11], [83.66, 57.11], [83.66, 57.13], [83.62, 57.13], [83.62, 57.11]]]}, "properties": {"name": "Заливной луг (учебный участок)"}}},
            "cost_assumptions": {
                "Агрохимическое обследование": 28000,
                "Расчистка и выравнивание": 42000,
                "Известкование (предварительно)": 36000,
                "Дискование и посев": 24000,
                "Контрольные наблюдения": 12000,
                "note": "Учебные допущения; уточняются после полевого обследования.",
            },
            "known": ["Площадь 14,6 га (учебные сведения)", "pH 5,4 — одно учебное измерение", "Не обрабатывался около 6 лет (учебная история)", "Климатические ориентиры: 5,8 °C, 480 мм/год (учебные)"],
            "missing": ["Полный агрохимический анализ почвы (N, P, K, органическое вещество)", "Уточнение границ и правового статуса участка", "Оценка переувлажнения и дренажа", "Обследование засорённости и фитосанитарного состояния", "Уточнение сметы после осмотра"],
            "assets": ["satellite/landsat_kansas_crops.jpg", "vegetation/wheat_armenia.jpg", "vegetation/cotton_drought.jpg", "terrain/field_surface_educational.ply"],
        },
    )
    parcel_ids["candidate"] = candidate["id"]

    # Equipment
    equipment_specs = [
        ("eqp-drone", "АгроДрон-1 · учебный опрыскиватель", "agri_drone", "Учебный производитель А", "AG-01", "DRN-001", "INV-DRN-001", "2025-03-12", "Иван Петров (учебный)", "База «Северная»", "Акро-демонстрация: исправное оборудование для сценария защитного механизма.", [(0, 48.2, "battery_voltage", "В"), (0, 0.12, "vibration", "g"), (0, 42.0, "motor_temp", "°C"), (0, 11.5, "current", "А")]),
        ("eqp-tractor", "Трактор МТЗ-учебный", "ground_machinery", "Учебный машиностроительный завод", "МТЗ-У", "TR-204", "INV-TR-204", "2022-04-18", "Сергей Смирнов (учебный)", "Машинный двор", "Техника для полевых работ; показатели приближаются к порогу внимания.", [(0, 0.38, "vibration", "g"), (0, 76.0, "motor_temp", "°C"), (0, 22.0, "current", "А")]),
        ("eqp-milker", "Молочный робот-учебный", "livestock_equipment", "Учебный производитель Б", "MR-2", "MLK-002", "INV-MLK-002", "2023-09-01", "Анна Иванова (учебная)", "Коровник №1", "Оборудование животноводческого комплекса, агрегированные учебные данные.", [(0, 24.5, "temperature", "°C"), (0, 0.42, "load", "д.е.")]),
        ("eqp-feeder", "Кормораздатчик-учебный", "feeding", "Учебный производитель В", "KF-3", "FEED-003", "INV-FEED-003", "2024-02-10", "Анна Иванова (учебная)", "Коровник №1", "Система кормления; диагностические измерения ещё не импортированы.", []),
        ("eqp-poultry", "Клеточная линия птичника-учебная", "poultry_equipment", "Учебный производитель Г", "PL-4", "PLT-004", "INV-PLT-004", "2023-05-20", "Ольга Соколова (учебная)", "Птичник №1", "Оборудование птицефабрики, учебные агрегированные показатели.", [(0, 24.2, "temperature", "°C"), (0, 58.0, "humidity", "%"), (0, 8.4, "current", "А")]),
        ("eqp-sensor", "Стационарный датчик влажности почвы-1", "stationary_sensor", "Учебный производитель Д", "SM-1", "SNS-001", "INV-SNS-001", "2025-06-01", "Учебный агроном (демо)", "Северный клин", "Стационарный датчик; учебные значения влажности почвы.", [(0, 0.31, "soil_moisture", "д.е.")]),
        ("eqp-old", "Опрыскиватель учебный (выведен)", "ground_machinery", "Учебный производитель А", "OS-OLD", "OLD-001", "INV-OLD-001", "2018-03-01", "Сергей Смирнов (учебный)", "Архив техники", "Выведен из эксплуатации в 2025 году (учебная запись).", [(0, 0.55, "vibration", "g")]),
    ]
    for eq_id, name, cat, maker, model, serial, inv, acquired, responsible, location, notes, metrics in equipment_specs:
        with get_db() as (db, mode):
            _require_enterprise(db, eid)
            dept = crop["id"] if cat in {"agri_drone", "ground_machinery", "stationary_sensor"} else (livestock["id"] if cat in {"livestock_equipment", "feeding"} else poultry["id"])
            _x(
                db,
                "INSERT INTO platform_equipment (id, enterprise_id, department_id, name, category, manufacturer, model, serial, inventory_no, acquired_at, responsible, location, status_override, retired_at, notes, source, external_id, meta_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (eq_id, eid, dept, name, cat, maker, model, serial, inv, acquired, responsible, location, "retired" if eq_id == "eqp-old" else "", "2025-11-01" if eq_id == "eqp-old" else "", notes, "demo-seed", f"demo:{eq_id}", _dump({"synthetic": True, "is_demo": True}), now, now),
            )
            for days_ago, value, metric, unit in metrics:
                stamp = (today - timedelta(days=days_ago)).isoformat(timespec="seconds")
                _x(db, "INSERT INTO platform_metrics (id, equipment_id, recorded_at, metric, value, unit, source, meta_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (_new_id("met"), eq_id, stamp, metric, value, unit, "демо-журнал диагностики (синтетика)", _dump({"synthetic": True}), stamp))
            evaluate_health(db, {"id": eq_id, "retired_at": "2025-11-01" if eq_id == "eqp-old" else "", "status_override": "retired" if eq_id == "eqp-old" else ""}, record_history=True, source="demo-seed")
        if eq_id in {"eqp-drone", "eqp-tractor", "eqp-poultry"}:
            add_maintenance(eq_id, {"date": (today - timedelta(days=25 if eq_id != "eqp-tractor" else 52)).strftime("%Y-%m-%d"), "kind": "maintenance" if eq_id != "eqp-tractor" else "inspection", "description": "Плановое учебное обслуживание (синтетика).", "cost": 12000 if eq_id == "eqp-drone" else 18500, "hours": 4, "responsible": "Сергей Смирнов (учебный)"})
    # Add a historical closed example incident for the tractor? keep attention demo clean; no open incidents initially.
    # Production records and expenses
    record_specs: list[dict[str, Any]] = []
    for idx, (days, title, kind, dept, field, qty, unit, value, desc, meta) in enumerate(
        [
            (120, "Посев пшеницы: Северный клин", "crop_work", crop["id"], field_ids["parcel-north"], 42.5, "га", 68000, "Учебная производственная запись.", {"synthetic": True}),
            (95, "Посадка картофеля: Южный склон", "crop_work", crop["id"], field_ids["parcel-south"], 18.0, "га", 54000, "Учебная производственная запись.", {"synthetic": True}),
            (60, "Высадка томатов: Огородный участок", "crop_work", crop["id"], field_ids["parcel-garden"], 6.5, "га", 24000, "Учебная производственная запись.", {"synthetic": True}),
            (45, "Посев кукурузы: Восточный массив", "crop_work", crop["id"], field_ids["parcel-east"], 28.0, "га", 39000, "Учебная производственная запись.", {"synthetic": True}),
            (10, "Уборка пшеницы (учебный объём)", "harvest", crop["id"], field_ids["parcel-north"], 168.4, "т", 2694400, "Учебный объём, не фактические данные хозяйства.", {"synthetic": True}),
            (8, "Уборка картофеля (учебный объём)", "harvest", crop["id"], field_ids["parcel-south"], 342.0, "т", 3420000, "Учебный объём.", {"synthetic": True}),
            (5, "Сбор томатов (учебный объём)", "harvest", crop["id"], field_ids["parcel-garden"], 214.5, "т", 4290000, "Учебный объём.", {"synthetic": True}),
            (3, "Уборка кукурузы (учебный объём)", "harvest", crop["id"], field_ids["parcel-east"], 196.0, "т", 2352000, "Учебный объём.", {"synthetic": True}),
        ]
    ):
        record_specs.append({"record_date": (today - timedelta(days=days)).strftime("%Y-%m-%d"), "title": title, "kind": kind, "department_id": dept, "field_id": field, "quantity": qty, "unit": unit, "value_rub": value, "description": desc, "source": "demo-seed", "responsible": "Учебный агроном (демо)", "meta": meta})
    # Livestock & poultry dynamics (aggregate synthetic)
    for i, days in enumerate([28, 21, 14, 7, 1]):
        record_specs.append({"record_date": (today - timedelta(days=days)).strftime("%Y-%m-%d"), "title": "Валовой надой молока (учебный агрегат)", "kind": "livestock_milk", "department_id": livestock["id"], "field_id": "", "quantity": 4120 + i * 35, "unit": "кг/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель по подразделению; не данные реальной фермы.", "source": "demo-seed", "responsible": "Учебный зоотехник (демо)", "meta": {"synthetic": True}})
        record_specs.append({"record_date": (today - timedelta(days=days)).strftime("%Y-%m-%d"), "title": "Сбор яйца (учебный агрегат)", "kind": "poultry_eggs", "department_id": poultry["id"], "field_id": "", "quantity": 28600 + i * 210, "unit": "шт/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель птицефабрики; не данные реального предприятия.", "source": "demo-seed", "responsible": "Учебный птицевод (демо)", "meta": {"synthetic": True}})
        record_specs.append({"record_date": (today - timedelta(days=days)).strftime("%Y-%m-%d"), "title": "Средний привес птицы (учебный агрегат)", "kind": "poultry_gain", "department_id": poultry["id"], "field_id": "", "quantity": 62.4 + i * 0.8, "unit": "г/сутки", "value_rub": 0, "description": "Агрегированный учебный показатель; не ветеринарная диагностика.", "source": "demo-seed", "responsible": "Учебный птицевод (демо)", "meta": {"synthetic": True}})
    # Expenses by categories and dates
    for days, title, cat, amount in [
        (30, "Оплата труда (учебная)", "Оплата труда", 240000),
        (22, "Семена и посадочный материал (учебные)", "Материалы", 142000),
        (18, "Удобрения и средства защиты (учебные)", "Материалы", 96000),
        (15, "Топливо и энергия (учебные)", "Энергия и топливо", 78000),
        (12, "Обслуживание техники (учебное)", "Обслуживание техники", 30500),
        (9, "Корма и ветеринарное сопровождение (учебные)", "Корма", 118000),
        (7, "Корма и содержание птицы (учебные)", "Корма", 89000),
        (4, "Транспорт и логистика (учебные)", "Логистика", 34000),
    ]:
        record_specs.append({"record_date": (today - timedelta(days=days)).strftime("%Y-%m-%d"), "title": title, "kind": "expense", "department_id": "", "field_id": "", "quantity": 0, "unit": "", "value_rub": amount, "description": "Учебное допущение/расход для демонстрации экономики.", "source": "demo-seed", "responsible": "Учебный экономист (демо)", "meta": {"synthetic": True, "category": cat}})
    for payload in record_specs:
        create_production_record(eid, payload)

    # Documents via real OCR (platform_demo files)
    doc_ids: list[str] = []
    doc_specs = [
        ("docs/akt_obsledovaniya_pole.pdf", "Акт обследования поля № 14-У (учебный)", "2026-06-18", "Учебный документ"),
        ("docs/otchet_agronoma.pdf", "Отчёт агронома за июнь 2026 (учебный)", "2026-06-30", "Учебный документ"),
        ("docs/pasport_polya.pdf", "Паспорт поля «Северный клин» (учебный)", "2026-06-01", "Учебный документ"),
        ("docs/scan_akt_obsledovaniya.jpg", "Скан акта обследования (учебный)", "2026-06-18", "Учебный документ"),
    ]
    ocr_ok = True
    for rel, title, date, source in doc_specs:
        asset = demo_asset(rel)
        if not asset:
            continue
        try:
            from kardon.core import documents as docs_mod

            copy_dest = media_dir() / f"doc-{asset.name}"
            if not copy_dest.exists():
                shutil.copyfile(asset, copy_dest)
            ing = docs_mod.ingest(data_dir(), copy_dest, title=title, run_ocr=True, ocr_limit=1, filename=asset.name)
            text = str(ing.get("text") or "")
            engine = str(ing.get("engine") or "rapidocr")
        except Exception:  # noqa: BLE001
            ocr_ok = False
            text = ""
            engine = ""
        doc = add_document(eid, {"title": title, "filename": asset.name, "file_path": str(media_dir() / f"doc-{asset.name}"), "source": source, "doc_date": date, "ocr_text": text, "engine": engine or "недоступно", "status": "recognized" if text else "new", "material_id": rel}, media_dir() / f"doc-{asset.name}")
        doc_ids.append(doc["id"])
        if rel.startswith("docs/akt"):
            link_document(doc["id"], [{"entity_type": "field", "entity_id": field_ids["parcel-north"]}])
        elif rel.startswith("docs/otchet"):
            link_document(doc["id"], [{"entity_type": "field", "entity_id": field_ids["parcel-garden"]}])
        elif rel.startswith("docs/pasport"):
            link_document(doc["id"], [{"entity_type": "field", "entity_id": field_ids["parcel-north"]}, {"entity_type": "parcel", "entity_id": parcel_ids["parcel-north"]}])

    # Real plant diagnosis observations on demo photos
    obs_specs = [
        ("plants/plant_field_tomato_early_blight.jpg", field_ids["parcel-garden"], "Томат · ранняя пятнистость", "2026-06-18", "Учебный агроном (демо)", "confirmed"),
        ("plants/plant_field_potato_late_blight.jpg", field_ids["parcel-south"], "Картофель · фитофтороз", "2026-06-12", "Учебный агроном (демо)", "pending"),
        ("plants/plant_field_corn_rust.jpg", field_ids["parcel-east"], "Кукуруза · ржавчина", "2026-06-15", "Учебный агроном (демо)", "pending"),
        ("plants/plant_field_tomato_bacterial_wrong.jpg", field_ids["parcel-garden"], "Томат · бактериальная пятнистость (сложный случай)", "2026-06-19", "Учебный агроном (демо)", "pending"),
    ]
    for rel, fid, caption, date, author, review in obs_specs:
        asset = demo_asset(rel)
        if not asset:
            continue
        try:
            obs = diagnose_plant_file(eid, {"field_id": fid, "department_id": crop["id"], "observed_at": date, "author": author}, filename=asset.name, content=asset.read_bytes())
            if review == "confirmed":
                review_observation(obs["id"], {"action": "confirm", "reviewer": author, "note": "Учебное подтверждение специалиста (синтетические данные)."})
            elif "сложный случай" in caption:
                review_observation(obs["id"], {"action": "defer", "reviewer": author, "note": "Сложный случай: требуется дополнительная проверка."})
        except Exception:  # noqa: BLE001
            pass

    # Corporate memory entries from experienced agronomist and specialists
    memory_specs = [
        ("observation", "field", "Переувлажнение на Северном клине после сильных дождей", "На этом участке после сильных дождей регулярно наблюдается переувлажнение. Проблема впервые зарегистрирована в 2022 году. Рекомендую проверять дренажную канаву перед посевом и планировать полевые работы с запасом по срокам.", "Агроном Николай Кузнецов (25 лет стажа, учебная запись)", "2022-07-14", ["переувлажнение", "дожди", "2022", "дренаж"], [{"entity_type": "field", "entity_id": field_ids["parcel-north"]}, {"entity_type": "parcel", "entity_id": parcel_ids["parcel-north"]}]),
        ("confirmed_fact", "field", "История севооборота Северного клина", "С 2020 по 2025 год на Северном клине чередовали зерновые и картофель; в 2026 году посеяна яровая пшеница. Документы обследований сохранены в архиве предприятия.", "Агроном Николай Кузнецов (25 лет стажа, учебная запись)", "2026-06-01", ["севооборот", "пшеница", "история"], [{"entity_type": "field", "entity_id": field_ids["parcel-north"]}, {"entity_type": "parcel", "entity_id": parcel_ids["parcel-north"]}]),
        ("recommendation", "equipment", "Повторные неисправности техники одной модели", "У оборудования этой модели ранее возникали повторные неисправности привода. Последнее обслуживание проведено в октябре; перед интенсивной работой проверять вибрацию и натяжение приводного ремня.", "Инженер Сергей Смирнов (учебная запись)", "2026-10-18", ["техника", "вибрация", "обслуживание"], [{"entity_type": "equipment", "entity_id": "eqp-tractor"}]),
        ("decision", "field", "Решение о контрольной съёмке томатов", "После обнаружения бактериальной пятнистости на огородном участке принято решение провести контрольную съёмку через 10 дней и при подтверждении ограничить полив по листу.", "Учебный агроном (демо)", "2026-06-19", ["томаты", "пятнистость", "съёмка"], [{"entity_type": "field", "entity_id": field_ids["parcel-garden"]}]),
        ("assumption", "field", "Предположение о дефиците питания на Южном склоне", "Пожелтение нижних листьев картофеля может быть связано с дефицитом азота или переувлажнением. Требуется подтверждение анализом почвы и осмотром корней.", "Учебный агроном (демо)", "2026-06-14", ["картофель", "предположение", "питание"], [{"entity_type": "field", "entity_id": field_ids["parcel-south"]}]),
        ("confirmed_fact", "land", "Учебные сведения об участке под освоение", "Участок «Заливной луг» не обрабатывался около 6 лет; одно учебное измерение pH 5,4. Полный агрохимический анализ отсутствует и не заменяется предположениями.", "Учебный агроном (демо)", "2026-11-20", ["освоение", "почва", "pH"], [{"entity_type": "parcel", "entity_id": parcel_ids["candidate"]}]),
        ("observation", "livestock", "Наблюдение по кормлению на молочной ферме", "При переходе на новый рацион в учебном примере отмечено небольшое снижение надоя в первые два дня; требуется наблюдение и сверка с журналом кормления. Это учебная запись, не ветеринарная рекомендация.", "Учебный зоотехник (демо)", "2026-11-25", ["кормление", "надой", "наблюдение"], [{"entity_type": "department", "entity_id": livestock["id"]}]),
        ("observation", "poultry", "Наблюдение по микроклимату птичника", "В птичнике №1 при повышении влажности выше 75% рекомендуется проверить вентиляцию. Запись основана на учебных агрегированных показателях.", "Учебный птицевод (демо)", "2026-11-28", ["птичник", "влажность", "вентиляция"], [{"entity_type": "department", "entity_id": poultry["id"]}, {"entity_type": "equipment", "entity_id": "eqp-poultry"}]),
        ("recommendation", "field", "Проверка очага пожелтения на Северном клине", "В северо-западной части поля рекомендуется повторный осмотр через 10–14 дней и контрольная съёмка растительности.", "Учебный агроном (демо)", "2026-06-18", ["пшеница", "пожелтение", "осмотр"], [{"entity_type": "field", "entity_id": field_ids["parcel-north"]}]),
    ]
    memory_ids = []
    for kind, category, title, body, author, date, tags, links in memory_specs:
        created = create_memory(eid, {"kind": kind, "category": category, "title": title, "body": body, "author": author, "observed_at": date, "tags": tags, "linked": links, "source": "demo-seed"}, actor=author)
        memory_ids.append(created["id"])
        if category == "field" and "Северном" in title and doc_ids:
            update_memory(created["id"], {"source_document_id": doc_ids[0]}, actor=author)

    # Attach candidate parcel documents/memory
    if doc_ids:
        link_document(doc_ids[2], [{"entity_type": "parcel", "entity_id": parcel_ids["candidate"]}])
    # Add a land observation/asset links for candidate via platform documents? assets_json already stored.
    # Seed 1C stand with sample outbound data for exchange preview.
    from kardon.core import platform_integrations as integ

    integ.seed_1c_stand(eid)
    return {
        "enterprise_id": eid,
        "department_ids": {"crop": crop["id"], "livestock": livestock["id"], "poultry": poultry["id"], "tech": tech["id"]},
        "field_ids": field_ids,
        "parcel_ids": parcel_ids,
        "candidate_parcel_id": parcel_ids["candidate"],
        "equipment_ids": [spec[0] for spec in equipment_specs],
        "memory_ids": memory_ids,
        "document_ids": doc_ids,
        "ocr_available": ocr_ok,
        "synthetic": True,
    }
