"""Библиотека импортированных агрономических 3D-данных: облака точек и модели.

Файлы пользователя хранятся в data/terrain/files, метаданные — в index.json.
Для LAS/LAZ готовится компактный кэш точек (float32 x 4: x, y, z, intensity),
чтобы браузер показывал облако без декодирования LAZ.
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

ROOT = Path(__file__).resolve().parents[2]
FORMATS = {
    ".las": "las",
    ".laz": "laz",
    ".ply": "ply",
    ".obj": "obj",
    ".glb": "glb",
    ".gltf": "gltf",
}
POINT_FORMATS = {"las", "laz", "ply"}
MAX_BYTES = 300 * 1024 * 1024
MAX_MB = 300
PREVIEW_POINTS = 120_000
_ID_PATTERN = re.compile(r"^trn_[0-9a-f]{10}$")
_LOCK = threading.Lock()


def _root() -> Path:
    base = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "terrain"
    (base / "files").mkdir(parents=True, exist_ok=True)
    (base / "previews").mkdir(parents=True, exist_ok=True)
    return base


def _index_path() -> Path:
    return _root() / "index.json"


def _read_index() -> list[dict]:
    path = _index_path()
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = payload.get("items") if isinstance(payload, dict) else None
    return [item for item in items or [] if isinstance(item, dict) and isinstance(item.get("id"), str)]


def _write_index(items: list[dict]) -> None:
    path = _index_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def incoming_path(suffix: str) -> Path:
    folder = _root() / "incoming"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{uuid.uuid4().hex}{suffix}"


def _file_path(record: dict) -> Path:
    return _root() / "files" / f"{record['id']}.{record['format']}"


def _preview_path(record: dict) -> Path:
    return _root() / "previews" / f"{record['id']}.f32"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _las_meta(path: Path) -> tuple[dict, dict]:
    try:
        import laspy
    except ImportError as exc:  # pragma: no cover - зависимость объявлена в requirements
        raise ValueError("Не установлен модуль laspy для чтения LAS/LAZ.") from exc
    try:
        with laspy.open(str(path)) as reader:
            header = reader.header
            points = int(header.point_count)
            mins = [float(value) for value in header.mins]
            maxs = [float(value) for value in header.maxs]
            meta = {
                "points": points,
                "bbox": {"min": mins, "max": maxs},
                "las_version": f"{header.version.major}.{header.version.minor}",
                "point_format": int(header.point_format.id),
            }
    except Exception as exc:
        raise ValueError("Не удалось прочитать LAS/LAZ: файл повреждён или не поддерживается.") from exc
    return meta, {"has_preview": True}


def _ply_meta(path: Path) -> dict:
    with path.open("rb") as handle:
        head = handle.read(4096)
    if not head.startswith(b"ply"):
        raise ValueError("Файл не является PLY.")
    match = re.search(rb"element vertex (\d+)", head)
    meta: dict = {"points": int(match.group(1)) if match else None}
    if b"element face " in head:
        meta["has_faces"] = True
    return meta


def _validate_model(path: Path, fmt: str) -> None:
    with path.open("rb") as handle:
        head = handle.read(64)
    if fmt == "glb":
        if len(head) < 12 or head[:4] != b"glTF":
            raise ValueError("Файл не является бинарным GLB.")
    elif fmt == "gltf":
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("Файл GLTF не является корректным JSON.") from exc
        if not isinstance(payload, dict) or "asset" not in payload:
            raise ValueError("В GLTF нет обязательного раздела asset.")
    elif fmt == "obj":
        if not re.search(rb"(^|\n)\s*v\s+", path.read_bytes()[:65536]):
            raise ValueError("В OBJ не найдено ни одной вершины.")


def _parse_metadata(path: Path, fmt: str) -> dict:
    if fmt in {"las", "laz"}:
        meta, _ = _las_meta(path)
        return meta
    if fmt == "ply":
        return _ply_meta(path)
    _validate_model(path, fmt)
    return {}


def _kind_for(fmt: str) -> str:
    if fmt in {"las", "laz"}:
        return "lidar"
    if fmt == "ply":
        return "pointcloud"
    return "model"


def list_models() -> list[dict]:
    present = []
    for item in _read_index():
        if not _file_path(item).exists():
            continue
        fmt = item.get("format")
        item["has_preview"] = _preview_path(item).exists() if fmt in {"las", "laz"} else fmt == "ply"
        present.append(item)
    return present


def get_model(model_id: str) -> dict | None:
    if not _ID_PATTERN.match(model_id):
        return None
    for item in list_models():
        if item["id"] == model_id:
            return item
    return None


def model_file(model_id: str) -> tuple[Path, str]:
    record = get_model(model_id)
    if record is None:
        raise ValueError("Модель не найдена.")
    return _file_path(record), str(record.get("filename") or f"{record['id']}.{record['format']}")


def import_file(path: Path, filename: str, *, name: str = "", source: str = "") -> dict:
    suffix = Path(filename).suffix.lower()
    fmt = FORMATS.get(suffix)
    if fmt is None:
        raise ValueError("Поддерживаются форматы LAS, LAZ, PLY, OBJ, GLB и GLTF.")
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError("Файл пуст.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"Файл больше {MAX_MB} МБ.")
    meta = _parse_metadata(path, fmt)
    model_id = f"trn_{uuid.uuid4().hex[:10]}"
    record = {
        "id": model_id,
        "name": (name.strip() or Path(filename).stem)[:120],
        "filename": Path(filename).name[:160],
        "format": fmt,
        "kind": _kind_for(fmt),
        "size": path.stat().st_size,
        "sha256": _sha256(path),
        "imported_at": _now(),
        "source": source.strip()[:160],
        "is_demo": False,
        **meta,
        "has_preview": False,
    }
    target = _file_path(record)
    with _LOCK:
        shutil.move(str(path), str(target))
        items = _read_index()
        items.insert(0, record)
        _write_index(items)
    return record


def delete_model(model_id: str) -> bool:
    if not _ID_PATTERN.match(model_id):
        return False
    with _LOCK:
        items = _read_index()
        record = next((item for item in items if item["id"] == model_id), None)
        if record is None:
            return False
        rest = [item for item in items if item["id"] != model_id]
        _write_index(rest)
    _file_path(record).unlink(missing_ok=True)
    _preview_path(record).unlink(missing_ok=True)
    return True


def _sample_points(path: Path, total: int):
    import laspy
    import numpy as np

    step = max(1, total // PREVIEW_POINTS)
    picked: list[np.ndarray] = []
    read = 0
    with laspy.open(str(path)) as reader:
        for chunk in reader.chunk_iterator(2_000_000):
            count = len(chunk)
            start = (-read) % step
            indices = np.arange(start, count, step)
            if len(indices):
                xs = np.asarray(chunk.x[indices], dtype=np.float64)
                ys = np.asarray(chunk.y[indices], dtype=np.float64)
                zs = np.asarray(chunk.z[indices], dtype=np.float64)
                inten = np.asarray(chunk.intensity[indices], dtype=np.float64) if hasattr(chunk, "intensity") else np.zeros(len(indices))
                picked.append(np.stack([xs, ys, zs, inten], axis=1))
            read += count
            if read >= total:
                break
    if not picked:
        return np.zeros((0, 4), dtype=np.float32)
    return np.concatenate(picked, axis=0)[:PREVIEW_POINTS]


def preview_file(model_id: str) -> tuple[Path, int]:
    record = get_model(model_id)
    if record is None:
        raise ValueError("Модель не найдена.")
    if record["format"] not in {"las", "laz"}:
        raise ValueError("Для этого формата предпросмотр не требуется.")
    cache = _preview_path(record)
    if cache.exists():
        return cache, cache.stat().st_size // 16
    source = _file_path(record)
    meta = record.get("bbox") or {}
    mins = meta.get("min") or [0.0, 0.0, 0.0]
    total = int(record.get("points") or 0)
    points = _sample_points(source, total) if total > 0 else None
    import numpy as np

    if points is None or len(points) == 0:
        points = np.zeros((1, 4), dtype=np.float32)
        points[0, :3] = 0
        points[0, 3] = 0
    else:
        points[:, 0] -= mins[0]
        points[:, 1] -= mins[1]
        points[:, 2] -= mins[2]
        top = float(points[:, 3].max()) if len(points) else 0.0
        points[:, 3] = points[:, 3] / top if top > 0 else 0.0
    output = points.astype("<f4")
    tmp = cache.with_suffix(".tmp")
    tmp.write_bytes(output.tobytes())
    os.replace(tmp, cache)
    with _LOCK:
        items = _read_index()
        for item in items:
            if item["id"] == model_id:
                item["has_preview"] = True
                break
        _write_index(items)
    return cache, int(output.shape[0])
