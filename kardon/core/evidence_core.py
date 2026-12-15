"""KARDON Evidence: transparent, model-grounded evidence assessment.

Combines image quality, calibrated confidence, model applicability, data
provenance, algorithm version, observation history and specialist review into
one explanation that a user can inspect. Nothing here turns a model prediction
into a confirmed diagnosis, and confidence thresholds are always reported
together with measured test coverage/accuracy, not as universal guarantees.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kardon.core import calibration as calibration_tools

ROOT = Path(__file__).resolve().parents[2]
MODELS_ROOT = ROOT / "models" / "agro"

THRESHOLD_NOTE = (
    "Порог уверенности — правило интерфейса, а не доказанная гарантия. "
    "Он выбран по таблице selective classification на валидации/тесте; "
    "фактическая точность в полосе уверенности указана ниже."
)


def _model_dir(model_id: str) -> Path:
    return MODELS_ROOT / model_id


def load_calibration(model_id: str | None) -> dict[str, Any] | None:
    if not model_id:
        return None
    path = _model_dir(model_id) / "calibration.json"
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw.get("temperature"), (int, float)):
        return None
    return raw


def load_model_metrics(model_id: str | None) -> dict[str, Any] | None:
    if not model_id:
        return None
    path = _model_dir(model_id) / "metrics.json"
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def model_domain(model_id: str | None, metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    name = str(model_id or "").lower()
    dataset = str((metrics or {}).get("dataset") or "").lower()
    if "plantdoc" in name or "plantdoc" in dataset:
        clean = "clean" in name or "clean" in dataset
        return {
            "kind": "field_leaf",
            "label": "Полевые фото листьев (PlantDoc)",
            "dataset": (metrics or {}).get("dataset") or "PlantDoc",
            "clean_protocol": clean,
            "intended": "Отдельные листья/растения на полевых фото, 27 классов болезней и здоровых листьев.",
            "not_intended": "Не предназначена для других культур, массовых поражений всего поля, лабораторных снимков с другим фоном и не является диагнозом.",
        }
    if "plantvillage" in name or "plantvillage" in dataset:
        return {
            "kind": "lab_leaf",
            "label": "Лабораторные фото листьев (PlantVillage)",
            "dataset": (metrics or {}).get("dataset") or "PlantVillage",
            "clean_protocol": False,
            "intended": "Снимки отдельных листьев на однородном фоне (лаборатория/теплица), 38 классов.",
            "not_intended": "Полевые фото с пёстрым фоном: доменный разрыв велик, результат требует особо внимательной проверки.",
        }
    return {
        "kind": "unknown",
        "label": "Неизвестная модель",
        "dataset": (metrics or {}).get("dataset") or "не указан",
        "clean_protocol": False,
        "intended": "Назначение модели не описано.",
        "not_intended": "Не применяйте результат без проверки.",
    }


def risk_coverage_summary(calibration: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return stored test risk/coverage tables; never invents missing data."""
    if not calibration:
        return None
    test = calibration.get("test") or {}
    if not isinstance(test, dict):
        return None
    return {
        "dataset": calibration.get("dataset") or "plantdoc",
        "test_images": test.get("test_images"),
        "accuracy": test.get("accuracy"),
        "accuracy_ci95": test.get("accuracy_ci95"),
        "errors": test.get("errors"),
        "temperature": calibration.get("temperature"),
        "calibrated_on": calibration.get("fitted_on"),
        "selective": test.get("selective") or [],
        "risk_coverage": test.get("risk_coverage") or [],
        "band_accuracy": test.get("band_accuracy") or [],
        "note": THRESHOLD_NOTE,
        "caveat": (
            "Таблица измерена на независимом тестовом наборе той же модели и домена. "
            "На ваших снимках с другим освещением, камерой и культурами покрытие и риск могут отличаться."
        ),
    }


def applicability(
    model_id: str | None,
    *,
    quality: dict[str, Any] | None = None,
    calibration: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    field_context: bool = False,
) -> dict[str, Any]:
    domain = model_domain(model_id, metrics)
    reasons: list[str] = []
    status = "applicable"
    if calibration is None:
        status = "limited"
        reasons.append("У модели нет калибровки уверенности: softmax может быть завышен.")
    if domain["kind"] == "lab_leaf" and field_context:
        status = "limited"
        reasons.append("Лабораторная модель применяется к полевому снимку: возможен доменный разрыв.")
    q_status = str((quality or {}).get("status") or "")
    q_usable = (quality or {}).get("usable")
    if q_status in ("soft", "dark", "bright", "flat") or q_usable is False:
        status = "limited"
        advice = (quality or {}).get("advice") or "Кадр низкого качества."
        reasons.append(f"Качество снимка ограничивает применимость: {advice}")
    if status == "applicable":
        reasons.append("Модель и качество кадра соответствуют заявленному домену применения.")
    return {
        "status": status,
        "label": "Применимо" if status == "applicable" else "Ограниченно применимо",
        "domain": domain,
        "reasons": reasons,
        "note": domain["not_intended"],
    }


