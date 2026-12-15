"""BioLab — reproducible digital phenotyping on local plant images.

Measurements are deterministic pixel statistics of the visible image:
projected green/yellow/brown area, colour indices, shape ratios and image
quality. Physical units appear only when the user supplies a calibration
(px per cm). Group comparisons are exploratory statistics, not causal proof.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from kardon.core.storage import connect

ROOT = Path(__file__).resolve().parents[2]
MAX_IMAGE_BYTES = 15 * 1024 * 1024
ANALYSIS_MAX_SIDE = 900
ALGORITHM_VERSION = "biolab-pixels-1"
STATS_VERSION = "biolab-stats-3"
DESIGN_FIELDS = (
    "replicate_scheme",
    "lighting",
    "temperature",
    "substrate",
    "camera",
    "calibration_method",
    "randomization",
    "blinding",
)
DESIGN_LABELS = {
    "replicate_scheme": "Схема повторностей",
    "lighting": "Освещение",
    "temperature": "Температура",
    "substrate": "Субстрат и полив",
    "camera": "Камера и расстояние",
    "calibration_method": "Контроль калибровки",
    "randomization": "Рандомизация",
    "blinding": "Ослепление оценщика",
}
ALGORITHM_DESCRIPTION = (
    "ExG-маска зелёного, доли зелёных/жёлтых/бурых пикселей листовой маски, "
    "форма по рамке и периметру, фон по краям кадра; единицы см² и см — только по калибровке px/см."
)
PARAMETERS = {
    "analysis_max_side": ANALYSIS_MAX_SIDE,
    "exg_green_threshold": 18.0,
    "foreground_bg_distance": 30.0,
    "quality_contrast_min": 14.0,
    "quality_brightness_min": 38.0,
    "quality_brightness_max": 228.0,
    "min_visible_area_pct": 0.6,
}

TRAITS = (
    "visible_plant_area_pct",
    "leaf_area_px",
    "leaf_area_cm2",
    "green_pct",
    "chlorosis_pct",
    "necrosis_pct",
    "damage_pct",
    "green_index",
    "compactness",
    "aspect_ratio",
    "fill_ratio",
    "brightness",
    "contrast",
)
COMPARE_TRAITS = (
    "damage_pct",
    "chlorosis_pct",
    "necrosis_pct",
    "green_pct",
    "green_index",
    "visible_plant_area_pct",
    "leaf_area_cm2",
    "compactness",
)
TRAIT_LABELS = {
    "visible_plant_area_pct": "Видимая площадь растения, % кадра",
    "leaf_area_px": "Площадь листовой маски, px",
    "leaf_area_cm2": "Площадь листовой маски, см² (по калибровке)",
    "green_pct": "Зелёные пиксели, % листовой маски",
    "chlorosis_pct": "Хлороз (жёлтые), % листовой маски",
    "necrosis_pct": "Некроз (бурые), % листовой маски",
    "damage_pct": "Видимые повреждения (жёлтые + бурые), %",
    "green_index": "Индекс зелёности (G−R)/(G+R)",
    "compactness": "Компактность маски 4πA/P²",
    "aspect_ratio": "Соотношение сторон маски",
    "fill_ratio": "Заполнение рамки маски",
    "brightness": "Средняя яркость кадра, 0–255",
    "contrast": "Контраст кадра (СКО яркости)",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS biolab_studies (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  crop TEXT NOT NULL DEFAULT '',
  hypothesis TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  conditions TEXT NOT NULL DEFAULT '',
  conditions_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS biolab_groups (
  id TEXT PRIMARY KEY,
  study_id TEXT NOT NULL,
  name TEXT NOT NULL,
  treatment TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_biolab_groups_study ON biolab_groups(study_id);
CREATE TABLE IF NOT EXISTS biolab_observations (
  id TEXT PRIMARY KEY,
  study_id TEXT NOT NULL,
  group_id TEXT NOT NULL,
  plant_label TEXT NOT NULL DEFAULT '',
  captured_at TEXT NOT NULL DEFAULT '',
  day_index INTEGER NOT NULL DEFAULT 0,
  image_path TEXT NOT NULL DEFAULT '',
  filename TEXT NOT NULL DEFAULT '',
  image_sha256 TEXT NOT NULL,
  width INTEGER NOT NULL DEFAULT 0,
  height INTEGER NOT NULL DEFAULT 0,
  calibration_px_per_cm REAL,
  metrics_json TEXT NOT NULL DEFAULT '{}',
  algorithm_version TEXT NOT NULL DEFAULT '',
  history_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_biolab_obs_study ON biolab_observations(study_id, group_id, day_index);
"""

_READY: set[str] = set()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _columns(db, table: str) -> set[str]:
    return {str(row["name"]) for row in db.execute(f"PRAGMA table_info({table})").fetchall()}


def _migrate(db) -> None:
    study_columns = _columns(db, "biolab_studies")
    if "conditions" not in study_columns:
        db.execute("ALTER TABLE biolab_studies ADD COLUMN conditions TEXT NOT NULL DEFAULT ''")
    if "conditions_json" not in study_columns:
        db.execute("ALTER TABLE biolab_studies ADD COLUMN conditions_json TEXT NOT NULL DEFAULT '{}'")
    obs_columns = _columns(db, "biolab_observations")
    if "algorithm_version" not in obs_columns:
        db.execute("ALTER TABLE biolab_observations ADD COLUMN algorithm_version TEXT NOT NULL DEFAULT ''")
    if "history_json" not in obs_columns:
        db.execute("ALTER TABLE biolab_observations ADD COLUMN history_json TEXT NOT NULL DEFAULT '[]'")


def _db(db_path: str | Path | None = None):
    db = connect(db_path)
    key = str(Path(db_path).resolve()) if db_path else "default"
    if key not in _READY:
        db.executescript(SCHEMA)
        _migrate(db)
        db.commit()
        _READY.add(key)
    return db


