"""KARDON Intelligence: evidence states, transparent review queue and learning audit.

This module is a composition layer over existing storage, workspace, agro and
imaging modules. It does not duplicate inference or persistence.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from kardon.agro import store as agro_store
from kardon.core import economics, imaging, organization, storage, tasks, workspace
from kardon.core.storage import connect

ROOT = Path(__file__).resolve().parents[2]
DEMO_PROJECT_NAMES = {
    "Демонстрационный осмотр: Порламар",
    "Экологический осмотр: растительность",
}

STATE_LABELS = {
    "confirmed": "Подтверждено специалистом",
    "model_assumption": "Предположение модели",
    "insufficient_data": "Недостаточно данных",
    "stale": "Устаревший результат",
    "open": "Наблюдение в работе",
    "rejected": "Отклонено специалистом",
}

CLASS_LABELS_RU = {
    "person": "Человек",
    "car": "Автомобиль",
    "truck": "Грузовик",
    "bus": "Автобус",
    "motorcycle": "Мотоцикл",
    "bicycle": "Велосипед",
}

_READY_NOTES: set[str] = set()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _notes_db():
    db = connect()
    key = "notes"
    if key not in _READY_NOTES:
        db.executescript(
            "CREATE TABLE IF NOT EXISTS review_notes ("
            "id TEXT PRIMARY KEY, source_kind TEXT NOT NULL, source_id TEXT NOT NULL, "
            "note TEXT NOT NULL, author TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)"
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_review_notes_source "
            "ON review_notes(source_kind, source_id, created_at DESC)"
        )
        db.commit()
        _READY_NOTES.add(key)
    return db


def add_review_note(source_kind: str, source_id: str, note: str, author: str = "") -> dict[str, Any]:
    import uuid

    if not note.strip():
        raise ValueError("Комментарий пуст.")
    note_id = f"note-{uuid.uuid4().hex[:10]}"
    created = _now()
    db = _notes_db()
    try:
        db.execute(
            "INSERT INTO review_notes (id, source_kind, source_id, note, author, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (note_id, source_kind, source_id, note.strip()[:2000], author.strip()[:120], created),
        )
        db.commit()
    finally:
        db.close()
    return {"id": note_id, "source_kind": source_kind, "source_id": source_id,
            "note": note.strip()[:2000], "author": author.strip()[:120], "created_at": created}


def list_review_notes(source_kind: str, source_id: str) -> list[dict[str, Any]]:
    db = _notes_db()
    try:
        rows = db.execute(
            "SELECT id, source_kind, source_id, note, author, created_at FROM review_notes "
            "WHERE source_kind = ? AND source_id = ? ORDER BY created_at DESC LIMIT 50",
            (source_kind, source_id),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def _parse_dt(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def age_days(value: object) -> int:
    dt = _parse_dt(value)
    if dt is None:
        return 0
    return max(0, int((datetime.now(UTC) - dt).total_seconds() // 86400))


@lru_cache(maxsize=256)
def _quality_cached(path: str, _mtime_ns: int) -> dict[str, Any]:
    try:
        return imaging.inspect(path).get("quality", {})
    except Exception:  # noqa: BLE001 - quality is advisory
        return {}


def _quality_for_path(path: str) -> dict[str, Any]:
    if not path:
        return {}
    target = Path(path)
    if not target.is_file():
        return {}
    try:
        return _quality_cached(str(target.resolve()), target.stat().st_mtime_ns)
    except OSError:
        return {}


def _quality_flag(quality: dict[str, Any]) -> tuple[str, str]:
    if not quality:
        return "unknown", "Качество исходника не оценено."
    score = quality.get("score")
    status = quality.get("status")
    advice = str(quality.get("advice") or "")
    if status == "ok" and (score is None or float(score) >= 0.55):
        return "good", advice or "Кадр пригоден для анализа."
    if score is not None and float(score) < 0.35:
        return "poor", advice or "Кадр низкого качества."
    return "fair", advice or "Кадр пригоден с оговорками."


def evidence_for_observation(
    obs: dict[str, Any], *, detail: dict[str, Any] | None = None, quality: dict[str, Any] | None = None
) -> dict[str, Any]:
    detail = detail or {}
    payload = detail.get("payload") or {}
    path = str(obs.get("image_path") or detail.get("image_path") or "")
    if quality is None:
        quality = _quality_for_path(path)
    q_level, q_note = _quality_flag(quality)
    status = str(obs.get("review_status") or "pending")
    confidence = obs.get("confidence")
    confidence_value = float(confidence) if isinstance(confidence, (int, float)) else None
    age = age_days(obs.get("created_at"))
    reasons: list[str] = []
    if status in ("confirmed", "corrected"):
        code = "confirmed"
        label = "Исправлено специалистом" if status == "corrected" else STATE_LABELS["confirmed"]
        if status == "corrected":
            reasons.append(
                f"Модель предполагала «{obs.get('crop') or '—'} · {obs.get('disease') or '—'}», "
                f"специалист указал «{obs.get('corrected_crop') or obs.get('crop') or '—'} · "
                f"{obs.get('corrected_disease') or obs.get('disease') or '—'}»."
            )
        else:
            reasons.append("Специалист подтвердил результат модели.")
        if obs.get("reviewer"):
            reasons.append(f"Проверил: {obs['reviewer']}.")
    elif status == "rejected":
        code = "rejected"
        label = STATE_LABELS["rejected"]
        reasons.append("Специалист отклонил предположение модели.")
    elif status in ("deferred", "needs_survey"):
        code = "open"
        label = "Требует дополнительного обследования" if status == "needs_survey" else "Отложено на проверку"
        reasons.append("Решение ещё не принято; запись остаётся в очереди внимания.")
    elif not path or q_level == "poor" or (confidence_value is not None and confidence_value < 0.55):
        code = "insufficient_data"
        label = STATE_LABELS["insufficient_data"]
        if not path:
            reasons.append("Нет сохранённого исходного изображения.")
        if q_level == "poor":
            reasons.append(q_note)
        if confidence_value is not None and confidence_value < 0.55:
            reasons.append(f"Низкая уверенность модели: {round(confidence_value * 100)}%.")
    elif age > 30:
        code = "stale"
        label = STATE_LABELS["stale"]
        reasons.append(f"Наблюдению {age} дн.; состояние растений могло измениться.")
    else:
        code = "model_assumption"
        label = STATE_LABELS["model_assumption"]
        reasons.append("Результат модели ещё не подтверждён специалистом.")
        if obs.get("needs_review"):
            reasons.append("Модель сама отметила результат как требующий проверки.")
    from kardon.core import evidence_core

    model_id = str(obs.get("model") or "")
    assessment = evidence_core.assess_prediction(
        model_id=model_id or None,
        confidence=confidence_value,
        raw_confidence=(payload.get("raw_confidence") if isinstance(payload.get("raw_confidence"), (int, float)) else None),
        quality=quality,
        field_context=bool(obs.get("field_id")),
        provenance={
            "sha256": obs.get("image_sha256") or "",
            "source": obs.get("source") or "",
            "created_at": obs.get("created_at") or "",
        },
        history=detail.get("history") or [],
        review={
            "status": status,
            "reviewer": obs.get("reviewer") or "",
            "reviewed_at": obs.get("reviewed_at") or "",
            "note": detail.get("review_note") or obs.get("review_note") or "",
            "corrected": {
                "crop": obs.get("corrected_crop") or "",
                "disease": obs.get("corrected_disease") or "",
            }
            if status == "corrected"
            else None,
        },
    )
    return {
        "state": code,
        "label": label,
        "reasons": reasons,
        "age_days": age,
        "source_quality": {
            "level": q_level,
            "note": q_note,
            "score": quality.get("score"),
            "status": quality.get("status"),
        },
        "model": {
            "id": obs.get("model") or "—",
            "confidence": confidence_value,
            "alternatives": payload.get("alternatives") or [],
            "note": "Локальная модель классификации; результат не является диагнозом без проверки.",
        },
        "source": {
            "sha256": obs.get("image_sha256") or "",
            "created_at": obs.get("created_at") or "",
            "source": obs.get("source") or "",
            "sector_id": obs.get("sector_id") or "",
        },
        "review": {
            "status": status,
            "reviewer": obs.get("reviewer") or "",
            "reviewed_at": obs.get("reviewed_at") or "",
            "note": detail.get("review_note") or obs.get("review_note") or "",
            "corrected_crop": obs.get("corrected_crop") or "",
            "corrected_disease": obs.get("corrected_disease") or "",
        },
        "assessment": assessment,
    }


def evidence_for_analysis(
    analysis: dict[str, Any],
    reviews: dict[str, dict[str, Any]] | None = None,
    quality: dict[str, Any] | None = None,
) -> dict[str, Any]:
    reviews = reviews or {}
    quality = quality or analysis.get("quality") or {}
    q_level, q_note = _quality_flag(quality)
    created = analysis.get("created_at")
    age = age_days(created)
    findings_count = len(analysis.get("detections") or [])
    reviewed_count = len(reviews)
    confirm_count = sum(1 for review in reviews.values() if review.get("decision") == "confirm")
    reasons: list[str] = []
    if findings_count and reviewed_count >= findings_count and reviewed_count > 0:
        code = "confirmed"
        label = "Проверено специалистом"
        reasons.append(f"Решения сохранены по всем находкам: подтверждено {confirm_count} из {findings_count}.")
    elif analysis.get("category") == "vegetation":
        code = "observation"
        label = "Наблюдение растительности"
        vegetation = analysis.get("vegetation") or {}
        fraction = vegetation.get("vegetation_fraction")
        if isinstance(fraction, (int, float)):
            reasons.append(
                f"Видимая доля пикселей с ExG > 0,05: {round(float(fraction) * 100)}%. "
                "Это RGB-индекс, а не NDVI, не мультиспектральные данные и не диагноз."
            )
        else:
            reasons.append("Индексная оценка растительности по RGB; не является диагнозом.")
        indices = []
        for key, title in (("exg_mean", "ExG"), ("vari_mean", "VARI"), ("gli_mean", "GLI")):
            value = vegetation.get(key)
            if isinstance(value, (int, float)):
                indices.append(f"{title} {round(float(value), 3)}")
        if indices:
            reasons.append("Средние индексы кадра: " + ", ".join(indices) + "; зависят от освещения и настроек камеры.")
        low_vigor = vegetation.get("low_vigor_fraction")
        if isinstance(low_vigor, (int, float)):
            reasons.append(
                f"Доля растительных пикселей с VARI < 0,10: {round(float(low_vigor) * 100)}% — ориентировочный признак, не диагноз."
            )
        reasons.append("Сравнивайте съёмки только при одинаковом освещении, камере и ракурсе.")
    elif not findings_count and analysis.get("status") != "failed":
        code = "observation"
        label = "Наблюдение без находок"
        reasons.append("Модель не выделила находок; это наблюдение, а не подтверждение отсутствия проблем.")
    elif q_level == "poor" or analysis.get("status") == "failed":
        code = "insufficient_data"
        label = STATE_LABELS["insufficient_data"]
        reasons.append(q_note if q_level == "poor" else "Анализ завершился ошибкой.")
    elif age > 30:
        code = "stale"
        label = STATE_LABELS["stale"]
        reasons.append(f"Кадру {age} дн.; результат может не отражать текущее состояние.")
    else:
        code = "model_assumption"
        label = STATE_LABELS["model_assumption"]
        reasons.append(
            f"Проверено {reviewed_count} из {findings_count} находок; остальное — предположения модели."
        )
    return {
        "state": code,
        "label": label,
        "reasons": reasons,
        "age_days": age,
        "source_quality": {
            "level": q_level,
            "note": q_note,
            "score": quality.get("score"),
            "status": quality.get("status"),
        },
        "model": {
            "id": (analysis.get("model") or {}).get("model_id") or "—",
            "version": (analysis.get("model") or {}).get("version") or "",
            "confidence": analysis.get("confidence"),
            "note": "Локальная модель; технические детали доступны в паспорте кадра.",
        },
        "source": {
            "sha256": analysis.get("image_sha256") or "",
            "created_at": created or "",
            "source": analysis.get("source_id") or "",
        },
        "review": {
            "status": "partially_reviewed" if reviewed_count else "pending",
            "reviewed": reviewed_count,
            "confirm": confirm_count,
            "total": findings_count,
        },
    }


def _priority(factors: list[tuple[str, int]]) -> dict[str, Any]:
    total = sum(weight for _label, weight in factors)
    tier = "high" if total >= 5 else "medium" if total >= 3 else "low"
    return {
        "tier": tier,
        "score": total,
        "factors": [{"label": label, "weight": weight} for label, weight in factors],
        "explanation": "Сумма прозрачных правил; это не вероятность и не «индекс опасности».",
    }


def _age_factor(age: int) -> tuple[str, int] | None:
    if age > 30:
        return (f"Наблюдение старше 30 дней ({age} дн.)", 2)
    if age > 7:
        return (f"Наблюдение старше 7 дней ({age} дн.)", 1)
    return None


def _linked_field_for_project(project_id: str) -> dict[str, Any] | None:
    for field in agro_store.list_fields():
        if str(field.get("project_id") or "") == project_id:
            return field
    return None


def _field_is_demo(field: dict[str, Any]) -> bool:
    return str(field.get("field_id")) == "demo-field" or "демо" in str(field.get("name") or "").lower()


def _open_tasks_by_source() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_source: dict[str, dict[str, Any]] = {}
    by_field: dict[str, dict[str, Any]] = {}
    for task in tasks.list_tasks(status="open", limit=500):
        if task.get("source_id"):
            by_source[f"{task.get('source_kind')}:{task.get('source_id')}"] = task
        if task.get("field_id"):
            by_field.setdefault(str(task["field_id"]), task)
    return by_source, by_field


def review_queue(
    limit: int = 100, field_id: str | None = None, *, include_demo: bool = False
) -> dict[str, Any]:
    """Unified queue of observations/findings that need a human decision.

    Demo projects and the synthetic demo field are excluded unless explicitly
    requested, so examples never mix with the user's real work queue.
    """
    by_source, by_field = _open_tasks_by_source()
    items: list[dict[str, Any]] = []
    fields = {str(f["field_id"]): f for f in agro_store.list_fields()}
    # 1) Plant observations from field diagnostics.
    observations = agro_store.list_observations(500, field_id or None)
    for obs in observations:
        status = str(obs.get("review_status") or "pending")
        if status in ("confirmed", "corrected", "rejected"):
            continue
        owner = fields.get(str(obs.get("field_id") or ""))
        if owner and _field_is_demo(owner) and not include_demo:
            continue
        detail = agro_store.observation_detail(str(obs["id"])) or {}
        evidence = evidence_for_observation(obs, detail=detail)
        age = evidence["age_days"]
        factors: list[tuple[str, int]] = [("Нужна проверка специалистом", 3)]
        age_factor = _age_factor(age)
        if age_factor:
            factors.append(age_factor)
        q_level = evidence["source_quality"]["level"]
        if q_level == "poor":
            factors.append(("Низкое качество исходного снимка", 2))
        elif q_level == "unknown":
            factors.append(("Качество снимка не оценено", 1))
        if not obs.get("image_path"):
            factors.append(("Нет исходного изображения", 2))
        if not obs.get("field_id"):
            factors.append(("Не привязано к полю", 1))
        disease = str(obs.get("disease") or "").lower()
        healthy = any(word in disease for word in ("healthy", "здоров"))
        if not healthy and float(obs.get("confidence") or 0) >= 0.5:
            factors.append(("Признак проблемы с уверенностью модели ≥ 50%", 1))
        if status == "needs_survey":
            factors.append(("Запрошено дополнительное обследование", 1))
        source_key = f"agro_observation:{obs['id']}"
        if source_key in by_source or (obs.get("field_id") and str(obs["field_id"]) in by_field):
            factors.append(("Есть открытая задача по наблюдению", 1))
        field = fields.get(str(obs.get("field_id") or ""))
        field_name = field.get("name") if field else "Без привязки к полю"
        notes = list_review_notes("agro_observation", str(obs["id"]))
        image_url = f"/api/agro/observations/{obs['id']}/image" if obs.get("image_path") else None
        items.append(
            {
                "id": f"agro:{obs['id']}",
                "kind": "plant_observation",
                "title": f"{obs.get('disease') or 'Без названия'}",
                "subtitle": f"{obs.get('crop') or 'Культура не указана'} · {field_name}",
                "field_id": obs.get("field_id") or "",
                "field_name": field_name,
                "project_id": field.get("project_id") if field else "",
                "observation_id": obs["id"],
                "created_at": obs.get("created_at") or "",
                "age_days": age,
                "image_url": image_url,
                "confidence": obs.get("confidence"),
                "model": obs.get("model") or "",
                "status": status,
                "evidence": evidence,
                "priority": _priority(factors),
                "comments": notes,
                "review_note": obs.get("review_note") or "",
                "corrected": {
                    "crop": obs.get("corrected_crop") or "",
                    "disease": obs.get("corrected_disease") or "",
                },
                "is_demo": bool(field and _field_is_demo(field)),
            }
        )
    # 2) Unreviewed findings in survey frames.
    projects_by_id = {str(p["id"]): p for p in workspace.list_projects()}
    if field_id:
        linked_project = None
        field = fields.get(field_id)
        if field and field.get("project_id"):
            linked_project = str(field["project_id"])
        project_ids = [linked_project] if linked_project else []
    else:
        project_ids = list(projects_by_id)
    for project_id in project_ids:
        project = projects_by_id.get(project_id)
        if not project:
            continue
        is_demo = project.get("name") in DEMO_PROJECT_NAMES
        if is_demo and not include_demo:
            continue
        project_detail = workspace.get_project(project_id) or {}
        linked_field = _linked_field_for_project(project_id) if not field_id else fields.get(field_id)
        field_name = linked_field.get("name") if linked_field else project.get("name") or "Без поля"
        for series in project_detail.get("series", []):
            for item in workspace.series_items(str(series["id"])):
                if not item.get("analysis_id"):
                    continue
                frame = storage.get(str(item["analysis_id"]))
                if frame is None:
                    continue
                data = frame.to_dict()
                detections = data.get("detections") or []
                reviews = workspace.reviews(str(item["analysis_id"]))
                try:
                    quality = json.loads(item.get("quality_json") or "{}")
                except ValueError:
                    quality = {}
                if not quality:
                    quality = _quality_for_path(str(item.get("source_path") or ""))
                for index, detection in enumerate(detections):
                    if str(index) in reviews:
                        continue
                    finding_id = f"finding:{data['analysis_id']}:{index}"
                    age = age_days(item.get("taken_at") or data.get("created_at"))
                    factors = [("Нужна проверка специалистом", 3)]
                    age_factor = _age_factor(age)
                    if age_factor:
                        factors.append(age_factor)
                    q_level, q_note = _quality_flag(quality)
                    if q_level == "poor":
                        factors.append(("Низкое качество исходного кадра", 2))
                    elif q_level == "unknown":
                        factors.append(("Качество кадра не оценено", 1))
                    if not linked_field:
                        factors.append(("Кадр не привязан к паспорту поля", 1))
                    if float(detection.get("confidence") or 0) >= 0.6:
                        factors.append(("Модель уверена в находке (≥ 60%)", 1))
                    if f"finding:{data['analysis_id']}" in by_source:
                        factors.append(("Есть открытая задача по кадру", 1))
                    analysis_evidence = evidence_for_analysis(
                        {**data, "quality": quality}, reviews, quality
                    )
                    notes = list_review_notes("finding", f"{data['analysis_id']}:{index}")
                    items.append(
                        {
                            "id": finding_id,
                            "kind": "frame_finding",
                            "title": CLASS_LABELS_RU.get(
                                str(detection.get("class_name") or ""),
                                str(detection.get("class_name") or "Находка"),
                            ),
                            "subtitle": f"{item.get('source_name')} · {project.get('name') or ''}",
                            "field_id": linked_field.get("field_id") if linked_field else "",
                            "field_name": field_name,
                            "project_id": project_id,
                            "series_id": series["id"],
                            "analysis_id": data["analysis_id"],
                            "finding_index": index,
                            "created_at": data.get("created_at") or item.get("created_at") or "",
                            "age_days": age,
                            "image_url": f"/api/analysis/{data['analysis_id']}/thumb",
                            "image_full_url": f"/api/analysis/{data['analysis_id']}/image",
                            "confidence": detection.get("confidence"),
                            "model": (data.get("model") or {}).get("model_id") or "",
                            "status": "pending",
                            "evidence": {
                                **analysis_evidence,
                                "source_quality": {
                                    **analysis_evidence["source_quality"],
                                    "note": q_note,
                                },
                            },
                            "priority": _priority(factors),
                            "comments": notes,
                            "review_note": "",
                            "detection": detection,
                            "is_demo": is_demo,
                        }
                    )
                    if len(items) >= max(limit * 4, 300):
                        break
    items.sort(key=lambda item: (-int(item["priority"]["score"]), str(item.get("created_at") or "")))
    total = len(items)
    counts = {
        "high": sum(1 for item in items if item["priority"]["tier"] == "high"),
        "medium": sum(1 for item in items if item["priority"]["tier"] == "medium"),
        "low": sum(1 for item in items if item["priority"]["tier"] == "low"),
    }
    return {"items": items[:limit], "total": total, "counts": counts}


def perform_queue_action(
    item_id: str,
    action: str,
    *,
    crop: str = "",
    disease: str = "",
    note: str = "",
    reviewer: str = "",
) -> dict[str, Any]:
    kind, _sep, raw_id = item_id.partition(":")
    if kind == "agro":
        observation = agro_store.get_observation(raw_id)
        if observation is None:
            raise LookupError("Наблюдение не найдено.")
        if action == "comment":
            saved = add_review_note("agro_observation", raw_id, note, reviewer)
            return {"ok": True, "comment": saved}
        decision = {
            "confirm": "confirm",
            "correct": "correct",
            "reject": "reject",
            "defer": "defer",
            "needs_survey": "needs_survey",
        }.get(action)
        if decision is None:
            raise ValueError("Неизвестное действие.")
        if decision == "correct" and not (crop.strip() or disease.strip()):
            raise ValueError("Для исправления укажите культуру или признак.")
        updated = agro_store.review_observation(
            raw_id, decision, crop=crop, disease=disease, reviewer=reviewer, note=note
        )
        task = None
        if decision == "needs_survey":
            existing = next(
                (
                    task
                    for task in tasks.list_tasks(status="open", field_id=str(observation.get("field_id") or "") or None)
                    if task.get("source_kind") == "agro_observation" and task.get("source_id") == raw_id
                ),
                None,
            )
            task = existing or tasks.create_task(
                title=f"Дополнительное обследование: {observation.get('disease') or 'наблюдение'}",
                description=(
                    f"Поле: {observation.get('field_id') or 'не указано'}. "
                    f"Комментарий: {note or 'проверить наблюдение на месте'}."
                ),
                kind="survey",
                field_id=str(observation.get("field_id") or ""),
                priority=3,
                source_kind="agro_observation",
                source_id=raw_id,
            )
        return {"ok": True, "observation": updated, "task": task}
    if kind == "finding":
        parts = raw_id.rsplit(":", 1)
        if len(parts) != 2 or not parts[1].isdigit():
            raise ValueError("Некорректный идентификатор находки.")
        analysis_id, index_text = parts[0], parts[1]
        index = int(index_text)
        frame = storage.get(analysis_id)
        if frame is None:
            raise LookupError("Кадр не найден.")
        if action == "comment":
            saved = add_review_note("finding", raw_id, note, reviewer)
            return {"ok": True, "comment": saved}
        if action == "needs_survey":
            decision = "defer"
        elif action == "correct":
            decision = "error"
        elif action == "reject":
            decision = "error"
        elif action == "confirm":
            decision = "confirm"
        elif action == "defer":
            decision = "defer"
        else:
            raise ValueError("Неизвестное действие.")
        review = workspace.set_review(analysis_id, index, decision, note)
        task = None
        if action == "needs_survey":
            project_id = _project_for_analysis(analysis_id)
            field = _linked_field_for_project(project_id) if project_id else None
            existing = next(
                (
                    task
                    for task in tasks.list_tasks(status="open", project_id=project_id or None)
                    if task.get("source_kind") == "finding" and task.get("source_id") == f"{analysis_id}:{index}"
                ),
                None,
            )
            task = existing or tasks.create_task(
                title="Дополнительное обследование по кадру",
                description=(
                    f"Кадр {analysis_id}, находка #{index + 1}. "
                    f"Комментарий: {note or 'проверить на месте'}."
                ),
                kind="survey",
                field_id=str(field.get("field_id")) if field else "",
                project_id=project_id or "",
                priority=3,
                source_kind="finding",
                source_id=f"{analysis_id}:{index}",
            )
        return {"ok": True, "review": review, "task": task}
    raise ValueError("Неизвестный тип элемента очереди.")


def _project_for_analysis(analysis_id: str) -> str:
    for project in workspace.list_projects():
        detail = workspace.get_project(str(project["id"])) or {}
        for series in detail.get("series", []):
            for item in workspace.series_items(str(series["id"])):
                if item.get("analysis_id") == analysis_id:
                    return str(project["id"])
    return ""


def field_cards() -> list[dict[str, Any]]:
    fields = agro_store.list_fields()
    projects = workspace.list_projects()
    linked_projects = {str(f.get("project_id")) for f in fields if f.get("project_id")}
    cards: list[dict[str, Any]] = []
    for field in fields:
        fid = str(field["field_id"])
        observations = agro_store.list_observations(1000, fid)
        confirmed = [o for o in observations if o.get("review_status") in ("confirmed", "corrected")]
        pending = [o for o in observations if o.get("review_status") in ("pending", "deferred", "needs_survey")]
        project_id = str(field.get("project_id") or "")
        project = next((p for p in projects if str(p["id"]) == project_id), None)
        latest = observations[0] if observations else None
        latest_evidence = (
            evidence_for_observation(latest, detail=agro_store.observation_detail(str(latest["id"])) or {})
            if latest
            else None
        )
        cards.append(
            {
                "kind": "field",
                "id": fid,
                "field_id": fid,
                "project_id": project_id,
                "name": field.get("name") or "Поле",
                "crop": field.get("crop") or "",
                "season": field.get("season") or "",
                "area_ha": field.get("area_ha"),
                "soil": field.get("soil") or "",
                "notes": field.get("notes") or "",
                "is_demo": _field_is_demo(field),
                "observations_total": len(observations),
                "confirmed_problems": len(confirmed),
                "pending_review": len(pending),
                "latest_observation": (
                    {
                        "id": latest["id"],
                        "created_at": latest.get("created_at"),
                        "crop": latest.get("crop"),
                        "disease": latest.get("corrected_disease") or latest.get("disease"),
                        "review_status": latest.get("review_status"),
                        "evidence": latest_evidence,
                        "image_url": f"/api/agro/observations/{latest['id']}/image" if latest.get("image_path") else None,
                    }
                    if latest
                    else None
                ),
                "photos": project["stats"]["photos"] if project else 0,
                "series_count": project.get("series_count", 0) if project else 0,
                "project_is_demo": bool(project and project.get("name") in DEMO_PROJECT_NAMES),
                "project_stats": project["stats"] if project else None,
                "updated_at": field.get("updated_at"),
            }
        )
    for project in projects:
        pid = str(project["id"])
        if pid in linked_projects:
            continue
        is_demo = project.get("name") in DEMO_PROJECT_NAMES
        cards.append(
            {
                "kind": "project",
                "id": pid,
                "field_id": "",
                "project_id": pid,
                "name": project.get("name") or "Проект",
                "crop": "",
                "season": "",
                "area_ha": None,
                "soil": "",
                "notes": project.get("description") or "",
                "is_demo": is_demo,
                "observations_total": 0,
                "confirmed_problems": 0,
                "pending_review": int(project["stats"].get("pending_review") or 0),
                "latest_observation": None,
                "photos": int(project["stats"].get("photos") or 0),
                "series_count": project.get("series_count", 0),
                "project_is_demo": is_demo,
                "project_stats": project["stats"],
                "updated_at": project.get("created_at"),
            }
        )
    cards.sort(key=lambda c: (0 if c.get("is_demo") else 1, 0 if c.get("pending_review") else 1, -int(c.get("photos") or 0)))
    return cards


VEGETATION_KEYS = ("vegetation_fraction", "exg_mean", "vari_mean", "gli_mean", "low_vigor_fraction")


def _mean_of(values: list[Any]) -> float | None:
    numbers = [float(value) for value in values if isinstance(value, (int, float))]
    return round(sum(numbers) / len(numbers), 4) if numbers else None


def field_timeline(project: dict[str, Any] | None, observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Observations and RGB-vegetation surveys over time, without causal claims."""
    points: list[dict[str, Any]] = []
    for obs in sorted(observations, key=lambda item: str(item.get("created_at") or "")):
        confirmed = obs.get("review_status") in ("confirmed", "corrected")
        points.append(
            {
                "id": obs.get("id"),
                "date": str(obs.get("created_at") or "")[:10],
                "created_at": obs.get("created_at"),
                "crop": obs.get("corrected_crop") or obs.get("crop") or "",
                "disease": obs.get("corrected_disease") or obs.get("disease") or "",
                "review_status": obs.get("review_status") or "pending",
                "confirmed": confirmed,
                "confidence": obs.get("confidence"),
                "evidence_label": (obs.get("evidence") or {}).get("label"),
            }
        )
    changes: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for point in points:
        if not point["confirmed"]:
            continue
        label = f"{point['crop'] or 'культура не указана'} · {point['disease'] or '—'}"
        if previous is None:
            changes.append(
                {
                    "date": point["date"],
                    "kind": "first",
                    "text": f"Первое подтверждённое наблюдение: {label}.",
                }
            )
        elif label != previous["label"]:
            changes.append(
                {
                    "date": point["date"],
                    "kind": "changed",
                    "text": f"Подтверждённое состояние изменилось: «{previous['label']}» → «{label}».",
                }
            )
        previous = {"label": label, "date": point["date"]}

    series_points: list[dict[str, Any]] = []
    if project:
        for summary in project.get("series") or []:
            if str(summary.get("mode") or "") != "vegetation":
                continue
            series = workspace.get_series(str(summary["id"])) or summary
            frames = []
            for item in series.get("items") or []:
                if item.get("status") != "ready" or not item.get("analysis_id"):
                    continue
                analysis = storage.get(str(item["analysis_id"]))
                if analysis is None:
                    continue
                vegetation = analysis.vegetation if isinstance(analysis.vegetation, dict) else {}
                quality = vegetation.get("quality") if isinstance(vegetation.get("quality"), dict) else analysis.quality
                quality = quality if isinstance(quality, dict) else {}
                values = {
                    key: vegetation.get(key)
                    for key in VEGETATION_KEYS
                    if isinstance(vegetation.get(key), (int, float))
                }
                if not values:
                    continue
                frames.append(
                    {
                        "values": values,
                        "quality": {
                            "score": quality.get("score"),
                            "brightness": quality.get("brightness"),
                            "contrast": quality.get("contrast"),
                        },
                    }
                )
            if not frames:
                continue
            means = {
                key: _mean_of([(frame["values"] or {}).get(key) for frame in frames])
                for key in VEGETATION_KEYS
            }
            series_points.append(
                {
                    "series_id": series.get("id"),
                    "name": series.get("name") or "Съёмка",
                    "date": str(series.get("captured_at") or series.get("created_at") or "")[:10],
                    "location": series.get("location") or "",
                    "frames": len(frames),
                    "means": means,
                    "quality": {
                        "score_mean": _mean_of([frame["quality"].get("score") for frame in frames]),
                        "brightness_mean": _mean_of([frame["quality"].get("brightness") for frame in frames]),
                        "contrast_mean": _mean_of([frame["quality"].get("contrast") for frame in frames]),
                    },
                }
            )
    series_points.sort(key=lambda item: (item["date"], str(item.get("name") or "")))
    for index, current in enumerate(series_points):
        if index == 0:
            continue
        prior = series_points[index - 1]
        deltas: dict[str, float | None] = {}
        for key in VEGETATION_KEYS:
            a, b = prior["means"].get(key), current["means"].get(key)
            deltas[key] = round(float(b) - float(a), 4) if a is not None and b is not None else None
        warnings: list[str] = []
        brightness_a, brightness_b = prior["quality"].get("brightness_mean"), current["quality"].get("brightness_mean")
        if (
            isinstance(brightness_a, (int, float))
            and isinstance(brightness_b, (int, float))
            and brightness_a > 0
            and abs(brightness_b - brightness_a) / brightness_a > 0.15
        ):
            warnings.append("средняя яркость кадров различается более чем на 15% — сравнение долей и индексов ненадёжно")
        contrast_a, contrast_b = prior["quality"].get("contrast_mean"), current["quality"].get("contrast_mean")
        if (
            isinstance(contrast_a, (int, float))
            and isinstance(contrast_b, (int, float))
            and contrast_a > 0
            and abs(contrast_b - contrast_a) / contrast_a > 0.25
        ):
            warnings.append("контраст кадров различается более чем на 25% — возможны другие условия съёмки")
        if prior.get("location") and current.get("location") and prior["location"] != current["location"]:
            warnings.append("съёмки сделаны в разных местах — сравнивайте только при одинаковом ракурсе и освещении")
        current["change_from_previous"] = {
            "series_id": prior["series_id"],
            "date": prior["date"],
            "deltas": deltas,
            "comparable": not warnings,
            "warnings": warnings,
        }
    return {
        "observations": points,
        "confirmed_changes": changes,
        "series": series_points,
        "notes": [
            "Показаны зафиксированные значения и решения специалиста; причины изменений по одним снимкам не устанавливаются.",
            "RGB-индексы (ExG/VARI/GLI) сравнимы только при одинаковом освещении, камере и ракурсе; это не NDVI и не мультиспектральные данные.",
        ],
    }


