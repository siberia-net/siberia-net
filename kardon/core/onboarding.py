"""Состояние первого запуска: пройден или отложен ли мастер настройки моделей.

Full-сборка KARDON поставляется с готовым комплектом моделей, поэтому первый
запуск не требует скачивания: достаточно проверить оборудование, целостность
комплекта, базу данных и каталоги и показать простой экран «KARDON готов к работе».
Мастер загрузки остаётся для сборочного/исходного режима, где моделей нет.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from kardon.core import model_pack

ROOT = Path(__file__).resolve().parents[2]


def _data_dir(data_dir: str | Path | None = None) -> Path:
    return Path(data_dir) if data_dir is not None else Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _state_path(data_dir: str | Path | None = None) -> Path:
    return _data_dir(data_dir) / "setup.json"


def read_state(data_dir: str | Path | None = None) -> dict:
    try:
        payload = json.loads(_state_path(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return {
        "completed": bool(payload.get("completed")),
        "skipped": bool(payload.get("skipped")),
        "completed_at": str(payload.get("completed_at") or ""),
    }


def write_state(data_dir: str | Path | None = None, *, skipped: bool = False) -> dict:
    state = {
        "completed": True,
        "skipped": skipped,
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    path = _state_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)
    return state


def reset_state(data_dir: str | Path | None = None) -> None:
    _state_path(data_dir).unlink(missing_ok=True)


def _provider_summary() -> dict[str, Any]:
    try:
        from kardon.vision.runtime import describe_runtime

        runtime = describe_runtime()
    except Exception:  # noqa: BLE001 - детали окружения не должны ломать первый запуск
        runtime = {"onnx_providers": ["CPUExecutionProvider"], "onnx_available": [], "gpu": False}
    available = list(runtime.get("onnx_available") or [])
    if "CUDAExecutionProvider" in available:
        key, label = "cuda", "GPU · CUDA"
    elif "DmlExecutionProvider" in available:
        key, label = "directml", "GPU · DirectML"
    else:
        key, label = "cpu", "CPU"
    return {
        "onnxruntime": "CPUExecutionProvider" in available,
        "providers": available,
        "provider": key,
        "provider_label": label,
        "gpu_acceleration_available": bool(runtime.get("gpu") or key != "cpu"),
    }


def _database_check(data_dir: Path) -> dict[str, Any]:
    try:
        from kardon.core import storage

        db = storage.connect()
        try:
            db.execute("SELECT 1").fetchone()
        finally:
            db.close()
        return {"ok": True, "detail": str(storage.DEFAULT_DB)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)[:160]}


def bundle_readiness(
    data_dir: str | Path | None = None,
    models_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Проверить всё, что нужно для работы Full-сборки без ручной настройки."""
    data_root = _data_dir(data_dir)
    directories = [data_root, data_root / "uploads", data_root / "reports", data_root / "thumbs", data_root / "cache"]
    dirs_ok = True
    for folder in directories:
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            dirs_ok = False
    pack = model_pack.verify_pack(models_dir)
    runtime = _provider_summary()
    database = _database_check(data_root)
    native = ROOT / "native" / "bin" / "kardon_metrics.dll"
    native_ok = native.is_file()
    try:
        from kardon.core import model_registry

        hardware = model_registry.hardware()
    except Exception:  # noqa: BLE001
        hardware = {"ram_mb": 0, "gpu": None}

    ready = bool(pack["ok"] and runtime["onnxruntime"] and database["ok"] and dirs_ok)
    checks = [
        {
            "id": "models",
            "label": "Локальные модели",
            "ok": bool(pack["ok"]),
            "detail": (
                f"{len(pack.get('components') or [])} компонентов, "
                f"{round(int(pack.get('verified_bytes') or 0) / (1024 * 1024))} МБ"
                if pack["ok"]
                else pack.get("reason") or "комплект неполный"
            ),
            "required": True,
        },
        {
            "id": "runtime",
            "label": "Среда анализа OnnxRuntime",
            "ok": bool(runtime["onnxruntime"]),
            "detail": runtime["provider_label"],
            "required": True,
        },
        {
            "id": "database",
            "label": "Локальная база данных",
            "ok": bool(database["ok"]),
            "detail": "готова" if database["ok"] else database["detail"],
            "required": True,
        },
        {
            "id": "storage",
            "label": "Каталоги данных",
            "ok": bool(dirs_ok),
            "detail": "созданы" if dirs_ok else "нет доступа на запись",
            "required": True,
        },
        {
            "id": "native",
            "label": "Нативное ядро обработки",
            "ok": native_ok,
            "detail": "kardon_metrics.dll" if native_ok else "резервный режим Pillow/NumPy",
            "required": False,
        },
    ]
    return {
        "ready": ready,
        "mode": "ready" if ready else "wizard",
        "pack": {
            "ok": bool(pack["ok"]),
            "reason": pack.get("reason") or "",
            "manifest": pack.get("manifest"),
            "missing": pack.get("missing") or [],
            "mismatches": pack.get("mismatches") or [],
            "total_bytes": pack.get("total_bytes") or 0,
            "verified_bytes": pack.get("verified_bytes") or 0,
            "models_dir": pack.get("models_dir"),
        },
        "checks": checks,
        "system": {
            "ram_mb": hardware.get("ram_mb"),
            "gpu": hardware.get("gpu"),
            "provider": runtime["provider"],
            "provider_label": runtime["provider_label"],
            "provider_details": runtime["providers"],
        },
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
