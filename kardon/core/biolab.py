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
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_biolab_obs_study ON biolab_observations(study_id, group_id, day_index);
"""

_READY: set[str] = set()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _db(db_path: str | Path | None = None):
    db = connect(db_path)
    key = str(Path(db_path).resolve()) if db_path else "default"
    if key not in _READY:
        db.executescript(SCHEMA)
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

    # Uniform-background subtraction: estimate the border colour and ignore
    # pixels close to it. This is deliberately simple and documented in UI.
    border = max(2, min(work.size) // 20)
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

    leaf_count = int(leaf.sum())
    green_mask = green & leaf
    yellow_mask = yellow & leaf & ~green
    brown_mask = brown & leaf & ~green & ~yellow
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


def create_study(
    *, name: str, crop: str = "", hypothesis: str = "", notes: str = ""
) -> dict[str, Any]:
    if not name.strip():
        raise ValueError("Укажите название исследования.")
    study_id = f"study-{uuid.uuid4().hex[:10]}"
    now = _now()
    db = _db()
    try:
        db.execute(
            "INSERT INTO biolab_studies (id, name, crop, hypothesis, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (study_id, name.strip()[:160], crop.strip()[:80], hypothesis.strip()[:1000],
             notes.strip()[:2000], now, now),
        )
        db.commit()
    finally:
        db.close()
    return get_study_meta(study_id) or {"id": study_id}


def get_study_meta(study_id: str) -> dict[str, Any] | None:
    db = _db()
    try:
        row = db.execute("SELECT * FROM biolab_studies WHERE id = ?", (study_id,)).fetchone()
    finally:
        db.close()
    return dict(row) if row else None


def list_studies() -> list[dict[str, Any]]:
    db = _db()
    try:
        rows = db.execute(
            "SELECT s.*, "
            "(SELECT COUNT(*) FROM biolab_groups g WHERE g.study_id = s.id) AS groups_count, "
            "(SELECT COUNT(*) FROM biolab_observations o WHERE o.study_id = s.id) AS observations_count "
            "FROM biolab_studies s ORDER BY s.created_at DESC"
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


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
            "metrics_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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


def welch_test(a: list[float], b: list[float]) -> dict[str, Any]:
    """Two-sided Welch t-test using the regularized incomplete beta CDF."""
    if len(a) < 2 or len(b) < 2:
        return {"available": False, "reason": "нужно минимум 2 наблюдения в каждой группе"}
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
    return {
        "available": True,
        "mean_a": round(ma, 4),
        "mean_b": round(mb, 4),
        "diff": round(ma - mb, 4),
        "t": round(t_value, 4),
        "df": round(df, 2),
        "p_value": round(p_value, 6),
        "cohens_d": round(d, 3),
    }


def _metric_values(observations: list[dict[str, Any]], metric: str) -> list[float]:
    values: list[float] = []
    for obs in observations:
        value = (obs.get("metrics") or {}).get(metric)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            values.append(float(value))
    return values


def _group_stats(observations: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {"n": len(observations), "traits": {}}
    for trait in TRAITS:
        values = _metric_values(observations, trait)
        if not values:
            continue
        mean = _mean(values)
        sd = _sd(values)
        result["traits"][trait] = {
            "n": len(values),
            "mean": round(mean, 4),
            "sd": round(sd, 4),
            "median": round(_median(values), 4),
            "min": round(min(values), 4),
            "max": round(max(values), 4),
            "cv_pct": round(sd / mean * 100.0, 2) if mean else None,
        }
    return result


LIMITATIONS = [
    "Метрики описывают видимое изображение, а не физиологию растения целиком.",
    "Зелёная, жёлтая и бурая маски зависят от освещения, фона и настроек камеры.",
    "Физические единицы (см², см) появляются только при указанной калибровке px/см.",
    "Сравнение групп — наблюдательное; p-value не доказывает причинный эффект.",
    "Множественные сравнения не скорректированы; выводы требуют независимой проверки.",
]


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
    comparisons: list[dict[str, Any]] = []
    for i, left in enumerate(groups):
        for right in groups[i + 1:]:
            left_obs = by_group.get(left["id"], [])
            right_obs = by_group.get(right["id"], [])
            for trait in COMPARE_TRAITS:
                a = _metric_values(left_obs, trait)
                b = _metric_values(right_obs, trait)
                if not a and not b:
                    continue
                test = welch_test(a, b)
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
                        **test,
                    }
                )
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
                "means": {},
            }
            for trait in ("damage_pct", "green_pct", "chlorosis_pct", "necrosis_pct",
                          "visible_plant_area_pct", "leaf_area_cm2", "green_index"):
                values = _metric_values(day_obs, trait)
                if values:
                    point["means"][trait] = round(_mean(values), 4)
            points.append(point)
        dynamics.append({"group_id": group["id"], "group_name": group["name"], "points": points})
    calibrated_any = any(obs.get("calibration_px_per_cm") for obs in observations)
    return {
        "study": dict(study),
        "groups": [stats[group["id"]] for group in groups],
        "observations": observations,
        "comparisons": comparisons,
        "dynamics": dynamics,
        "calibrated": calibrated_any,
        "limitations": LIMITATIONS,
        "trait_labels": TRAIT_LABELS,
    }


def export_csv(study_id: str) -> bytes:
    detail = get_study(study_id)
    if detail is None:
        raise LookupError("Исследование не найдено.")
    groups = {group["id"]: group for group in detail["groups"]}
    metric_names = list(TRAITS) + ["length_cm", "width_cm"]
    header = [
        "study", "group", "treatment", "plant_label", "day_index", "captured_at",
        "filename", "sha256", "calibration_px_per_cm", "calibrated", *metric_names,
        "quality_flags",
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(header)
    for obs in detail["observations"]:
        group = groups.get(obs["group_id"], {})
        metrics = obs.get("metrics") or {}
        row = [
            detail["study"]["name"],
            group.get("name", ""),
            group.get("treatment", ""),
            obs.get("plant_label", ""),
            obs.get("day_index", 0),
            obs.get("captured_at", ""),
            obs.get("filename", ""),
            obs.get("image_sha256", ""),
            obs.get("calibration_px_per_cm") or "",
            "yes" if obs.get("calibration_px_per_cm") else "no",
        ]
        row.extend(metrics.get(metric, "") if metrics.get(metric) is not None else "" for metric in metric_names)
        row.append("; ".join((obs.get("quality") or {}).get("flags", [])))
        writer.writerow(row)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")