def field_detail(field_id: str) -> dict[str, Any] | None:
    field = agro_store.get_field(field_id)
    if field is None:
        return None
    observations_raw = agro_store.list_observations(1000, field_id)
    observations = []
    for row in observations_raw:
        detail = agro_store.observation_detail(str(row["id"])) or {}
        item = {**row, **{k: detail.get(k) for k in ("payload", "review_note") if k in detail}}
        item["evidence"] = evidence_for_observation(row, detail=detail)
        item["history"] = detail.get("history") or []
        item["image_url"] = f"/api/agro/observations/{row['id']}/image" if row.get("image_path") else None
        observations.append(item)
    confirmed = [o for o in observations if o.get("review_status") in ("confirmed", "corrected")]
    pending = [o for o in observations if o.get("review_status") in ("pending", "deferred", "needs_survey")]
    project_id = str(field.get("project_id") or "")
    project = workspace.get_project(project_id) if project_id else None
    field_tasks = tasks.list_tasks(field_id=field_id, limit=100)
    econ = economics.calculate_field(field, field_id=field_id)
    queue = review_queue(limit=100, field_id=field_id, include_demo=True)
    return {
        "field": field,
        "is_demo": _field_is_demo(field),
        "observations": observations,
        "stats": {
            "observations_total": len(observations),
            "confirmed": len(confirmed),
            "pending": len(pending),
            "corrected": sum(1 for o in observations if o.get("review_status") == "corrected"),
            "rejected": sum(1 for o in observations if o.get("review_status") == "rejected"),
            "series": project.get("series_count", 0) if project else 0,
            "photos": int(project["stats"].get("photos") or 0) if project else 0,
        },
        "latest_confirmed": next(
            (
                {
                    "id": o["id"],
                    "crop": o.get("corrected_crop") or o.get("crop"),
                    "disease": o.get("corrected_disease") or o.get("disease"),
                    "reviewed_at": o.get("reviewed_at"),
                    "reviewer": o.get("reviewer"),
                }
                for o in observations
                if o.get("review_status") in ("confirmed", "corrected")
            ),
            None,
        ),
        "project_id": project_id,
        "project": project,
        "tasks": field_tasks,
        "economics": econ,
        "queue": queue,
        "timeline": field_timeline(project, observations),
        "reports": {
            "field_pdf": f"/api/intelligence/reports/field/{field_id}.pdf",
            "field_csv": f"/api/intelligence/reports/field/{field_id}.csv",
            "timeline_csv": f"/api/intelligence/reports/field/{field_id}/timeline.csv",
            "economics_pdf": f"/api/intelligence/reports/economics/{field_id}.pdf",
            "economics_csv": f"/api/intelligence/reports/economics/{field_id}.csv",
            "legacy_passport_pdf": f"/api/agro/fields/{field_id}/report.pdf",
        },
    }