def assess_prediction(
    *,
    model_id: str | None,
    confidence: float | None,
    raw_confidence: float | None = None,
    calibration: dict[str, Any] | None = None,
    quality: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    field_context: bool = False,
    provenance: dict[str, Any] | None = None,
    history: list[dict[str, Any]] | None = None,
    review: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compose evidence for one prediction without hiding uncertainty."""
    calibration = calibration if calibration is not None else load_calibration(model_id)
    metrics = metrics if metrics is not None else load_model_metrics(model_id)
    if confidence is None:
        guidance = None
    else:
        guidance = calibration_tools.guidance(
            confidence, calibrated=calibration is not None, calibration=calibration
        )
    apply = applicability(
        model_id,
        quality=quality,
        calibration=calibration,
        metrics=metrics,
        field_context=field_context,
    )
    review = review or {}
    review_status = str(review.get("status") or "pending")
    confirmed = review_status in ("confirmed", "corrected")
    reasons: list[str] = []
    if guidance:
        reasons.extend([guidance["title"], guidance["summary"]])
    else:
        reasons.append("Числовая уверенность модели отсутствует.")
    reasons.extend(apply["reasons"])
    if confirmed:
        reasons.append("Специалист подтвердил или исправил результат.")
    else:
        reasons.append("Результат ещё не подтверждён специалистом.")
    if confirmed and (quality or {}).get("status") == "ok":
        state = "confirmed"
        label = "Подтверждено специалистом" if review_status == "confirmed" else "Исправлено специалистом"
    elif (quality or {}).get("usable") is False or not guidance:
        state = "insufficient_data"
        label = "Недостаточно данных"
    elif apply["status"] == "limited":
        state = "model_assumption"
        label = "Предположение модели · ограниченно применимо"
    else:
        state = "model_assumption"
        label = "Предположение модели"
    if guidance and guidance.get("empirical"):
        empirical = guidance["empirical"]
        reasons.append(
            f"На независимом тесте в полосе «{guidance['title']}» точность "
            f"{round(float(empirical.get('accuracy') or 0) * 100)}% "
            f"({empirical.get('images')} фото, покрытие {round(float(empirical.get('coverage') or 0) * 100)}%)."
        )
    recommended = (
        "Проверьте запись специалистом: снимок уже подтверждён."
        if confirmed
        else "Проверьте снимок вручную и подтвердите, исправьте или отклоните результат."
        if apply["status"] == "applicable"
        else "Переснимите/проверьте качество и условия съёмки; результат нельзя использовать без проверки специалистом."
    )
    return {
        "state": state,
        "label": label,
        "reasons": reasons,
        "recommended_action": recommended,
        "confidence": {
            "value": confidence,
            "raw": raw_confidence,
            "calibrated": calibration is not None,
            "guidance": guidance,
            "threshold_note": THRESHOLD_NOTE,
            "risk_coverage": risk_coverage_summary(calibration),
        },
        "quality": {
            "status": (quality or {}).get("status") or "unknown",
            "score": (quality or {}).get("score"),
            "usable": (quality or {}).get("usable"),
            "advice": (quality or {}).get("advice") or "Качество исходника не оценено.",
        },
        "applicability": apply,
        "provenance": {
            "model_id": model_id or "—",
            "dataset": metrics.get("dataset") if metrics else None,
            "manifest": metrics.get("manifest") if metrics else None,
            "manifest_digest": metrics.get("manifest_digest") if metrics else None,
            "algorithm_version": (provenance or {}).get("algorithm_version") or "kardon.leaf-diagnosis/1",
            "image_sha256": (provenance or {}).get("sha256") or "",
            "source": (provenance or {}).get("source") or "",
            "created_at": (provenance or {}).get("created_at") or "",
        },
        "review": {
            "status": review_status,
            "reviewer": review.get("reviewer") or "",
            "reviewed_at": review.get("reviewed_at") or "",
            "note": review.get("note") or "",
            "corrected": review.get("corrected") or None,
            "history_entries": len(history or []),
        },
        "specialist_review_required": True,
    }


LIMITATIONS = [
    "KARDON Evidence не заменяет проверку специалистом и не выдаёт предположение модели за диагноз.",
    "Калибровка уверенности переносится на новые условия ограниченно: другое освещение, камера и культуры могут изменить ECE.",
    "Таблицы покрытия и риска относятся к независимому тесту той же модели и домена, а не к произвольному полю.",
    "Порог уверенности — правило интерфейса; фактическая точность в полосе зависит от данных.",
]
