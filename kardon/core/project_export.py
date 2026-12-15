"""Portable project archives: export one field/project with checksums, import safely.

The archive is a ZIP with:
- ``manifest.json``: schema, app version, timestamps, project id, file checksums;
- ``data.json``: rows of the project in existing SQLite tables;
- ``files/...``: referenced images and masks inside the KARDON data directory.

Import is additive and never overwrites existing rows or files: collisions are
skipped and reported. Archive members are validated before extraction.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kardon.core import storage
from kardon.core.storage import connect

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "kardon.project-export/1"
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
MAX_ROWS = 200_000
TABLE_ORDER = (
    "projects",
    "series",
    "series_items",
    "analyses",
    "detections",
    "finding_reviews",
    "review_history",
    "agro_fields",
    "agro_observations",
    "agro_review_history",
    "field_tasks",
    "review_notes",
    "biolab_studies",
    "biolab_groups",
    "biolab_observations",
)
# Tables whose integer primary key is generated locally on import.
AUTOINCREMENT_TABLES = {"detections", "review_history", "agro_review_history"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _app_version() -> str:
    try:
        from kardon.version import __version__

        return __version__
    except Exception:  # noqa: BLE001
        return ""


def _table_exists(db, table: str) -> bool:
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone() is not None


def _columns(db, table: str) -> list[str]:
    return [str(row["name"]) for row in db.execute(f"PRAGMA table_info({table})").fetchall()]


def _pk_columns(db, table: str) -> list[str]:
    rows = db.execute(f"PRAGMA table_info({table})").fetchall()
    return [str(row["name"]) for row in sorted((r for r in rows if r["pk"]), key=lambda r: r["pk"])]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_member(name: str) -> bool:
    parts = Path(name).parts
    return bool(name) and not any(part in ("..", "") for part in parts) and not Path(name).is_absolute()


def _collect_paths(value: Any, found: set[str]) -> None:
    if isinstance(value, str):
        if len(value) < 1024 and ("\\" in value or "/" in value):
            found.add(value)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_paths(item, found)
    elif isinstance(value, list):
        for item in value:
            _collect_paths(item, found)


def _export_rows(db, project_id: str, include_biolab: bool) -> tuple[dict[str, list[dict[str, Any]]], str]:
    tables: dict[str, list[dict[str, Any]]] = {name: [] for name in TABLE_ORDER}
    project = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if project is None:
        raise LookupError("Проект не найден.")
    tables["projects"] = [dict(project)]
    series_ids: list[str] = []
    if _table_exists(db, "series"):
        rows = db.execute("SELECT * FROM series WHERE project_id = ?", (project_id,)).fetchall()
        tables["series"] = [dict(row) for row in rows]
        series_ids = [str(row["id"]) for row in rows]
    analysis_ids: list[str] = []
    if series_ids and _table_exists(db, "series_items"):
        placeholders = ",".join("?" for _ in series_ids)
        items = db.execute(
            f"SELECT * FROM series_items WHERE series_id IN ({placeholders})", series_ids
        ).fetchall()
        tables["series_items"] = [dict(row) for row in items]
        analysis_ids = sorted({str(row["analysis_id"]) for row in items if row["analysis_id"]})
    if analysis_ids and _table_exists(db, "analyses"):
        placeholders = ",".join("?" for _ in analysis_ids)
        tables["analyses"] = [
            dict(row)
            for row in db.execute(
                f"SELECT * FROM analyses WHERE id IN ({placeholders})", analysis_ids
            ).fetchall()
        ]
        for child, key in (("detections", "analysis_id"), ("finding_reviews", "analysis_id"), ("review_history", "analysis_id")):
            if _table_exists(db, child):
                tables[child] = [
                    dict(row)
                    for row in db.execute(
                        f"SELECT * FROM {child} WHERE {key} IN ({placeholders})", analysis_ids
                    ).fetchall()
                ]
                if child == "detections":
                    for row in tables[child]:
                        row.pop("id", None)
    field_ids: list[str] = []
    if _table_exists(db, "agro_fields"):
        fields = db.execute("SELECT * FROM agro_fields WHERE project_id = ?", (project_id,)).fetchall()
        tables["agro_fields"] = [dict(row) for row in fields]
        field_ids = [str(row["field_id"]) for row in fields]
    observation_ids: list[str] = []
    if field_ids and _table_exists(db, "agro_observations"):
        placeholders = ",".join("?" for _ in field_ids)
        observations = db.execute(
            f"SELECT * FROM agro_observations WHERE field_id IN ({placeholders})", field_ids
        ).fetchall()
        tables["agro_observations"] = [dict(row) for row in observations]
        observation_ids = [str(row["id"]) for row in observations]
        if observation_ids and _table_exists(db, "agro_review_history"):
            obs_placeholders = ",".join("?" for _ in observation_ids)
            tables["agro_review_history"] = [
                dict(row)
                for row in db.execute(
                    f"SELECT * FROM agro_review_history WHERE observation_id IN ({obs_placeholders})",
                    observation_ids,
                ).fetchall()
            ]
            for row in tables["agro_review_history"]:
                row.pop("id", None)
    if _table_exists(db, "field_tasks"):
        mine = db.execute(
            "SELECT * FROM field_tasks WHERE project_id = ? OR field_id IN ("
            + ",".join("?" for _ in field_ids or [""])
            + ")",
            [project_id, *(field_ids or [""])],
        ).fetchall()
        tables["field_tasks"] = [dict(row) for row in mine]
    if observation_ids and _table_exists(db, "review_notes"):
        notes = db.execute("SELECT * FROM review_notes").fetchall()
        tables["review_notes"] = [
            dict(row)
            for row in notes
            if str(row["source_id"]) in observation_ids or str(row["source_id"]) in analysis_ids
        ]
    if include_biolab:
        for table in ("biolab_studies", "biolab_groups", "biolab_observations"):
            if _table_exists(db, table):
                tables[table] = [dict(row) for row in db.execute(f"SELECT * FROM {table}").fetchall()]
    return tables, str(project["name"])


def _collect_file_paths(tables: dict[str, list[dict[str, Any]]]) -> set[str]:
    paths: set[str] = set()
    for row in tables.get("series_items", []):
        if row.get("source_path"):
            paths.add(str(row["source_path"]))
    for row in tables.get("agro_observations", []):
        if row.get("image_path"):
            paths.add(str(row["image_path"]))
    for row in tables.get("biolab_observations", []):
        if row.get("image_path"):
            paths.add(str(row["image_path"]))
    for row in tables.get("analyses", []):
        if row.get("annotation_path"):
            paths.add(str(row["annotation_path"]))
        try:
            payload = json.loads(row.get("payload_json") or "{}")
            _collect_paths(payload, paths)
        except ValueError:
            pass
        paths.add(str(Path(str(storage.DEFAULT_DB)).parent / "thumbs" / f"{row['id']}.webp"))
        paths.add(str(_data_dir() / "thumbs" / f"{row['id']}.webp"))
    return paths


def export_project(project_id: str, *, include_biolab: bool = True) -> tuple[bytes, dict[str, Any]]:
    db = connect()
    try:
        tables, project_name = _export_rows(db, project_id, include_biolab)
    finally:
        db.close()
    data_dir = _data_dir().resolve()
    files: list[dict[str, Any]] = []
    file_payloads: list[tuple[str, bytes]] = []
    warnings: list[str] = []
    seen_members: set[str] = set()
    for raw_path in sorted(_collect_file_paths(tables)):
        candidates = [Path(raw_path)]
        raw_posix = raw_path.replace("\\", "/")
        if not Path(raw_path).is_absolute():
            if raw_posix.startswith("data/"):
                candidates.append(data_dir / raw_posix.removeprefix("data/"))
            candidates.append(data_dir / raw_path)
        path = next((candidate for candidate in candidates if candidate.is_file()), None)
        if path is None:
            continue
        resolved = path.resolve()
        try:
            relative = resolved.relative_to(data_dir)
        except ValueError:
            warnings.append(f"Файл вне каталога данных не включён: {path.name}")
            continue
        member = "files/" + relative.as_posix()
        if member in seen_members:
            continue
        seen_members.add(member)
        payload = resolved.read_bytes()
        digest = _sha256(payload)
        files.append(
            {
                "member": member,
                "original_path": raw_path,
                "relative": relative.as_posix(),
                "sha256": digest,
                "bytes": len(payload),
            }
        )
        file_payloads.append((member, payload))

    settings: dict[str, Any] = {}
    db = connect()
    try:
        if _table_exists(db, "settings"):
            row = db.execute(
                "SELECT value FROM settings WHERE key = ?", ("economics.assumptions.v1",)
            ).fetchone()
            if row:
                try:
                    store = json.loads(row["value"])
                    exported_fields = {str(f["field_id"]) for f in tables.get("agro_fields", [])}
                    fields = {
                        key: value
                        for key, value in (store.get("fields") or {}).items()
                        if key in exported_fields
                    }
                    settings["economics.assumptions.v1"] = {"global": {}, "fields": fields}
                except ValueError:
                    pass
    finally:
        db.close()

    manifest = {
        "schema": SCHEMA,
        "app": "KARDON",
        "app_version": _app_version(),
        "created_at": _now(),
        "project_id": project_id,
        "project_name": project_name,
        "include_biolab": include_biolab,
        "counts": {table: len(rows) for table, rows in tables.items()},
        "files": files,
        "warnings": warnings,
        "format_notes": "Import is additive: existing rows and files are never overwritten.",
    }
    data = {"schema": SCHEMA, "tables": tables, "settings": settings}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("data.json", json.dumps(data, ensure_ascii=False))
        for member, payload in file_payloads:
            archive.writestr(member, payload)
    summary = {
        "project_id": project_id,
        "project_name": project_name,
        "bytes": len(buffer.getvalue()),
        "counts": manifest["counts"],
        "files": len(files),
        "warnings": warnings,
        "created_at": manifest["created_at"],
    }
    return buffer.getvalue(), summary


def _new_file_target(data_dir: Path, relative: str, digest: str) -> Path:
    candidate = (data_dir / Path(relative)).resolve()
    if data_dir not in candidate.parents and candidate != data_dir:
        candidate = data_dir / "imported" / Path(relative).name
    if candidate.exists():
        if _sha256(candidate.read_bytes()) == digest:
            return candidate
        candidate = candidate.with_name(f"{candidate.stem}-{digest[:8]}{candidate.suffix}")
    candidate.parent.mkdir(parents=True, exist_ok=True)
    return candidate


def import_project(archive_bytes: bytes) -> dict[str, Any]:
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("Архив больше 256 МБ.")
    data_dir = _data_dir().resolve()
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as error:
        raise ValueError("Файл не является ZIP-архивом KARDON.") from error
    with archive:
        names = archive.namelist()
        if len(names) > 5000:
            raise ValueError("Слишком много файлов в архиве.")
        for name in names:
            if not _safe_member(name):
                raise ValueError(f"Небезопасный путь в архиве: {name}")
        if "manifest.json" not in names or "data.json" not in names:
            raise ValueError("В архиве нет manifest.json или data.json.")
        try:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            data = json.loads(archive.read("data.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("Повреждённые метаданные архива.") from error
        if not str(manifest.get("schema") or "").startswith("kardon.project-export/1"):
            raise ValueError("Неподдерживаемая версия формата архива.")
        if data.get("schema") != manifest.get("schema"):
            raise ValueError("Версии формата manifest и data не совпадают.")
        files_manifest = manifest.get("files") or []
        file_entries: list[tuple[dict[str, Any], bytes]] = []
        for entry in files_manifest:
            member = str(entry.get("member") or "")
            if member not in names or not member.startswith("files/"):
                raise ValueError(f"Файл из манифеста отсутствует в архиве: {member}")
            payload = archive.read(member)
            if len(payload) != int(entry.get("bytes", -1)) or _sha256(payload) != entry.get("sha256"):
                raise ValueError(f"Контрольная сумма не совпала: {Path(member).name}")
            file_entries.append((entry, payload))

    path_map: dict[str, str] = {}
    files_restored = 0
    files_skipped = 0
    for entry, payload in file_entries:
        relative = str(entry.get("relative") or "")
        if not relative or not _safe_member(relative):
            raise ValueError("Некорректный относительный путь файла в манифесте.")
        digest = str(entry["sha256"])
        target = _new_file_target(data_dir, relative, digest)
        if target.exists() and _sha256(target.read_bytes()) == digest:
            files_skipped += 1
        else:
            target.write_bytes(payload)
            files_restored += 1
        original = str(entry.get("original_path") or "")
        path_map[original] = str(target)
        path_map[original.replace("\\", "/")] = str(target)
        path_map[original.replace("/", "\\")] = str(target)

    def remap(value: Any) -> Any:
        if isinstance(value, str):
            if value in path_map:
                return path_map[value]
            for old, new in path_map.items():
                if old and old in value:
                    value = value.replace(old, new)
            return value
        if isinstance(value, list):
            return [remap(item) for item in value]
        if isinstance(value, dict):
            return {key: remap(item) for key, item in value.items()}
        return value

    tables = data.get("tables") or {}
    if not isinstance(tables, dict):
        raise ValueError("Повреждённая структура data.json.")
    total_rows = sum(len(rows) for rows in tables.values() if isinstance(rows, list))
    if total_rows > MAX_ROWS:
        raise ValueError("Слишком много записей в архиве.")
    inserted: dict[str, int] = {}
    skipped: dict[str, int] = {}
    errors: list[str] = []
    skipped_parent_ids: dict[str, set[str]] = {
        "analyses": set(),
        "agro_observations": set(),
    }
    db = connect()
    try:
        for table in TABLE_ORDER:
            rows = tables.get(table) or []
            if not isinstance(rows, list) or not rows:
                continue
            if not _table_exists(db, table):
                errors.append(f"Таблица {table} отсутствует в текущей базе")
                continue
            columns = _columns(db, table)
            pk = _pk_columns(db, table)
            table_inserted = 0
            table_skipped = 0
            for raw_row in rows:
                if not isinstance(raw_row, dict):
                    continue
                row = remap({key: raw_row[key] for key in raw_row if key in columns})
                if table == "detections" and row.get("analysis_id") in skipped_parent_ids["analyses"]:
                    table_skipped += 1
                    continue
                if table in ("finding_reviews", "review_history") and row.get("analysis_id") in skipped_parent_ids["analyses"]:
                    table_skipped += 1
                    continue
                if table == "agro_review_history" and row.get("observation_id") in skipped_parent_ids["agro_observations"]:
                    table_skipped += 1
                    continue
                if table in AUTOINCREMENT_TABLES and "id" in columns and "id" not in row:
                    pass
                if pk:
                    where = " AND ".join(f"{column} = ?" for column in pk)
                    values = [row.get(column) for column in pk]
                    exists = db.execute(
                        f"SELECT 1 FROM {table} WHERE {where}", values
                    ).fetchone() is not None
                    if exists:
                        table_skipped += 1
                        if table == "analyses" and row.get("id"):
                            skipped_parent_ids["analyses"].add(str(row["id"]))
                        if table == "agro_observations" and row.get("id"):
                            skipped_parent_ids["agro_observations"].add(str(row["id"]))
                        continue
                names = [name for name in row if not (table in AUTOINCREMENT_TABLES and name == "id")]
                placeholders = ",".join("?" for _ in names)
                try:
                    db.execute(
                        f"INSERT INTO {table} ({','.join(names)}) VALUES ({placeholders})",
                        [row[name] for name in names],
                    )
                    table_inserted += 1
                except Exception as error:  # noqa: BLE001 - report and continue with other rows
                    errors.append(f"{table}: {error.__class__.__name__}: {error}")
                    table_skipped += 1
            inserted[table] = table_inserted
            skipped[table] = table_skipped

        settings = data.get("settings") or {}
        economics_store = settings.get("economics.assumptions.v1") if isinstance(settings, dict) else None
        if isinstance(economics_store, dict) and _table_exists(db, "settings"):
            row = db.execute(
                "SELECT value FROM settings WHERE key = ?", ("economics.assumptions.v1",)
            ).fetchone()
            try:
                current = json.loads(row["value"]) if row else {"global": {}, "fields": {}}
            except ValueError:
                current = {"global": {}, "fields": {}}
            current.setdefault("global", {})
            current.setdefault("fields", {})
            for key, value in current["global"].items():
                economics_store.get("global", {}).setdefault(key, value)
            for field_id, value in (economics_store.get("fields") or {}).items():
                current["fields"].setdefault(field_id, value)
            db.execute(
                "INSERT INTO settings(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("economics.assumptions.v1", json.dumps(current, ensure_ascii=False)),
            )
        if inserted.get("agro_observations") and _table_exists(db, "agro_observations_fts"):
            db.execute(
                "INSERT INTO agro_observations_fts (observation_id, crop, disease, sector_id, model) "
                "SELECT id, crop, disease, sector_id, model FROM agro_observations "
                "WHERE id NOT IN (SELECT observation_id FROM agro_observations_fts)"
            )
        db.commit()
    finally:
        db.close()
    return {
        "ok": True,
        "schema": SCHEMA,
        "project_id": manifest.get("project_id"),
        "project_name": manifest.get("project_name"),
        "archive_created_at": manifest.get("created_at"),
        "inserted": inserted,
        "skipped": skipped,
        "files_restored": files_restored,
        "files_skipped": files_skipped,
        "errors": errors[:20],
        "note": "Существующие записи и файлы не перезаписываются: совпадения пропущены.",
    }