def _report_history(limit: int = 8) -> list[dict[str, Any]]:
    folder = _data_dir() / "reports"
    items: list[dict[str, Any]] = []
    if not folder.exists():
        return items
    for path in sorted(
        (entry for entry in folder.iterdir() if entry.is_dir() and entry.name.startswith("RPT-")),
        key=lambda p: p.name,
        reverse=True,
    )[:limit]:
        data_path = path / "kardon-report.json"
        if not data_path.exists():
            continue
        try:
            data = json.loads(data_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        frames = data.get("frames") or []
        items.append(
            {
                "report_id": path.name,
                "title": data.get("title") or "Отчёт",
                "generated_at": data.get("generated_at") or "",
                "frames": len(frames),
                "findings": sum(len(frame.get("detections") or []) for frame in frames),
                "pdf_url": f"/api/reports/{path.name}/pdf",
                "signed": (path / "kardon-report.sig").exists(),
            }
        )
    return items


def overview(limit: int = 8) -> dict[str, Any]:
    cards = field_cards()
    queue = review_queue(limit=max(limit, 20))
    fields = agro_store.list_fields()
    observations = agro_store.list_observations(1000)
    confirmed = [o for o in observations if o.get("review_status") in ("confirmed", "corrected")]
    projects = workspace.list_projects()
    try:
        org = organization.load(_data_dir())
    except Exception:  # noqa: BLE001
        org = {"name": "", "unit": "", "footer": "", "logo": ""}
    fields_by_id = {str(f["field_id"]): f for f in fields}
    real_observations = [
        obs
        for obs in observations
        if not (fields_by_id.get(str(obs.get("field_id") or "")) and _field_is_demo(fields_by_id[str(obs["field_id"])]))
    ]
    recent_obs = []
    for obs in real_observations[:limit]:
        evidence = evidence_for_observation(
            obs, detail=agro_store.observation_detail(str(obs["id"])) or {}
        )
        recent_obs.append(
            {
                "id": obs["id"],
                "created_at": obs.get("created_at"),
                "crop": obs.get("crop"),
                "disease": obs.get("corrected_disease") or obs.get("disease"),
                "field_id": obs.get("field_id") or "",
                "field_name": next(
                    (f["name"] for f in fields if f.get("field_id") == obs.get("field_id")),
                    "Без привязки к полю",
                ),
                "review_status": obs.get("review_status"),
                "confidence": obs.get("confidence"),
                "evidence": evidence,
                "image_url": f"/api/agro/observations/{obs['id']}/image" if obs.get("image_path") else None,
            }
        )
    open_tasks = tasks.list_tasks(status="open", limit=limit)
    reports = _report_history(limit)
    real_fields = [c for c in cards if c["kind"] == "field" and not c.get("is_demo")]
    demo_cards = [c for c in cards if c.get("is_demo")]
    return {
        "organization": org,
        "counts": {
            "fields": len(fields),
            "real_fields": len(real_fields),
            "projects": len(projects),
            "demo_projects": len([p for p in projects if p.get("name") in DEMO_PROJECT_NAMES]),
            "area_ha": round(sum(float(f.get("area_ha") or 0) for f in fields), 2),
            "observations": len(real_observations),
            "confirmed": len([
                obs for obs in confirmed
                if not (fields_by_id.get(str(obs.get("field_id") or "")) and _field_is_demo(fields_by_id[str(obs["field_id"])]))
            ]),
            "pending_review": queue["total"],
            "queue_high": queue["counts"]["high"],
            "reports": len(reports),
            "tasks_open": len(open_tasks),
        },
        "fields": [c for c in cards if not c.get("is_demo")][:limit],
        "demo": demo_cards[:limit],
        "attention": queue["items"][:limit],
        "queue_counts": queue["counts"],
        "recent_observations": recent_obs,
        "recent_reports": reports,
        "tasks": open_tasks,
    }


def learning_summary() -> dict[str, Any]:
    observations = agro_store.list_observations(2000)
    by_status: dict[str, int] = {}
    for obs in observations:
        key = str(obs.get("review_status") or "pending")
        by_status[key] = by_status.get(key, 0) + 1
    corrected = [o for o in observations if o.get("review_status") == "corrected"]
    confirmed = [o for o in observations if o.get("review_status") == "confirmed"]
    pending_low = [
        o for o in observations
        if o.get("review_status") not in ("confirmed", "corrected", "rejected")
        and float(o.get("confidence") or 0) < 0.55
    ]
    hashes: dict[str, list[str]] = {}
    for obs in observations:
        hashes.setdefault(str(obs.get("image_sha256") or ""), []).append(str(obs["id"]))
    duplicates = [
        {"sha256": digest, "observations": ids}
        for digest, ids in hashes.items()
        if digest and len(ids) > 1
    ]
    return {
        "counts": {
            "total": len(observations),
            "confirmed": by_status.get("confirmed", 0),
            "corrected": by_status.get("corrected", 0),
            "rejected": by_status.get("rejected", 0),
            "pending": by_status.get("pending", 0),
            "deferred": by_status.get("deferred", 0) + by_status.get("needs_survey", 0),
            "exportable": len(confirmed) + len(corrected),
            "low_confidence_pending": len(pending_low),
            "duplicate_groups": len(duplicates),
        },
        "by_status": by_status,
        "recent_corrected": corrected[:12],
        "duplicates": duplicates[:12],
        "exports": {
            "jsonl": "/api/agro/training/export?format=jsonl",
            "csv": "/api/agro/training/export?format=csv",
        },
        "split_policy": (
            "Подтверждённые и исправленные метки хранятся отдельно от исходных прогнозов. "
            "Дообучение не запускается автоматически; экспорт предназначен для контролируемого "
            "обучения с фиксированным разделением train/eval."
        ),
        "reference": "Принципы cleanlab/FiftyOne/CVAT: отдельные исправленные метки, поиск дублей по SHA-256, аудит низкой уверенности.",
    }
