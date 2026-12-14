"""Управление локальными моделями: загрузка по реестру, импорт, удаление.

Скачивание идёт только по адресам `weights_url` из models/registry.json,
поддерживает продолжение через Range и проверяет SHA-256 перед установкой.
Незавершённая загрузка остаётся в файле .part.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
import time
import urllib.request
from pathlib import Path

CHUNK = 1 << 18
_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_CANCEL: dict[str, threading.Event] = {}
_THREADS: dict[str, threading.Thread] = {}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _registry(models_dir: Path) -> list[dict]:
    path = models_dir / "registry.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [entry for entry in payload.get("models") or [] if isinstance(entry, dict)]


def _entry(models_dir: Path, model_id: str) -> dict:
    for entry in _registry(models_dir):
        if entry.get("model_id") == model_id:
            return entry
    raise KeyError(model_id)


def _target(models_dir: Path, entry: dict) -> Path:
    raw = str(entry.get("weights_file") or "").replace("\\", "/")
    parts = [part for part in raw.split("/") if part]
    if not raw or ".." in parts or ":" in raw:
        raise ValueError("Некорректный путь весов в реестре.")
    root = models_dir.resolve()
    candidate = (models_dir.parent / raw).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("Путь весов выходит за каталог моделей.")
    return candidate


def _snapshot(model_id: str) -> dict:
    with _LOCK:
        job = _JOBS.get(model_id)
        if job is None:
            return {"model_id": model_id, "state": "idle", "downloaded": 0, "total": 0, "percent": 0, "message": ""}
        return dict(job)


def _set(key: str, **fields) -> None:
    with _LOCK:
        job = _JOBS.setdefault(key, {"model_id": key})
        job.update(fields)


def job_status(model_id: str) -> dict:
    return _snapshot(model_id)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest().lower()


def start_download(models_dir: Path, model_id: str) -> dict:
    entry = _entry(models_dir, model_id)
    url = str(entry.get("weights_url") or "")
    if not url.startswith(("https://", "http://")):
        raise ValueError("В реестре не указан адрес загрузки модели.")
    target = _target(models_dir, entry)
    if target.exists():
        _set(
            model_id,
            model_id=model_id,
            state="done",
            downloaded=target.stat().st_size,
            total=target.stat().st_size,
            percent=100,
            message="Файл уже на месте.",
        )
        return _snapshot(model_id)
    with _LOCK:
        thread = _THREADS.get(model_id)
        current = _JOBS.get(model_id) or {}
        if thread is not None and thread.is_alive() and current.get("state") in {"queued", "downloading", "verifying"}:
            return dict(current)
        cancel = threading.Event()
        _CANCEL[model_id] = cancel
        part = target.with_name(target.name + ".part")
        existing = part.stat().st_size if part.exists() else 0
        total = int(entry.get("size_bytes") or 0)
        _JOBS[model_id] = {
            "model_id": model_id,
            "state": "queued",
            "downloaded": existing,
            "total": total,
            "percent": round(existing * 100 / total, 1) if total else 0,
            "message": "Подключение…" if existing == 0 else "Продолжаем загрузку…",
            "started_at": _now(),
        }
        worker = threading.Thread(
            target=_download_worker,
            args=(model_id, entry, url, target, cancel),
            name=f"kardon-model-{model_id}",
            daemon=True,
        )
        _THREADS[model_id] = worker
        worker.start()
    return _snapshot(model_id)


def _download_worker(model_id: str, entry: dict, url: str, target: Path, cancel: threading.Event) -> None:
    part = target.with_name(target.name + ".part")
    expected = str(entry.get("weights_sha256") or "").lower()
    headers = {"User-Agent": "KARDON/1.5 model-manager"}
    existing = part.stat().st_size if part.exists() else 0
    if existing:
        headers["Range"] = f"bytes={existing}-"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            status = getattr(response, "status", 200)
            append = existing > 0 and status == 206
            mode = "ab" if append else "wb"
            if not append:
                existing = 0
            length = int(response.headers.get("Content-Length") or 0)
            total = existing + length if append else (length or int(entry.get("size_bytes") or 0))
            downloaded = existing
            _set(model_id, state="downloading", downloaded=downloaded, total=total, percent=round(downloaded * 100 / total, 1) if total else 0, message="Загрузка…")
            with part.open(mode) as handle:
                while True:
                    if cancel.is_set():
                        _set(model_id, state="cancelled", message="Загрузка остановлена. Файл сохранён для продолжения.")
                        return
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    handle.write(chunk)
                    downloaded += len(chunk)
                    _set(model_id, downloaded=downloaded, percent=round(downloaded * 100 / total, 1) if total else 0)
        if cancel.is_set():
            _set(model_id, state="cancelled", message="Загрузка остановлена. Файл сохранён для продолжения.")
            return
        _set(model_id, state="verifying", percent=100, message="Проверяем SHA-256…")
        digest = _sha256(part)
        if expected and digest != expected:
            part.unlink(missing_ok=True)
            _set(model_id, state="error", downloaded=0, percent=0, message="SHA-256 не совпал с реестром. Повреждённый файл удалён.")
            return
        os.replace(part, target)
        size = target.stat().st_size
        _set(model_id, state="done", downloaded=size, total=size, percent=100, message="Модель загружена и проверена.", finished_at=_now())
    except Exception as exc:  # noqa: BLE001 - состояние ошибки должно дойти до интерфейса
        _set(model_id, state="error", message=f"Ошибка загрузки: {exc}")


def cancel_download(model_id: str) -> dict:
    with _LOCK:
        event = _CANCEL.get(model_id)
    if event is not None:
        event.set()
    return _snapshot(model_id)


def import_file(models_dir: Path, model_id: str, source: Path) -> dict:
    entry = _entry(models_dir, model_id)
    target = _target(models_dir, entry)
    expected = str(entry.get("weights_sha256") or "").lower()
    actual = _sha256(source)
    if expected and actual != expected:
        raise ValueError("SHA-256 файла не совпадает с реестром модели.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    size = target.stat().st_size
    _set(
        model_id,
        model_id=model_id,
        state="done",
        downloaded=size,
        total=size,
        percent=100,
        message="Модель импортирована из локального файла и проверена.",
        finished_at=_now(),
    )
    return {"ok": True, "model_id": model_id, "sha256": actual, "size_mb": round(size / (1024 * 1024), 2)}


def delete_model(models_dir: Path, model_id: str) -> None:
    entry = _entry(models_dir, model_id)
    target = _target(models_dir, entry)
    if not target.exists():
        raise ValueError("Файл модели уже отсутствует.")
    target.unlink()
    target.with_name(target.name + ".part").unlink(missing_ok=True)
    _set(model_id, model_id=model_id, state="removed", downloaded=0, total=0, percent=0, message="Файл модели удалён.")


def system_info(models_dir: Path) -> dict:
    from kardon.core import model_registry

    info = model_registry.hardware()
    free_gb = round(shutil.disk_usage(models_dir if models_dir.exists() else models_dir.parent).free / (1024**3), 1)
    return {"ram_mb": info.get("ram_mb"), "gpu": info.get("gpu"), "disk_free_gb": free_gb, "models_dir": str(models_dir)}


KIT_TITLES = {
    "binary_image_classification": "Пожар и дым",
    "fire_smoke_classification": "Пожар и дым",
}


def kits(catalog: dict, models_dir: Path | None = None) -> list[dict]:
    sizes: dict[str, float] = {}
    if models_dir is not None:
        for entry in _registry(models_dir):
            try:
                sizes[str(entry.get("model_id") or "")] = int(entry.get("size_bytes") or 0) / (1024 * 1024)
            except (TypeError, ValueError):
                continue
    grouped: dict[str, dict] = {}
    for item in catalog.get("models", []):
        title = KIT_TITLES.get(str(item.get("task") or ""), str(item.get("task") or "Прочее"))
        kit = grouped.setdefault(
            title,
            {
                "id": f"kit-{len(grouped) + 1}",
                "title": title,
                "models": [],
                "total_mb": 0.0,
                "present": 0,
                "missing": [],
                "missing_mb": 0.0,
                "fits_gpu": True,
            },
        )
        size_mb = float(item.get("size_mb") or 0) or float(sizes.get(str(item.get("id")), 0) or 0)
        kit["models"].append(item["id"])
        kit["total_mb"] = round(kit["total_mb"] + size_mb, 2)
        if item.get("exists"):
            kit["present"] += 1
        else:
            kit["missing"].append(item["id"])
            kit["missing_mb"] = round(kit["missing_mb"] + size_mb, 2)
        if not item.get("fits_gpu", True):
            kit["fits_gpu"] = False
    free_gb = float((catalog.get("system") or {}).get("disk_free_gb") or 0)
    result = []
    for kit in grouped.values():
        kit["fits_disk"] = free_gb <= 0 or kit["missing_mb"] <= free_gb * 1024 * 0.9
        kit["recommended"] = bool(kit["fits_gpu"] and kit["fits_disk"])
        kit["total"] = len(kit["models"])
        result.append(kit)
    return result
