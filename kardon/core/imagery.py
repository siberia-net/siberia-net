"""Локальные спутниковые и аэрофотоснимки сельхозугодий.

Хранятся как есть (JPG/PNG/WebP) в data/imagery/files, метаданные и
необязательная привязка к углам карты [юг, запад, север, восток] — в index.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
FORMATS = {".jpg": ("image/jpeg", "JPEG"), ".jpeg": ("image/jpeg", "JPEG"), ".png": ("image/png", "PNG"), ".webp": ("image/webp", "WEBP")}
MAX_BYTES = 40 * 1024 * 1024
MAX_MB = 40
MAX_SIDE = 12000
_ID_PATTERN = re.compile(r"^img_[0-9a-f]{10}$")
_LOCK = threading.Lock()


def _root() -> Path:
    base = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "imagery"
    (base / "files").mkdir(parents=True, exist_ok=True)
    return base


def _index_path() -> Path:
    return _root() / "index.json"


def _read_index() -> list[dict]:
    try:
        payload = json.loads(_index_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = payload.get("items") if isinstance(payload, dict) else None
    return [item for item in items or [] if isinstance(item, dict) and isinstance(item.get("id"), str)]


def _write_index(items: list[dict]) -> None:
    path = _index_path()
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def incoming_path(suffix: str) -> Path:
    folder = _root() / "incoming"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{uuid.uuid4().hex}{suffix}"


def _file_path(record: dict) -> Path:
    return _root() / "files" / f"{record['id']}{record.get('ext') or '.' + record['format']}"


def _public(record: dict) -> dict:
    return {**record, "url": f"/api/imagery/{record['id']}/file"}


def validate_bounds(values: list[float] | None) -> list[float] | None:
    if values is None:
        return None
    if len(values) != 4:
        raise ValueError("Нужны четыре координаты: юг, запад, север, восток.")
    south, west, north, east = (float(value) for value in values)
    if not (-90 <= south < north <= 90):
        raise ValueError("Широты углов должны быть в диапазоне −90…90, юг меньше севера.")
    if not (-180 <= west < east <= 180):
        raise ValueError("Долготы углов должны быть в диапазоне −180…180, запад меньше востока.")
    return [south, west, north, east]


def list_images(project_id: str | None = None, *, parcel_id: str | None = None) -> list[dict]:
    result = []
    for item in _read_index():
        if project_id is not None and item.get("project_id") != project_id:
            continue
        if parcel_id is not None and item.get("parcel_id") != parcel_id:
            continue
        if _file_path(item).exists():
            result.append(_public(item))
    return result


def _find(image_id: str) -> dict | None:
    if not _ID_PATTERN.match(image_id):
        return None
    return next((item for item in _read_index() if item["id"] == image_id), None)


def image_file(image_id: str) -> tuple[Path, str, str]:
    record = _find(image_id)
    if record is None or not _file_path(record).exists():
        raise ValueError("Снимок не найден.")
    return _file_path(record), str(record.get("filename") or f"{image_id}.jpg"), str(record.get("media_type") or "image/jpeg")


def import_file(
    path: Path,
    filename: str,
    *,
    project_id: str = "",
    parcel_id: str = "",
    name: str = "",
    source: str = "",
    bounds: list[float] | None = None,
) -> dict:
    if not project_id and not parcel_id:
        raise ValueError("Укажите проект или земельный участок.")
    if project_id and workspace.get_project(project_id) is None:
        raise ValueError("Проект не найден.")
    enterprise_id = ""
    if parcel_id:
        from kardon.core import platform as platform_store

        parcel = platform_store.get_parcel(parcel_id)
        if parcel is None:
            raise ValueError("Земельный участок не найден.")
        enterprise_id = str(parcel.get("enterprise_id") or "")
        enterprise = platform_store.get_enterprise(enterprise_id) if enterprise_id else None
        if enterprise and int(enterprise.get("is_demo") or 0):
            raise ValueError("Для учебного участка импорт локальных снимков отключён.")
    suffix = Path(filename).suffix.lower()
    if suffix not in FORMATS:
        raise ValueError("Поддерживаются локальные снимки JPG, PNG и WebP.")
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError("Файл пуст.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"Файл больше {MAX_MB} МБ.")
    media_type, expected_format = FORMATS[suffix]
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
            image_format = image.format
    except Exception as exc:
        raise ValueError("Не удалось прочитать изображение: файл повреждён или формат не поддерживается.") from exc
    if image_format != expected_format:
        raise ValueError(f"Расширение {suffix} не совпадает с содержимым ({image_format or 'неизвестно'}).")
    if width <= 0 or height <= 0 or max(width, height) > MAX_SIDE:
        raise ValueError(f"Снимок больше {MAX_SIDE} px по стороне.")
    clean_bounds = validate_bounds(bounds)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    image_id = f"img_{uuid.uuid4().hex[:10]}"
    record = {
        "id": image_id,
        "project_id": project_id,
        "parcel_id": parcel_id,
        "enterprise_id": enterprise_id,
        "name": (name.strip() or Path(filename).stem)[:120],
        "filename": Path(filename).name[:160],
        "format": suffix.lstrip("."),
        "ext": ".jpg" if suffix == ".jpeg" else suffix,
        "media_type": media_type,
        "size": path.stat().st_size,
        "sha256": digest.hexdigest(),
        "width": int(width),
        "height": int(height),
        "bounds": clean_bounds,
        "source": source.strip()[:160],
        "imported_at": _now(),
    }
    target = _file_path(record)
    with _LOCK:
        shutil.move(str(path), str(target))
        items = _read_index()
        items.insert(0, record)
        _write_index(items)
    return _public(record)


def update_image(image_id: str, *, name: str | None = None, bounds: list[float] | None = None, change_bounds: bool = False) -> dict:
    clean_bounds = validate_bounds(bounds) if change_bounds else None
    with _LOCK:
        items = _read_index()
        record = next((item for item in items if item["id"] == image_id), None)
        if record is None:
            raise ValueError("Снимок не найден.")
        if name is not None and name.strip():
            record["name"] = name.strip()[:120]
        if change_bounds:
            record["bounds"] = clean_bounds
        _write_index(items)
    return _public(record)


def delete_image(image_id: str) -> bool:
    if not _ID_PATTERN.match(image_id):
        return False
    with _LOCK:
        items = _read_index()
        record = next((item for item in items if item["id"] == image_id), None)
        if record is None:
            return False
        _write_index([item for item in items if item["id"] != image_id])
    _file_path(record).unlink(missing_ok=True)
    return True
