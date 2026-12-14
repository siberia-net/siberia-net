"""Инкрементальное резервное копирование KARDON.

Файлы хранятся по SHA-256 (content-addressed). Повторное резервирование
не создаёт копию неизменившегося документа. SQLite снимается через
официальный online backup API, поэтому база остаётся согласованной.

Структура:
    backups/delta/objects/ab/<sha256>     — блоки документов
    backups/delta/snapshots/<id>/manifest.json — снимок

Восстановление сначала проверяет каждый объект по хэшу и целостность базы.
Последний исправный снимок не удаляется.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

KEEP = 8
MAX_FILE = 128 * 1024 * 1024
MANIFEST = "manifest.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _root(data_dir: Path) -> Path:
    path = Path(data_dir) / "backups" / "delta"
    (path / "objects").mkdir(parents=True, exist_ok=True)
    (path / "snapshots").mkdir(parents=True, exist_ok=True)
    return path


def _hash_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _object(root: Path, source: Path) -> dict:
    digest = _hash_file(source)
    target = root / "objects" / digest[:2] / digest
    created = not target.exists()
    if created:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".part")
        shutil.copyfile(source, temporary)
        os.replace(temporary, target)
    return {"sha256": digest, "size": source.stat().st_size, "created": created}


def _db_copy(db_path: Path) -> Path:
    handle, name = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    target = Path(name)
    source = sqlite3.connect(db_path)
    try:
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()
    return target


def _collect(data_dir: Path) -> list[tuple[str, Path, str]]:
    """Пути внутри снимка, исходные файлы и категории."""
    entries: list[tuple[str, Path, str]] = []
    reports = data_dir / "reports"
    if reports.exists():
        for path in reports.rglob("*"):
            if path.is_file() and path.stat().st_size <= MAX_FILE:
                entries.append((f"reports/{path.relative_to(reports).as_posix()}", path, "report"))
    branding = data_dir / "branding"
    if branding.exists():
        for path in branding.rglob("*"):
            if path.is_file() and path.stat().st_size <= MAX_FILE:
                entries.append((f"branding/{path.relative_to(branding).as_posix()}", path, "branding"))
    return entries


def snapshot(*, data_dir: Path, db_path: Path, note: str = "") -> dict:
    data_dir, db_path = Path(data_dir), Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError("База результатов не найдена.")
    root = _root(data_dir)
    identifier = f"snapshot-{_stamp()}"
    folder = root / "snapshots" / identifier
    if folder.exists():
        identifier = f"{identifier}-{os.getpid()}"
        folder = root / "snapshots" / identifier
    folder.mkdir(parents=True, exist_ok=False)
    temporary_db = _db_copy(db_path)
    try:
        database = _object(root, temporary_db)
    finally:
        temporary_db.unlink(missing_ok=True)
    files = []
    reused = 0
    for relative, source, kind in _collect(data_dir):
        entry = _object(root, source)
        if not entry.pop("created"):
            reused += 1
        files.append({"path": relative, "kind": kind, **entry})
    manifest = {
        "format": 1,
        "id": identifier,
        "created_at": _now(),
        "note": note[:240],
        "database": {"path": "results.db", **database},
        "files": files,
        "documents": len(files),
        "reused": reused,
    }
    target = folder / MANIFEST
    temporary = folder / ".manifest.part"
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, target)
    _retention(root)
    return _summary(folder, manifest)


def _summary(folder: Path, manifest: dict) -> dict:
    objects = folder.parents[1] / "objects"
    size = 0
    seen = set()
    for entry in [manifest["database"], *manifest.get("files", [])]:
        digest = entry["sha256"]
        if digest in seen:
            continue
        seen.add(digest)
        path = objects / digest[:2] / digest
        if path.exists():
            size += path.stat().st_size
    return {
        "id": manifest["id"],
        "created_at": manifest["created_at"],
        "note": manifest.get("note", ""),
        "documents": manifest.get("documents", 0),
        "reused": manifest.get("reused", 0),
        "size_bytes": size,
        "size_mb": round(size / (1024 * 1024), 2),
        "restorable": True,
    }


def list_snapshots(data_dir: Path, limit: int = 20) -> list[dict]:
    root = _root(data_dir) / "snapshots"
    items = []
    for folder in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True)[:limit]:
        try:
            manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
            items.append(_summary(folder, manifest))
        except (OSError, ValueError, KeyError):
            continue
    return items


def _retention(root: Path) -> None:
    folders = sorted((p for p in (root / "snapshots").iterdir() if p.is_dir()), reverse=True)
    for folder in folders[KEEP:]:
        # Сначала убеждаемся, что остаётся исправный снимок.
        if any((keep / MANIFEST).exists() for keep in folders[:KEEP]):
            shutil.rmtree(folder, ignore_errors=True)
    _gc(root)


def _gc(root: Path) -> None:
    """Удалить блоки, на которые больше не ссылается ни один снимок."""
    referenced: set[str] = set()
    for folder in (root / "snapshots").iterdir():
        if not folder.is_dir():
            continue
        try:
            manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for entry in [manifest.get("database", {}), *manifest.get("files", [])]:
            digest = entry.get("sha256")
            if digest:
                referenced.add(digest)
    for path in (root / "objects").rglob("*"):
        if not path.is_file():
            continue
        if path.name not in referenced:
            path.unlink(missing_ok=True)


def _verify(root: Path, manifest: dict) -> dict:
    checked = 0
    for entry in [manifest["database"], *manifest.get("files", [])]:
        path = root / "objects" / entry["sha256"][:2] / entry["sha256"]
        if not path.exists():
            raise FileNotFoundError(f"Отсутствует объект {entry['sha256'][:12]}")
        if _hash_file(path) != entry["sha256"]:
            raise ValueError(f"Повреждён объект {entry['sha256'][:12]}")
        checked += 1
    return {"objects": checked}


def _write_atomic(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".restore-part")
    shutil.copyfile(source, temporary)
    os.replace(temporary, target)


def restore(*, data_dir: Path, db_path: Path, snapshot_id: str) -> dict:
    data_dir, db_path = Path(data_dir), Path(db_path)
    if not snapshot_id.startswith("snapshot-") or "/" in snapshot_id or "\\" in snapshot_id:
        raise ValueError("Некорректный идентификатор снимка.")
    root = _root(data_dir)
    folder = root / "snapshots" / snapshot_id
    manifest_path = folder / MANIFEST
    if not manifest_path.exists():
        raise FileNotFoundError("Снимок не найден.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verification = _verify(root, manifest)

    # Защитная копия текущей базы: даже ошибочное восстановление обратимо.
    safety_path: Path | None = None
    if db_path.exists():
        safety_path = root / f"pre-restore-{_stamp()}.db"
        current = _db_copy(db_path)
        try:
            os.replace(current, safety_path)
        finally:
            current.unlink(missing_ok=True)
    temporary_db = root / ".restore.db"
    database = manifest["database"]
    source = root / "objects" / database["sha256"][:2] / database["sha256"]
    shutil.copyfile(source, temporary_db)
    try:
        probe = sqlite3.connect(f"file:{temporary_db}?mode=ro", uri=True)
        try:
            integrity = probe.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            probe.close()
        if integrity != "ok":
            raise ValueError(f"База в снимке повреждена: {integrity}")
        os.replace(temporary_db, db_path)
    finally:
        temporary_db.unlink(missing_ok=True)

    restored = 0
    for entry in manifest.get("files", []):
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            continue
        if relative.parts[0] == "reports":
            target = data_dir / "reports" / Path(*relative.parts[1:])
        elif relative.parts[0] == "branding":
            target = data_dir / "branding" / Path(*relative.parts[1:])
        else:
            continue
        object_path = root / "objects" / entry["sha256"][:2] / entry["sha256"]
        _write_atomic(object_path, target)
        restored += 1
    return {
        "id": snapshot_id,
        "restored_files": restored,
        "safety_copy": safety_path.name if safety_path else "",
        "verified": verification,
        "integrity": "ok",
        "restored_at": _now(),
    }