def _iso_day(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return datetime.now(UTC).date().isoformat()
    return text[:10]


# --- deterministic image phenotyping ---------------------------------------


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _leaf_masks(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Pixel masks shared by measurement and overlay visualization."""
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    brightness = (r + g + b) / 3.0
    exg = 2.0 * g - r - b
    green = (exg > 18.0) & (g > 35.0) & (g > r * 0.98) & (g > b * 1.02)
    yellow = (
        (r > 100.0) & (g > 75.0) & (b < 0.82 * g)
        & (r >= 0.92 * g) & (r < g * 1.35) & ~green
    )
    brown = (
        (r > 55.0) & (r > g * 1.12) & (g > b * 0.82) & (b < g * 1.08)
        & (brightness < 215.0) & ~green & ~yellow
    )
    border = max(2, min(arr.shape[0], arr.shape[1]) // 20)
    border_pixels = np.concatenate(
        [
            arr[:border].reshape(-1, 3),
            arr[-border:].reshape(-1, 3),
            arr[:, :border].reshape(-1, 3),
            arr[:, -border:].reshape(-1, 3),
        ],
        axis=0,
    )
    bg = np.median(border_pixels, axis=0)
    bg_distance = np.sqrt(((arr - bg) ** 2).sum(axis=2))
    foreground = bg_distance > 30.0
    leaf = (green | yellow | brown) & foreground
    if not leaf.any():
        leaf = green
    green_mask = green & leaf
    yellow_mask = yellow & leaf & ~green
    brown_mask = brown & leaf & ~green & ~yellow
    return green_mask, yellow_mask, brown_mask, leaf, bg


def analyze_image_bytes(
    data: bytes, *, calibration_px_per_cm: float | None = None
) -> dict[str, Any]:
    """Return visible-image traits for one plant photo."""
    if not data:
        raise ValueError("Пустой файл изображения.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Файл больше 15 МБ.")
    try:
        with Image.open(io.BytesIO(data)) as opened:
            opened.load()
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("Не удалось прочитать изображение. Нужен JPG, PNG или WebP.") from error
    orig_w, orig_h = image.size
    if orig_w < 16 or orig_h < 16:
        raise ValueError("Изображение слишком маленькое для измерений.")
    scale = min(1.0, ANALYSIS_MAX_SIDE / max(orig_w, orig_h))
    work = image.resize(
        (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
        Image.Resampling.LANCZOS,
    ) if scale < 1 else image
    arr = np.asarray(work, dtype=np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    total_px = r.size
    brightness = (r + g + b) / 3.0
    gray = 0.299 * r + 0.587 * g + 0.114 * b
    contrast = float(gray.std())

    green_mask, yellow_mask, brown_mask, leaf, bg = _leaf_masks(arr)
    leaf_count = int(leaf.sum())
    green_count = int(green_mask.sum())
    yellow_count = int(yellow_mask.sum())
    brown_count = int(brown_mask.sum())
    damage_count = yellow_count + brown_count
    scaled_px = (orig_w * orig_h) / float(total_px)
    leaf_area_px = leaf_count * scaled_px

    def share(part: int, whole: int) -> float:
        return (part / whole * 100.0) if whole else 0.0

    if leaf_count:
        leaf_rgb = arr[leaf]
        mean_rgb = [float(v) for v in leaf_rgb.mean(axis=0)]
        green_index = float(
            ((leaf_rgb[:, 1] - leaf_rgb[:, 0]) / (leaf_rgb[:, 1] + leaf_rgb[:, 0] + 1e-6)).mean()
        )
    else:
        mean_rgb = [float(bg[0]), float(bg[1]), float(bg[2])]
        green_index = 0.0

    if leaf_count:
        ys, xs = np.where(leaf)
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        bbox_w = max(1, x1 - x0)
        bbox_h = max(1, y1 - y0)
        bbox_area = bbox_w * bbox_h
        fill_ratio = leaf_count / bbox_area
        up = np.zeros_like(leaf)
        down = np.zeros_like(leaf)
        left = np.zeros_like(leaf)
        right = np.zeros_like(leaf)
        up[1:] = leaf[:-1]
        down[:-1] = leaf[1:]
        left[:, 1:] = leaf[:, :-1]
        right[:, :-1] = leaf[:, 1:]
        boundary = leaf & ~(up & down & left & right)
        perimeter = max(1, int(boundary.sum()))
        compactness = min(1.0, 4.0 * math.pi * leaf_count / (perimeter * perimeter))
    else:
        bbox_w = bbox_h = 0
        fill_ratio = 0.0
        compactness = 0.0

    calibration = None
    if calibration_px_per_cm is not None and calibration_px_per_cm > 0:
        calibration = float(calibration_px_per_cm)

    # Image quality flags (deterministic, visible).
    flags: list[str] = []
    if contrast < 14.0:
        flags.append("низкий контраст")
    if float(brightness.mean()) < 38.0:
        flags.append("слишком тёмный кадр")
    if float(brightness.mean()) > 228.0:
        flags.append("пересвет")
    if leaf_count / max(1, total_px) < 0.006:
        flags.append("растение занимает менее 0,6% кадра")
    if not calibration:
        flags.append("нет калибровки px/см — физические размеры не рассчитаны")
    if leaf_count == 0:
        flags.append("зелёная/повреждённая листовая маска не найдена")

    metrics: dict[str, Any] = {
        "visible_plant_area_pct": _round(leaf_count / total_px * 100.0, 3),
        "leaf_area_px": _round(leaf_area_px, 1),
        "leaf_area_cm2": _round(leaf_area_px / (calibration**2), 2) if calibration else None,
        "green_pct": _round(share(green_count, leaf_count), 2),
        "chlorosis_pct": _round(share(yellow_count, leaf_count), 2),
        "necrosis_pct": _round(share(brown_count, leaf_count), 2),
        "damage_pct": _round(share(damage_count, leaf_count), 2),
        "green_index": _round(green_index, 4),
        "compactness": _round(compactness, 4),
        "aspect_ratio": _round(bbox_w / bbox_h, 3) if bbox_h else None,
        "fill_ratio": _round(fill_ratio, 4),
        "brightness": _round(float(brightness.mean()), 2),
        "contrast": _round(contrast, 2),
        "mean_rgb": [_round(v, 1) for v in mean_rgb],
        "mask_bbox_px": [bbox_w, bbox_h],
        "mask_perimeter_px": int(perimeter) if leaf_count else 0,
    }
    if calibration:
        metrics["length_cm"] = _round(bbox_h / calibration, 2)
        metrics["width_cm"] = _round(bbox_w / calibration, 2)
    return {
        "width": orig_w,
        "height": orig_h,
        "calibration_px_per_cm": calibration,
        "calibrated": bool(calibration),
        "metrics": metrics,
        "quality": {
            "usable": not any(
                flag in flags
                for flag in (
                    "растение занимает менее 0,6% кадра",
                    "зелёная/повреждённая листовая маска не найдена",
                    "слишком тёмный кадр",
                    "пересвет",
                )
            ),
            "flags": flags,
        },
        "method_note": (
            "Относительные признаки видимого изображения: ExG-маска зелёного, "
            "жёлтые и бурые пиксели листовой маски, форма по рамке и периметру. "
            "Фон оценивается по краям кадра; на сложном фоне результаты ориентировочные."
        ),
    }


# --- storage ---------------------------------------------------------------


def _clean_design(design: dict[str, Any] | None) -> dict[str, str]:
    result: dict[str, str] = {}
    for key in DESIGN_FIELDS:
        raw = (design or {}).get(key)
        if isinstance(raw, str) and raw.strip():
            result[key] = raw.strip()[:300]
    return result


def _study_design(study: dict[str, Any] | Any) -> dict[str, str]:
    try:
        raw = study["conditions_json"] if not isinstance(study, dict) else study.get("conditions_json")
    except (KeyError, IndexError):
        raw = "{}"
    try:
        parsed = json.loads(raw or "{}")
    except (TypeError, ValueError):
        parsed = {}
    return {key: str(value)[:300] for key, value in parsed.items() if key in DESIGN_FIELDS and value}


def create_study(
    *,
    name: str,
    crop: str = "",
    hypothesis: str = "",
    notes: str = "",
    conditions: str = "",
    design: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not name.strip():
        raise ValueError("Укажите название исследования.")
    study_id = f"study-{uuid.uuid4().hex[:10]}"
    now = _now()
    db = _db()
    try:
        db.execute(
            "INSERT INTO biolab_studies (id, name, crop, hypothesis, notes, conditions, conditions_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (study_id, name.strip()[:160], crop.strip()[:80], hypothesis.strip()[:1000],
             notes.strip()[:2000], conditions.strip()[:2000],
             json.dumps(_clean_design(design), ensure_ascii=False), now, now),
        )
        db.commit()
    finally:
        db.close()
    return get_study_meta(study_id) or {"id": study_id}


def update_study(study_id: str, *, fields: dict[str, Any]) -> dict[str, Any] | None:
    current = get_study_meta(study_id)
    if current is None:
        return None
    name = str(fields.get("name", current["name"])).strip()[:160] or current["name"]
    crop = str(fields.get("crop", current["crop"])).strip()[:80]
    hypothesis = str(fields.get("hypothesis", current["hypothesis"])).strip()[:1000]
    notes = str(fields.get("notes", current["notes"])).strip()[:2000]
    conditions = str(fields.get("conditions", current["conditions"])).strip()[:2000]
    design = _study_design(current)
    if "design" in fields and isinstance(fields["design"], dict):
        design = _clean_design(fields["design"])
    db = _db()
    try:
        db.execute(
            "UPDATE biolab_studies SET name = ?, crop = ?, hypothesis = ?, notes = ?, "
            "conditions = ?, conditions_json = ?, updated_at = ? WHERE id = ?",
            (name, crop, hypothesis, notes, conditions,
             json.dumps(design, ensure_ascii=False), _now(), study_id),
        )
        db.commit()
    finally:
        db.close()
    updated = get_study_meta(study_id)
    if updated is not None:
        updated["design"] = _study_design(updated)
    return updated


def get_study_meta(study_id: str) -> dict[str, Any] | None:
    db = _db()
    try:
        row = db.execute("SELECT * FROM biolab_studies WHERE id = ?", (study_id,)).fetchone()
    finally:
        db.close()
    if not row:
        return None
    item = dict(row)
    item["design"] = _study_design(item)
    return item


def list_studies() -> list[dict[str, Any]]:
    db = _db()
    try:
        rows = db.execute(
            "SELECT s.*, "
            "(SELECT COUNT(*) FROM biolab_groups g WHERE g.study_id = s.id) AS groups_count, "
            "(SELECT COUNT(DISTINCT o.group_id || ':' || o.plant_label) FROM biolab_observations o WHERE o.study_id = s.id) AS units_count, "
            "(SELECT COUNT(*) FROM biolab_observations o WHERE o.study_id = s.id) AS observations_count "
            "FROM biolab_studies s ORDER BY s.created_at DESC"
        ).fetchall()
    finally:
        db.close()
    result = []
    for row in rows:
        item = dict(row)
        item["design"] = _study_design(item)
        result.append(item)
    return result


def add_group(study_id: str, *, name: str, treatment: str = "") -> dict[str, Any]:
    if get_study_meta(study_id) is None:
        raise LookupError("Исследование не найдено.")
    if not name.strip():
        raise ValueError("Укажите название группы.")
    group_id = f"group-{uuid.uuid4().hex[:8]}"
    db = _db()
    try:
        db.execute(
            "INSERT INTO biolab_groups (id, study_id, name, treatment, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (group_id, study_id, name.strip()[:120], treatment.strip()[:200], _now()),
        )
        db.commit()
    finally:
        db.close()
    return {"id": group_id, "study_id": study_id, "name": name.strip(), "treatment": treatment.strip()}


def delete_study(study_id: str) -> bool:
    db = _db()
    try:
        rows = db.execute(
            "SELECT image_path FROM biolab_observations WHERE study_id = ?", (study_id,)
        ).fetchall()
        db.execute("DELETE FROM biolab_observations WHERE study_id = ?", (study_id,))
        db.execute("DELETE FROM biolab_groups WHERE study_id = ?", (study_id,))
        cursor = db.execute("DELETE FROM biolab_studies WHERE id = ?", (study_id,))
        db.commit()
    finally:
        db.close()
    for row in rows:
        try:
            Path(str(row["image_path"])).unlink(missing_ok=True)
        except OSError:
            pass
    return cursor.rowcount > 0


def add_observation(
    study_id: str,
    *,
    group_id: str,
    filename: str,
    data: bytes,
    plant_label: str = "",
    captured_at: str = "",
    day_index: int = 0,
    calibration_px_per_cm: float | None = None,
) -> dict[str, Any]:
    study = get_study_meta(study_id)
    if study is None:
        raise LookupError("Исследование не найдено.")
    db = _db()
    try:
        group = db.execute(
            "SELECT id FROM biolab_groups WHERE id = ? AND study_id = ?",
            (group_id, study_id),
        ).fetchone()
    finally:
        db.close()
    if group is None:
        raise ValueError("Группа не найдена в этом исследовании.")
    if calibration_px_per_cm is not None and calibration_px_per_cm <= 0:
        calibration_px_per_cm = None
    analysis = analyze_image_bytes(data, calibration_px_per_cm=calibration_px_per_cm)
    if not plant_label.strip():
        analysis["quality"]["flags"].append("не указана метка растения — использовано имя файла")
    sha = hashlib.sha256(data).hexdigest()
    suffix = Path(filename or "image.jpg").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}:
        suffix = ".img"
    folder = _data_dir() / "biolab" / study_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha[:20]}{suffix}"
    if not path.exists():
        path.write_bytes(data)
    obs_id = f"obs-{uuid.uuid4().hex[:10]}"
    capture = _iso_day(captured_at)
    db = _db()
    try:
        db.execute(
            "INSERT INTO biolab_observations (id, study_id, group_id, plant_label, captured_at, "
            "day_index, image_path, filename, image_sha256, width, height, calibration_px_per_cm, "
            "metrics_json, algorithm_version, history_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                obs_id,
                study_id,
                group_id,
                plant_label.strip()[:120] or Path(filename or "").stem[:120],
                capture,
                int(day_index or 0),
                str(path),
                filename or path.name,
                sha,
                analysis["width"],
                analysis["height"],
                analysis["calibration_px_per_cm"],
                json.dumps({**analysis["metrics"], "_quality": analysis["quality"]}, ensure_ascii=False),
                ALGORITHM_VERSION,
                "[]",
                _now(),
            ),
        )
        db.commit()
    finally:
        db.close()
    item = get_observation(obs_id)
    assert item is not None
    return item


def _row_to_observation(row) -> dict[str, Any]:
    raw = json.loads(row["metrics_json"] or "{}")
    quality = raw.pop("_quality", {}) if isinstance(raw, dict) else {}
    item = dict(row)
    item.pop("image_path", None)
    try:
        history = json.loads(item.get("history_json") or "[]")
    except ValueError:
        history = []
    item["history_json"] = history
    item["measurement_history"] = history
    item["algorithm_version"] = item.get("algorithm_version") or "biolab-pixels-1"
    item["metrics"] = raw
    item["quality"] = quality
    item["image_url"] = f"/api/biolab/observations/{row['id']}/image"
    return item


def get_observation(observation_id: str) -> dict[str, Any] | None:
    db = _db()
    try:
        row = db.execute(
            "SELECT * FROM biolab_observations WHERE id = ?", (observation_id,)
        ).fetchone()
    finally:
        db.close()
    return _row_to_observation(row) if row else None


def overlay_png(observation_id: str) -> bytes | None:
    """Render the actually computed colour masks and leaf contour as PNG."""
    path = observation_file(observation_id)
    if path is None:
        return None
    try:
        with Image.open(path) as opened:
            opened.load()
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError):
        return None
    orig_w, orig_h = image.size
    scale = min(1.0, ANALYSIS_MAX_SIDE / max(orig_w, orig_h))
    work = image.resize(
        (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
        Image.Resampling.LANCZOS,
    ) if scale < 1 else image
    arr = np.asarray(work, dtype=np.float32)
    green_mask, yellow_mask, brown_mask, leaf, _bg = _leaf_masks(arr)
    out = arr.copy()
    for mask, color in (
        (green_mask, (143.0, 176.0, 122.0)),
        (yellow_mask, (227.0, 178.0, 90.0)),
        (brown_mask, (208.0, 103.0, 74.0)),
    ):
        if mask.any():
            out[mask] = out[mask] * 0.42 + np.array(color, dtype=np.float32) * 0.58
    up = np.zeros_like(leaf)
    down = np.zeros_like(leaf)
    left = np.zeros_like(leaf)
    right = np.zeros_like(leaf)
    up[1:] = leaf[:-1]
    down[:-1] = leaf[1:]
    left[:, 1:] = leaf[:, :-1]
    right[:, :-1] = leaf[:, 1:]
    boundary = leaf & ~(up & down & left & right)
    out[boundary] = np.array([235.0, 229.0, 217.0], dtype=np.float32)
    buffer = io.BytesIO()
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB").save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def observation_file(observation_id: str) -> Path | None:
    db = _db()
    try:
        row = db.execute(
            "SELECT image_path FROM biolab_observations WHERE id = ?", (observation_id,)
        ).fetchone()
    finally:
        db.close()
    if not row:
        return None
    path = Path(str(row["image_path"])).resolve()
    root = (_data_dir() / "biolab").resolve()
    if root in path.parents and path.is_file():
        return path
    return None


def delete_observation(observation_id: str) -> bool:
    db = _db()
    try:
        row = db.execute(
            "SELECT image_path FROM biolab_observations WHERE id = ?", (observation_id,)
        ).fetchone()
        cursor = db.execute("DELETE FROM biolab_observations WHERE id = ?", (observation_id,))
        db.commit()
    finally:
        db.close()
    if row:
        try:
            Path(str(row["image_path"])).unlink(missing_ok=True)
        except OSError:
            pass
    return cursor.rowcount > 0


# --- statistics ------------------------------------------------------------


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _sd(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        return 0.0
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0


def _betacf(a: float, b: float, x: float) -> float:
    max_iter, eps, fpmin = 200, 3e-12, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _t_critical(df: float, alpha: float = 0.05) -> float:
    """Two-sided critical value of Student's t via bisection on the beta CDF."""
    if df <= 0:
        return 0.0

    def two_sided_p(t_value: float) -> float:
        return _betai(df / 2.0, 0.5, df / (df + t_value * t_value))

    low, high = 0.0, 80.0
    for _ in range(70):
        mid = (low + high) / 2.0
        if two_sided_p(mid) > alpha:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def welch_test(a: list[float], b: list[float]) -> dict[str, Any]:
    """Two-sided Welch t-test using the regularized incomplete beta CDF."""
    if len(a) < 2 or len(b) < 2:
        return {
            "available": False,
            "reason": f"нужно минимум 2 независимых растения в каждой группе (сейчас {len(a)} и {len(b)})",
        }
    ma, mb = _mean(a), _mean(b)
    va, vb = _sd(a) ** 2, _sd(b) ** 2
    se2 = va / len(a) + vb / len(b)
    if se2 <= 0:
        return {"available": False, "reason": "нулевая дисперсия в обеих группах"}
    t_value = (ma - mb) / math.sqrt(se2)
    df = se2**2 / (
        (va / len(a)) ** 2 / (len(a) - 1) + (vb / len(b)) ** 2 / (len(b) - 1)
    )
    p_value = _betai(df / 2.0, 0.5, df / (df + t_value * t_value))
    pooled = math.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / (len(a) + len(b) - 2))
    d = (ma - mb) / pooled if pooled > 0 else 0.0
    # Hedges' g: small-sample bias correction of Cohen's d.
    correction = 1.0 - 3.0 / (4.0 * (len(a) + len(b)) - 9.0) if len(a) + len(b) > 3 else 1.0
    se = math.sqrt(se2)
    margin = _t_critical(df) * se
    diff = ma - mb
    return {
        "available": True,
        "mean_a": round(ma, 4),
        "mean_b": round(mb, 4),
        "diff": round(diff, 4),
        "diff_ci95_low": round(diff - margin, 4),
        "diff_ci95_high": round(diff + margin, 4),
        "t": round(t_value, 4),
        "df": round(df, 2),
        "p_value": round(p_value, 6),
        "cohens_d": round(d, 3),
        "hedges_g": round(d * correction, 3),
    }


def mann_whitney(a: list[float], b: list[float]) -> dict[str, Any]:
    """Two-sided Mann-Whitney U with tie correction and normal approximation."""
    if len(a) < 2 or len(b) < 2:
        return {"available": False, "reason": "нужно минимум 2 наблюдения в каждой группе"}
    combined = [(value, 0) for value in a] + [(value, 1) for value in b]
    combined.sort(key=lambda item: item[0])
    ranks = [0.0] * len(combined)
    tie_sizes: list[int] = []
    index = 0
    while index < len(combined):
        end = index + 1
        while end < len(combined) and combined[end][0] == combined[index][0]:
            end += 1
        average_rank = (index + 1 + end) / 2.0
        for position in range(index, end):
            ranks[position] = average_rank
        if end - index > 1:
            tie_sizes.append(end - index)
        index = end
    rank_sum_a = sum(rank for rank, (_, group) in zip(ranks, combined) if group == 0)
    n_a, n_b = len(a), len(b)
    total = n_a + n_b
    u_a = rank_sum_a - n_a * (n_a + 1) / 2.0
    u_b = n_a * n_b - u_a
    mean_u = n_a * n_b / 2.0
    tie_term = sum(t ** 3 - t for t in tie_sizes)
    variance = n_a * n_b / 12.0 * ((total + 1) - tie_term / (total * (total - 1)))
    if variance <= 0:
        return {"available": False, "reason": "все значения совпадают"}
    diff = u_a - mean_u
    if diff > 0:
        z = (diff - 0.5) / math.sqrt(variance)
    elif diff < 0:
        z = (diff + 0.5) / math.sqrt(variance)
    else:
        z = 0.0
    p_value = math.erfc(abs(z) / math.sqrt(2.0))
    rank_biserial = 2.0 * u_a / (n_a * n_b) - 1.0
    return {
        "available": True,
        "u": round(min(u_a, u_b), 3),
        "z": round(z, 3),
        "p_value": round(p_value, 6),
        "rank_biserial": round(rank_biserial, 3),
        "note": "двусторонний критерий, нормальная аппроксимация с поправкой на связи",
    }


def holm_adjust(p_values: list[float | None]) -> list[float | None]:
    """Holm-Bonferroni step-down adjustment; preserves unavailable entries."""
    indexed = [(index, value) for index, value in enumerate(p_values) if value is not None]
    m = len(indexed)
    result: list[float | None] = [None] * len(p_values)
    if not m:
        return result
    indexed.sort(key=lambda item: item[1])
    previous = 0.0
    for rank, (index, value) in enumerate(indexed):
        adjusted = min(1.0, max(previous, (m - rank) * float(value)))
        previous = adjusted
        result[index] = round(adjusted, 6)
    return result


def _metric_values(observations: list[dict[str, Any]], metric: str) -> list[float]:
    values: list[float] = []
    for obs in observations:
        value = (obs.get("metrics") or {}).get(metric)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def _collapse_units(observations: list[dict[str, Any]], trait: str) -> dict[str, Any]:
    """Collapse repeated photos of the same plant into one independent unit."""
    groups: dict[str, list[float]] = {}
    raw_n = 0
    for obs in observations:
        value = (obs.get("metrics") or {}).get(trait)
        if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            continue
        label = str(obs.get("plant_label") or obs.get("id") or "").strip() or str(obs.get("id"))
        groups.setdefault(label, []).append(float(value))
        raw_n += 1
    values = [_mean(items) for items in groups.values()]
    repeated_plants = sum(1 for items in groups.values() if len(items) > 1)
    return {
        "values": values,
        "raw_n": raw_n,
        "units": len(groups),
        "repeated": repeated_plants > 0,
        "repeated_plants": repeated_plants,
        "unit_means": {label: round(_mean(items), 4) for label, items in sorted(groups.items())},
    }


def _group_stats(observations: list[dict[str, Any]]) -> dict[str, Any]:
    labels = {str(obs.get("plant_label") or obs.get("id") or "") for obs in observations}
    counts: dict[str, int] = {}
    for obs in observations:
        label = str(obs.get("plant_label") or obs.get("id") or "")
        counts[label] = counts.get(label, 0) + 1
    # Group summaries use plant-level means: repeated photos of one plant are
    # not independent observations and must not inflate n or narrow the CI.
    result: dict[str, Any] = {
        "n": len(observations),
        "units": len(labels),
        "replicates": [
            {"plant_label": label, "photos": count} for label, count in sorted(counts.items())
        ],
        "repeated_plants": sum(1 for count in counts.values() if count > 1),
        "traits": {},
    }
    for trait in TRAITS:
        collapsed = _collapse_units(observations, trait)
        values = collapsed["values"]
        if not values:
            continue
        mean = _mean(values)
        sd = _sd(values)
        ci_low = ci_high = None
        if len(values) >= 2:
            critical = _t_critical(len(values) - 1)
            margin = critical * sd / math.sqrt(len(values))
            ci_low = round(mean - margin, 4)
            ci_high = round(mean + margin, 4)
        result["traits"][trait] = {
            "n": len(values),
            "raw_n": collapsed["raw_n"],
            "mean": round(mean, 4),
            "sd": round(sd, 4),
            "median": round(_median(values), 4),
            "ci95_low": ci_low,
            "ci95_high": ci_high,
            "min": round(min(values), 4),
            "max": round(max(values), 4),
            "cv_pct": round(sd / mean * 100.0, 2) if mean else None,
            "unit_values": collapsed["unit_means"],
        }
    return result


LIMITATIONS = [
    "Метрики описывают видимое изображение, а не физиологию растения целиком.",
    "Зелёная, жёлтая и бурая маски зависят от освещения, фона и настроек камеры; сравнивайте снимки в сопоставимых условиях.",
    "Физические единицы (см², см) появляются только при указанной калибровке px/см.",
    "Повторные снимки с одинаковой меткой растения объединяются в одно независимое наблюдение; без общей метки повторные кадры считаются разными растениями.",
    "Сравнение групп — Welch t-тест и критерий Манна–Уитни; p-value скорректированы поправкой Холма внутри каждого признака, но не доказывают причинный эффект.",
    "Нормальность распределений не проверяется на малых выборках; при n < 3 выводы особенно неустойчивы.",
]


def _visual_analytics(observations: list[dict[str, Any]], groups: list[dict[str, Any]]) -> dict[str, Any]:
    """Descriptive correlations and PCA over plant-level study means.

    Repeated photos of the same plant are averaged first.  Correlations and
    PCA describe only the observed sample; they are not causal evidence.
    """
    group_names = {str(group["id"]): str(group.get("name") or "") for group in groups}
    traits = [trait for trait in COMPARE_TRAITS if trait in TRAIT_LABELS]
    buckets: dict[tuple[str, str], dict[str, list[float]]] = {}
    for obs in observations:
        label = str(obs.get("plant_label") or obs.get("id") or "").strip() or str(obs.get("id"))
        unit = (str(obs.get("group_id") or ""), label)
        entry = buckets.setdefault(unit, {})
        for trait in traits:
            value = (obs.get("metrics") or {}).get(trait)
            if isinstance(value, (int, float)) and math.isfinite(float(value)):
                entry.setdefault(trait, []).append(float(value))
    units: list[dict[str, Any]] = []
    for (group_id, label), values in sorted(buckets.items()):
        unit_values = {trait: _mean(items) for trait, items in values.items() if items}
        units.append(
            {
                "group_id": group_id,
                "group_name": group_names.get(group_id, ""),
                "plant_label": label,
                "values": unit_values,
            }
        )
    n_units = len(units)

    def pearson(left: list[float], right: list[float]) -> float | None:
        if len(left) != len(right) or len(left) < 3:
            return None
        n = len(left)
        mean_l = sum(left) / n
        mean_r = sum(right) / n
        cov = sum((a - mean_l) * (b - mean_r) for a, b in zip(left, right))
        var_l = sum((a - mean_l) ** 2 for a in left)
        var_r = sum((b - mean_r) ** 2 for b in right)
        if var_l <= 0 or var_r <= 0:
            return None
        return round(cov / math.sqrt(var_l * var_r), 4)

    corr_matrix: list[list[float | None]] = []
    corr_counts: list[list[int]] = []
    for left_trait in traits:
        row: list[float | None] = []
        counts: list[int] = []
        for right_trait in traits:
            pairs = [
                (unit["values"][left_trait], unit["values"][right_trait])
                for unit in units
                if left_trait in unit["values"] and right_trait in unit["values"]
            ]
            counts.append(len(pairs))
            if left_trait == right_trait:
                row.append(1.0 if len(pairs) >= 1 else None)
            else:
                row.append(pearson([p[0] for p in pairs], [p[1] for p in pairs]))
        corr_matrix.append(row)
        corr_counts.append(counts)
    correlations = {
        "traits": [{"key": trait, "label": TRAIT_LABELS.get(trait, trait)} for trait in traits],
        "matrix": corr_matrix,
        "counts": corr_counts,
        "n_units": n_units,
        "min_pair_n": min((count for row in corr_counts for count in row), default=0),
        "note": (
            "Корреляции Пирсона по средним значениям растения за исследование; "
            "n — число независимых растений с обоими признаками. Корреляция не является причинной связью."
        ),
    }

    # PCA on complete cases across sufficiently covered traits.
    coverage = {
        trait: sum(1 for unit in units if trait in unit["values"])
        for trait in traits
    }
    eligible = [trait for trait in traits if n_units and coverage[trait] >= max(3, int(math.ceil(n_units * 0.5)))]
    complete_units = [unit for unit in units if all(trait in unit["values"] for trait in eligible)]
    pca: dict[str, Any] = {
        "available": False,
        "reason": "Недостаточно полных наблюдений для PCA (нужно минимум 4 растения и 2 признака).",
        "n_units": len(complete_units),
        "traits": eligible,
        "note": "PCA — описательная проекция стандартизованных признаков; не доказательство групп или причинности.",
    }
    if len(eligible) >= 2 and len(complete_units) >= 4:
        matrix = np.array(
            [[unit["values"][trait] for trait in eligible] for unit in complete_units],
            dtype=float,
        )
        mean = matrix.mean(axis=0)
        std = matrix.std(axis=0)
        std[std == 0] = 1.0
        standardized = (matrix - mean) / std
        u, singular, vt = np.linalg.svd(standardized, full_matrices=False)
        scores = u * singular
        explained = (singular**2) / max(float(np.sum(singular**2)), 1e-12)
        coordinates = []
        for index, unit in enumerate(complete_units):
            coordinates.append(
                {
                    "group_id": unit["group_id"],
                    "group_name": unit["group_name"],
                    "plant_label": unit["plant_label"],
                    "pc": [round(float(scores[index, axis]), 4) for axis in range(min(3, scores.shape[1]))],
                }
            )
        loadings = [
            {
                "trait": trait,
                "label": TRAIT_LABELS.get(trait, trait),
                "pc": [round(float(vt[axis, idx]), 4) for axis in range(min(3, vt.shape[0]))],
            }
            for idx, trait in enumerate(eligible)
        ]
        pca = {
            "available": True,
            "n_units": len(complete_units),
            "traits": eligible,
            "explained": [round(float(value), 4) for value in explained[:3]],
            "coordinates": coordinates,
            "loadings": loadings,
            "note": (
                "PCA по стандартизованным средним растения; оси — наибольшие направления дисперсии. "
                "Малые выборки и пропуски сильно влияют на проекцию; это описательный, не причинный анализ."
            ),
        }
    return {"correlations": correlations, "pca": pca}


def get_study(study_id: str) -> dict[str, Any] | None:
    db = _db()
    try:
        study = db.execute("SELECT * FROM biolab_studies WHERE id = ?", (study_id,)).fetchone()
        if study is None:
            return None
        group_rows = db.execute(
            "SELECT * FROM biolab_groups WHERE study_id = ? ORDER BY created_at, name",
            (study_id,),
        ).fetchall()
        obs_rows = db.execute(
            "SELECT * FROM biolab_observations WHERE study_id = ? "
            "ORDER BY day_index, captured_at, created_at",
            (study_id,),
        ).fetchall()
    finally:
        db.close()
    groups = [dict(row) for row in group_rows]
    observations = [_row_to_observation(row) for row in obs_rows]
    by_group: dict[str, list[dict[str, Any]]] = {group["id"]: [] for group in groups}
    for obs in observations:
        by_group.setdefault(obs["group_id"], []).append(obs)
    stats = {
        group["id"]: {**group, **_group_stats(by_group.get(group["id"], []))}
        for group in groups
    }
    calibrated_any = any(obs.get("calibration_px_per_cm") for obs in observations)
    calibration_values = sorted(
        {round(float(obs["calibration_px_per_cm"]), 4) for obs in observations if obs.get("calibration_px_per_cm")}
    )
    calibrated_count = sum(1 for obs in observations if obs.get("calibration_px_per_cm"))
    calibration_consistent = len(calibration_values) <= 1
    calibration_summary = {
        "total_photos": len(observations),
        "calibrated_photos": calibrated_count,
        "uncalibrated_photos": len(observations) - calibrated_count,
        "values_px_per_cm": calibration_values,
        "consistent": calibration_consistent,
        "status": (
            "none" if not calibration_values
            else "consistent" if calibration_consistent
            else "mixed"
        ),
        "note": (
            "Калибровка px/см не задана: физические размеры не рассчитываются, сравнение возможно по относительным признакам."
            if not calibration_values
            else "Калибровка одинакова для всех снимков; физические размеры сопоставимы."
            if calibration_consistent
            else "Калибровка различается между снимками (разное расстояние/камера). Проверьте, что px/см измерялся для каждого кадра."
        ),
    }
    comparisons: list[dict[str, Any]] = []
    for i, left in enumerate(groups):
        for right in groups[i + 1:]:
            left_obs = by_group.get(left["id"], [])
            right_obs = by_group.get(right["id"], [])
            for trait in COMPARE_TRAITS:
                left_units = _collapse_units(left_obs, trait)
                right_units = _collapse_units(right_obs, trait)
                a, b = left_units["values"], right_units["values"]
                if not a and not b:
                    continue
                test = welch_test(a, b)
                mann = mann_whitney(a, b)
                comparisons.append(
                    {
                        "group_a": left["id"],
                        "group_a_name": left["name"],
                        "group_b": right["id"],
                        "group_b_name": right["name"],
                        "trait": trait,
                        "label": TRAIT_LABELS.get(trait, trait),
                        "n_a": len(a),
                        "n_b": len(b),
                        "raw_n_a": left_units["raw_n"],
                        "raw_n_b": right_units["raw_n"],
                        "units_a": left_units["unit_means"],
                        "units_b": right_units["unit_means"],
                        "unit": "растение (среднее его снимков)",
                        "repeated_measures": left_units["repeated"] or right_units["repeated"],
                        "repeated_plants_a": left_units["repeated_plants"],
                        "repeated_plants_b": right_units["repeated_plants"],
                        "mann_whitney": mann,
                        **test,
                    }
                )
    by_trait: dict[str, list[dict[str, Any]]] = {}
    for comp in comparisons:
        by_trait.setdefault(comp["trait"], []).append(comp)
    for trait, items in by_trait.items():
        adjusted = holm_adjust([item.get("p_value") if item.get("available") else None for item in items])
        for comp, p_holm in zip(items, adjusted):
            comp["p_holm"] = p_holm
            comp["holm_family"] = trait
            comp["alpha"] = 0.05
            if not comp.get("available"):
                comp["verdict"] = f"Сравнение недоступно: {comp.get('reason', 'мало данных')}"
                continue
            significant = p_holm is not None and p_holm <= 0.05
            ci_low, ci_high = comp.get("diff_ci95_low"), comp.get("diff_ci95_high")
            ci_text = (
                f" Разность средних {comp['diff']:.2f}, 95% ДИ {ci_low:.2f}…{ci_high:.2f}."
                if ci_low is not None and ci_high is not None else ""
            )
            text = (
                f"После поправки Холма различие {'остаётся заметным' if significant else 'не достигает порога 0,05'} "
                f"(p={p_holm:.3f}).{ci_text}"
            )
            if min(comp["n_a"], comp["n_b"]) < 3:
                text += " Выборка мала — вывод предварительный."
            if comp["repeated_measures"]:
                text += (
                    f" Повторные снимки одного растения усреднены "
                    f"(растений с повторами: {comp['repeated_plants_a']} и {comp['repeated_plants_b']})."
                )
            if comp["trait"] == "leaf_area_cm2" and calibrated_any:
                text += " В площадь см² входят только калиброванные снимки."
            comp["verdict"] = text
    dynamics: list[dict[str, Any]] = []
    for group in groups:
        series = by_group.get(group["id"], [])
        days: dict[int, list[dict[str, Any]]] = {}
        for obs in series:
            days.setdefault(int(obs.get("day_index") or 0), []).append(obs)
        points = []
        for day in sorted(days):
            day_obs = days[day]
            point: dict[str, Any] = {
                "day_index": day,
                "captured_at": day_obs[0].get("captured_at"),
                "n": len(day_obs),
                "n_plants": len({str(obs.get("plant_label") or obs.get("id")) for obs in day_obs}),
                "means": {},
            }
            for trait in ("damage_pct", "green_pct", "chlorosis_pct", "necrosis_pct",
                          "visible_plant_area_pct", "leaf_area_cm2", "green_index"):
                collapsed = _collapse_units(day_obs, trait)
                if collapsed["values"]:
                    # Plant-level mean first; repeated photos of one plant do
                    # not overweight that plant in the group trajectory.
                    mean_value = _mean(collapsed["values"])
                    point["means"][trait] = round(mean_value, 4)
                    point.setdefault("units", {})[trait] = collapsed["units"]
                    if len(collapsed["values"]) >= 2:
                        sd_value = _sd(collapsed["values"])
                        margin = _t_critical(len(collapsed["values"]) - 1) * sd_value / math.sqrt(len(collapsed["values"]))
                        point.setdefault("ci", {})[trait] = [
                            round(mean_value - margin, 4),
                            round(mean_value + margin, 4),
                        ]
            points.append(point)
        dynamics.append({"group_id": group["id"], "group_name": group["name"], "points": points})
    reanalysis_history = [
        {"observation_id": obs["id"], **entry}
        for obs in observations
        for entry in obs.get("measurement_history", [])
    ]
    analytics = _visual_analytics(observations, groups)
    study_payload = dict(study)
    study_payload["design"] = _study_design(study)
    study_payload.pop("conditions_json", None)
    method = {
        "algorithm_version": ALGORITHM_VERSION,
        "stats_version": STATS_VERSION,
        "description": ALGORITHM_DESCRIPTION,
        "parameters": PARAMETERS,
        "independent_unit": "растение (метка plant_label); для сравнения групп усредняются его снимки",
        "tests": (
            "Welch t-test (Cohen's d, Hedges' g, 95% ДИ разности средних) и Mann-Whitney U "
            "(двусторонние, нормальная аппроксимация с поправкой на связи), поправка Холма внутри признака"
        ),
        "holm_alpha": 0.05,
        "study_conditions": study["conditions"] if "conditions" in study.keys() else "",
        "design": study_payload["design"],
        "calibration": calibration_summary,
        "protocol_version": "kardon.biolab-protocol/1",
    }
    protocol = {
        "schema": "kardon.biolab-protocol/1",
        "study": study_payload,
        "method": method,
        "groups": [
            {key: group.get(key) for key in ("id", "name", "treatment", "n", "units", "repeated_plants")}
            for group in (stats[group["id"]] for group in groups)
        ],
        "observations": [
            {
                "id": obs["id"],
                "group_id": obs["group_id"],
                "plant_label": obs["plant_label"],
                "day_index": obs["day_index"],
                "captured_at": obs["captured_at"],
                "image_sha256": obs["image_sha256"],
                "calibration_px_per_cm": obs.get("calibration_px_per_cm"),
                "algorithm_version": obs.get("algorithm_version"),
            }
            for obs in observations
        ],
        "reanalysis_history": reanalysis_history,
        "limitations": LIMITATIONS,
    }
    return {
        "study": study_payload,
        "groups": [stats[group["id"]] for group in groups],
        "observations": observations,
        "comparisons": comparisons,
        "dynamics": dynamics,
        "correlations": analytics["correlations"],
        "pca": analytics["pca"],
        "calibrated": calibrated_any,
        "calibration_summary": calibration_summary,
        "design_labels": DESIGN_LABELS,
        "limitations": LIMITATIONS,
        "trait_labels": TRAIT_LABELS,
        "method": method,
        "protocol": protocol,
        "reanalysis_history": reanalysis_history,
    }


def reanalyze_study(study_id: str) -> dict[str, Any]:
    """Re-measure every stored image with the current algorithm; history is appended."""
    if get_study_meta(study_id) is None:
        raise LookupError("Исследование не найдено.")
    db = _db()
    try:
        rows = db.execute(
            "SELECT * FROM biolab_observations WHERE study_id = ?", (study_id,)
        ).fetchall()
        processed = 0
        changed = 0
        missing = 0
        failures = 0
        for row in rows:
            path = Path(str(row["image_path"]))
            if not path.is_file():
                missing += 1
                continue
            calibration = row["calibration_px_per_cm"]
            try:
                analysis = analyze_image_bytes(
                    path.read_bytes(),
                    calibration_px_per_cm=float(calibration) if calibration else None,
                )
            except (OSError, ValueError):
                failures += 1
                continue
            old_raw = json.loads(row["metrics_json"] or "{}")
            old_quality = old_raw.get("_quality") if isinstance(old_raw, dict) else {}
            old_metrics = {k: v for k, v in old_raw.items() if k != "_quality"} if isinstance(old_raw, dict) else {}
            new_metrics = {**analysis["metrics"], "_quality": analysis["quality"]}
            old_version = row["algorithm_version"] or "biolab-pixels-1"
            try:
                history = json.loads(row["history_json"] or "[]")
            except ValueError:
                history = []
            changed_traits = sorted(
                trait for trait in TRAITS if old_metrics.get(trait) != analysis["metrics"].get(trait)
            )
            quality_changed = old_quality != analysis["quality"]
            if changed_traits or quality_changed:
                changed += 1
            history.append(
                {
                    "at": _now(),
                    "from_version": old_version,
                    "to_version": ALGORITHM_VERSION,
                    "changed_traits": changed_traits,
                    "changed_count": len(changed_traits),
                    "quality_changed": quality_changed,
                }
            )
            db.execute(
                "UPDATE biolab_observations SET metrics_json = ?, width = ?, height = ?, "
                "calibration_px_per_cm = ?, algorithm_version = ?, history_json = ? WHERE id = ?",
                (
                    json.dumps(new_metrics, ensure_ascii=False),
                    analysis["width"],
                    analysis["height"],
                    analysis["calibration_px_per_cm"],
                    ALGORITHM_VERSION,
                    json.dumps(history, ensure_ascii=False),
                    row["id"],
                ),
            )
            processed += 1
        db.execute("UPDATE biolab_studies SET updated_at = ? WHERE id = ?", (_now(), study_id))
        db.commit()
    finally:
        db.close()
    return {
        "study_id": study_id,
        "processed": processed,
        "changed": changed,
        "unchanged": processed - changed,
        "missing_files": missing,
        "failures": failures,
        "algorithm_version": ALGORITHM_VERSION,
        "stats_version": STATS_VERSION,
    }


def export_csv(study_id: str) -> bytes:
    detail = get_study(study_id)
    if detail is None:
        raise LookupError("Исследование не найдено.")
    groups = {group["id"]: group for group in detail["groups"]}
    metric_names = list(TRAITS) + ["length_cm", "width_cm"]
    header = [
        "study", "study_conditions", "stats_version", "group", "treatment", "plant_label",
        "day_index", "captured_at", "filename", "sha256", "calibration_px_per_cm",
        "calibrated", "algorithm_version", *metric_names, "quality_flags",
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(header)
    for obs in detail["observations"]:
        group = groups.get(obs["group_id"], {})
        metrics = obs.get("metrics") or {}
        row = [
            detail["study"]["name"],
            detail["study"].get("conditions", ""),
            STATS_VERSION,
            group.get("name", ""),
            group.get("treatment", ""),
            obs.get("plant_label", ""),
            obs.get("day_index", 0),
            obs.get("captured_at", ""),
            obs.get("filename", ""),
            obs.get("image_sha256", ""),
            obs.get("calibration_px_per_cm") or "",
            "yes" if obs.get("calibration_px_per_cm") else "no",
            obs.get("algorithm_version") or ALGORITHM_VERSION,
        ]
        row.extend(metrics.get(metric, "") if metrics.get(metric) is not None else "" for metric in metric_names)
        row.append("; ".join((obs.get("quality") or {}).get("flags", [])))
        writer.writerow(row)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")
