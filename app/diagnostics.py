"""Диагностика, резервное копирование и восстановление локальных данных.

Модуль не зависит от FastAPI: его можно вызывать из веб-сервера, CLI и MCP.
Все значения берутся из реального состояния машины и базы; отсутствующие
компоненты помечаются как недоступные, а не подменяются фиктивными данными.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

STARTED_AT = time.time()
_GPU_CACHE: tuple[float, dict] | None = None
GPU_TTL = 30.0
LOG_TAIL_LINES = 400


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _gb(value: int | float) -> float:
    return round(float(value) / (1024 ** 3), 2)


def _mb(value: int | float) -> float:
    return round(float(value) / (1024 ** 2), 1)


def _psutil():
    try:  # psutil входит в desktop-сборку, но модуль остаётся необязательным.
        import psutil

        return psutil
    except Exception:  # noqa: BLE001
        return None


def _cpu_info() -> dict:
    psutil = _psutil()
    info: dict = {
        "count": os.cpu_count(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
    }
    if psutil is not None:
        try:
            info["load_1"] = round(os.getloadavg()[0], 2) if hasattr(os, "getloadavg") else None
            info["percent"] = psutil.cpu_percent(interval=0.0)
            memory = psutil.virtual_memory()
            info["memory_total_mb"] = _mb(memory.total)
            info["memory_available_mb"] = _mb(memory.available)
            info["memory_percent"] = round(memory.percent, 1)
        except Exception:  # noqa: BLE001
            pass
    return info


def _gpu_info() -> dict:
    global _GPU_CACHE
    now = time.time()
    if _GPU_CACHE and now - _GPU_CACHE[0] < GPU_TTL:
        return _GPU_CACHE[1]
    result: dict = {"available": False, "devices": [], "source": "none"}
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        devices = []
        for line in completed.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) >= 4:
                devices.append(
                    {
                        "name": parts[0],
                        "memory_total_mb": float(parts[1]),
                        "memory_used_mb": float(parts[2]),
                        "driver": parts[3],
                    }
                )
        if devices:
            result = {"available": True, "devices": devices, "source": "nvidia-smi"}
    except Exception:  # noqa: BLE001
        pass
    _GPU_CACHE = (now, result)
    return result


def _disk_info(path: Path) -> dict:
    try:
        usage = shutil.disk_usage(path)
        return {
            "path": str(path),
            "total_gb": _gb(usage.total),
            "free_gb": _gb(usage.free),
            "used_percent": round(usage.used / usage.total * 100, 1) if usage.total else 0,
            "low": usage.free < 2 * 1024 ** 3,
        }
    except OSError as exc:
        return {"path": str(path), "error": str(exc)}


def _db_info(db_path: Path, *, deep: bool = True) -> dict:
    if not db_path.exists():
        return {"path": str(db_path), "exists": False}
    info: dict = {
        "path": str(db_path),
        "exists": True,
        "size_mb": _mb(db_path.stat().st_size),
    }
    try:
        db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            integrity = db.execute("PRAGMA quick_check").fetchone() if deep else None
            info["quick_check"] = integrity[0] if integrity else "skipped"
            tables = {
                row[0]
                for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            info["tables"] = len(tables)
            for table, key in (("analyses", "analyses"), ("projects", "projects"), ("series_items", "items")):
                if table in tables:
                    info[key] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if "series_items" in tables:
                rows = db.execute(
                    "SELECT status, COUNT(*) FROM series_items GROUP BY status"
                ).fetchall()
                info["items_by_status"] = {row[0]: row[1] for row in rows}
            if "audit_log" in tables:
                info["audit_entries"] = db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        finally:
            db.close()
    except sqlite3.Error as exc:
        info["error"] = str(exc)
    return info


def _models_info(models_dir: Path) -> dict:
    required = [
        "pyro_rexnet1_0x.onnx",
        "vit_fire_smoke.onnx",
        "fire_smoke_retinanet.onnx",
        "yolos_tiny.onnx",
    ]
    present = [name for name in required if (models_dir / name).exists()]
    missing = [name for name in required if name not in present]
    total = 0
    for path in models_dir.rglob("*") if models_dir.exists() else []:
        if path.is_file() and path.suffix.lower() in (".onnx", ".json", ".tflite"):
            try:
                total += path.stat().st_size
            except OSError:
                pass
    return {
        "dir": str(models_dir),
        "present": present,
        "missing": missing,
        "bytes_mb": _mb(total),
        "objects_available": "yolos_tiny.onnx" in present,
        "degraded": "yolos_tiny.onnx" in missing,
    }


def _log_errors(log_path: Path, limit: int = 8) -> list[dict]:
    if not log_path.exists():
        return []
    try:
        with log_path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - 128 * 1024))
            text = handle.read().decode("utf-8", "replace")
    except OSError:
        return []
    lines = text.splitlines()[-LOG_TAIL_LINES:]
    found: list[dict] = []
    for index, line in enumerate(lines):
        lowered = line.lower()
        if "error" not in lowered and "traceback" not in lowered and "exception" not in lowered:
            continue
        tail = " ".join(lines[index : index + 3])[:400]
        found.append({"line": line.strip()[:400], "context": tail})
        if len(found) >= limit:
            break
    return found


def _backup_dir(data_dir: Path) -> Path:
    return data_dir / "backups"


def _list_backups(data_dir: Path, limit: int = 10) -> list[dict]:
    folder = _backup_dir(data_dir)
    if not folder.exists():
        return []
    items = []
    for path in sorted(folder.glob("kardon-*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
        try:
            items.append(
                {
                    "name": path.name,
                    "size_mb": _mb(path.stat().st_size),
                    "created_at": datetime.fromtimestamp(
                        path.stat().st_mtime, tz=timezone.utc
                    ).isoformat(timespec="seconds"),
                }
            )
        except OSError:
            continue
    return items


def _pending_recovery(db_path: Path) -> dict:
    if not db_path.exists():
        return {"jobs": [], "interrupted": 0}
    try:
        db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            jobs = [
                dict(row)
                for row in db.execute(
                    "SELECT id, series_id, mode, status, total, done, failed, message "
                    "FROM import_jobs WHERE status IN ('running','paused') ORDER BY updated_at DESC LIMIT 10"
                ).fetchall()
            ]
            interrupted = db.execute(
                "SELECT COUNT(*) FROM series_items WHERE status = 'processing'"
            ).fetchone()[0]
        finally:
            db.close()
        return {"jobs": jobs, "interrupted": interrupted}
    except sqlite3.Error:
        return {"jobs": [], "interrupted": 0}


def snapshot(
    *,
    version: str,
    data_dir: Path,
    models_dir: Path,
    db_path: Path,
    started_at: float | None = None,
    deep: bool = True,
) -> dict:
    """Собрать реальный снимок состояния приложения и машины."""
    data_dir = Path(data_dir)
    models_dir = Path(models_dir)
    db_path = Path(db_path)
    log_path = data_dir / "desktop-server.log"
    uptime = round(time.time() - (started_at or STARTED_AT))
    return {
        "app": {
            "name": "KARDON",
            "version": version,
            "uptime_s": uptime,
            "pid": os.getpid(),
            "data_dir": str(data_dir),
        },
        "system": _cpu_info(),
        "gpu": _gpu_info(),
        "disk": _disk_info(data_dir),
        "database": _db_info(db_path, deep=deep),
        "models": _models_info(models_dir),
        "recovery": _pending_recovery(db_path),
        "recent_errors": _log_errors(log_path),
        "backups": _list_backups(data_dir),
        "checked_at": _now(),
    }


_SECRET = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[_-]?key)(\s*[:=]\s*)[^\s,;\"']+"
)
_AUTH_LINE = re.compile(r"(?i)\bauthorization\s*:\s*.*")
_BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+")


def sanitize_log(text: str, limit: int = 200) -> str:
    """Оставить хвост журнала, замаскировав секреты и токены."""
    lines = (text or "").splitlines()[-limit:]
    clean_lines = []
    for line in lines:
        line = _AUTH_LINE.sub("Authorization: ***", line)
        line = _SECRET.sub(r"\1\2***", line)
        line = _BEARER.sub(r"\1 ***", line)
        clean_lines.append(line)
    return "\n".join(clean_lines)[-96 * 1024 :]


def support_bundle(
    *,
    version: str,
    data_dir: Path,
    models_dir: Path,
    db_path: Path,
) -> dict:
    """Собрать диагностический пакет без документов, базы и секретов."""
    data_dir = Path(data_dir)
    folder = data_dir / "support"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = folder / f"kardon-support-{stamp}.zip"
    snapshot_data = snapshot(
        version=version,
        data_dir=data_dir,
        models_dir=models_dir,
        db_path=db_path,
        deep=True,
    )
    environment = "\n".join(
        [
            f"KARDON {version}",
            f"platform: {platform.platform()}",
            f"machine: {platform.machine()}",
            f"python: {sys.version.split()[0]}",
            f"executable: {sys.executable}",
            f"cwd: {os.getcwd()}",
            f"data_dir: {data_dir}",
            f"models_dir: {models_dir}",
            "",
            "Переменные KARDON (значения токенов не включаются):",
            *[
                f"{key}=***" if any(word in key.lower() for word in ("token", "secret", "key", "password")) else f"{key}={value}"
                for key, value in sorted(os.environ.items())
                if key.startswith("KARDON_")
            ],
        ]
    )
    log_path = data_dir / "desktop-server.log"
    log_text = ""
    if log_path.exists():
        try:
            with log_path.open("r", encoding="utf-8", errors="replace") as stream:
                log_text = sanitize_log(stream.read())
        except OSError:
            log_text = "Журнал недоступен."
    readme = (
        "Диагностический пакет KARDON.\n"
        "Внутри: снимок состояния, окружение и хвост журнала.\n"
        "Не включены: база результатов, изображения, отчёты, токены и пароли.\n"
        "Пакет можно передать в поддержку вместе с описанием проблемы.\n"
    )
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("README.txt", readme)
        archive.writestr("diagnostics.json", json.dumps(snapshot_data, ensure_ascii=False, indent=2))
        archive.writestr("environment.txt", environment)
        archive.writestr("server-log.txt", log_text)
    return {
        "path": str(target),
        "name": target.name,
        "bytes": target.stat().st_size,
        "size_mb": _mb(target.stat().st_size),
        "created_at": _now(),
    }


def list_support_bundles(data_dir: Path, limit: int = 10) -> list[dict]:
    folder = Path(data_dir) / "support"
    if not folder.exists():
        return []
    items = []
    for path in sorted(folder.glob("kardon-support-*.zip"), key=lambda item: item.stat().st_mtime, reverse=True)[:limit]:
        items.append(
            {
                "name": path.name,
                "size_mb": _mb(path.stat().st_size),
                "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
            }
        )
    return items


def backup(
    *,
    data_dir: Path,
    db_path: Path,
    note: str = "",
    include_reports: bool = True,
) -> dict:
    """Создать согласованный ZIP-бэкап базы и отчётов.

    SQLite копируется через официальный online backup API, поэтому бэкап
    остаётся корректным даже при работающем импорте.
    """
    data_dir = Path(data_dir)
    db_path = Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"База не найдена: {db_path}")
    folder = _backup_dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = folder / f"kardon-{stamp}.zip"
    temp_db = folder / f".kardon-{stamp}.db"
    source = sqlite3.connect(db_path)
    try:
        destination = sqlite3.connect(temp_db)
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()

    reports = data_dir / "reports"
    manifest = {
        "app": "KARDON",
        "created_at": _now(),
        "note": note,
        "db_bytes": temp_db.stat().st_size,
        "reports": include_reports and reports.exists(),
        "format": 1,
    }
    try:
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.write(temp_db, "results.db")
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            if include_reports and reports.exists():
                for path in reports.rglob("*"):
                    if path.is_file() and path.stat().st_size < 64 * 1024 * 1024:
                        archive.write(path, f"reports/{path.relative_to(reports).as_posix()}")
    finally:
        temp_db.unlink(missing_ok=True)

    return {
        "path": str(target),
        "name": target.name,
        "bytes": target.stat().st_size,
        "size_mb": _mb(target.stat().st_size),
        "created_at": manifest["created_at"],
        "note": note,
    }


def _safe_member(name: str) -> bool:
    parts = Path(name).parts
    return not any(part in ("..", "") for part in parts) and not Path(name).is_absolute()


def restore(*, archive_path: Path, data_dir: Path, db_path: Path) -> dict:
    """Восстановить базу из бэкапа, сохранив текущую копию."""
    archive_path = Path(archive_path)
    data_dir = Path(data_dir)
    db_path = Path(db_path)
    if not archive_path.exists():
        raise FileNotFoundError(f"Бэкап не найден: {archive_path}")
    folder = _backup_dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if "results.db" not in names:
            raise ValueError("В архиве нет results.db")
        for name in names:
            if not _safe_member(name):
                raise ValueError(f"Небезопасный путь в архиве: {name}")
        temp_db = folder / f".restore-{stamp}.db"
        with archive.open("results.db") as source, temp_db.open("wb") as target:
            shutil.copyfileobj(source, target)

    try:
        check = sqlite3.connect(f"file:{temp_db}?mode=ro", uri=True)
        try:
            state = check.execute("PRAGMA quick_check").fetchone()
        finally:
            check.close()
        if not state or state[0] != "ok":
            raise ValueError("Бэкап базы повреждён")
        previous = None
        if db_path.exists():
            previous = folder / f"pre-restore-{stamp}.db"
            shutil.copy2(db_path, previous)
            for suffix in ("-wal", "-shm"):
                Path(str(db_path) + suffix).unlink(missing_ok=True)
        shutil.copy2(temp_db, db_path)
    finally:
        temp_db.unlink(missing_ok=True)

    return {
        "restored": True,
        "archive": archive_path.name,
        "previous": str(previous) if previous else None,
        "restored_at": _now(),
        "note": "Перезапустите приложение, чтобы открыть восстановленную базу.",
    }
