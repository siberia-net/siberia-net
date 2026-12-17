"""Transparent field economics: measured inputs vs editable assumptions.

All money values are in rubles, area in hectares, time in hours. The module
never claims guaranteed payback or yield growth: scenario loss ranges are
explicit assumptions shown next to the measured facts.
"""

from __future__ import annotations

import json
import math
from typing import Any

from kardon.agro import store as agro_store
from kardon.core import workspace

SETTINGS_KEY = "economics.assumptions.v1"

DEFAULT_ASSUMPTIONS: dict[str, float] = {
    "labor_rate_rub_h": 600.0,
    "field_hours_per_survey": 1.5,
    "travel_hours_per_survey": 1.0,
    "travel_cost_rub_per_survey": 800.0,
    "manual_processing_hours_per_survey": 2.0,
    "kardon_processing_hours_per_survey": 0.3,
    "kardon_cost_rub_per_field": 0.0,
    "planned_cost_rub": 0.0,
    "market_price_rub_t": 15000.0,
    "expected_yield_t_ha": 4.0,
    "loss_pct_conservative": 1.0,
    "loss_pct_base": 3.0,
    "loss_pct_optimistic": 6.0,
    "response_effectiveness_pct": 50.0,
}

ASSUMPTION_LABELS = {
    "labor_rate_rub_h": "Ставка труда, ₽/ч",
    "field_hours_per_survey": "Полевые часы на обследование, ч",
    "travel_hours_per_survey": "Дорога на обследование, ч",
    "travel_cost_rub_per_survey": "Транспортные расходы на обследование, ₽",
    "manual_processing_hours_per_survey": "Ручной разбор материалов, ч/обследование",
    "kardon_processing_hours_per_survey": "Обработка в KARDON, ч/обследование",
    "kardon_cost_rub_per_field": "Стоимость KARDON на поле, ₽ (лицензия/амортизация)",
    "planned_cost_rub": "Плановый бюджет поля, ₽",
    "market_price_rub_t": "Цена продукции, ₽/т",
    "expected_yield_t_ha": "Ожидаемая урожайность, т/га",
    "loss_pct_conservative": "Потери без мониторинга — консервативно, %",
    "loss_pct_base": "Потери без мониторинга — базово, %",
    "loss_pct_optimistic": "Потери без мониторинга — оптимистично, %",
    "response_effectiveness_pct": "Доля потерь, которую предотвращает своевременная реакция, %",
}

LIMITATIONS = [
    "Измеренные данные: площадь поля, число обследований, наблюдений и подтверждённых находок, записи обслуживания техники.",
    "Ставки, часы, цена продукции, урожайность и проценты потерь — редактируемые предположения, а не гарантия.",
    "Сценарии потерь показывают порядок величины; полевые испытания нужны для подтверждения эффекта.",
    "Записи обслуживания техники в KARDON не привязаны к конкретному полю и показаны как измеренный контекст хозяйства.",
]

SENSITIVITY_METRICS = {
    "survey_cost": "Стоимость обследований поля, ₽",
    "cost_per_ha": "Стоимость обследований на гектар, ₽/га",
    "prevented_base": "Предотвратимые потери, базовый сценарий, ₽",
    "net_benefit": "Условная выгода: предотвратимые потери минус стоимость обследований, ₽",
}

SENSITIVITY_AXES = {
    "labor_rate_rub_h": "Ставка труда, ₽/ч",
    "field_hours_per_survey": "Полевые часы на обследование, ч",
    "travel_hours_per_survey": "Дорога на обследование, ч",
    "travel_cost_rub_per_survey": "Транспорт на обследование, ₽",
    "kardon_processing_hours_per_survey": "Обработка в KARDON, ч/обследование",
    "kardon_cost_rub_per_field": "Стоимость KARDON на поле, ₽",
    "market_price_rub_t": "Цена продукции, ₽/т",
    "expected_yield_t_ha": "Ожидаемая урожайность, т/га",
    "loss_pct_base": "Потери без мониторинга — базово, %",
    "response_effectiveness_pct": "Доля предотвращаемых потерь, %",
}


def _load_store() -> dict[str, Any]:
    try:
        raw = workspace.get_setting(SETTINGS_KEY, "")
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return {"global": parsed.get("global", {}), "fields": parsed.get("fields", {})}
    except (ValueError, TypeError):
        pass
    return {"global": {}, "fields": {}}


def _save_store(store: dict[str, Any]) -> None:
    workspace.set_setting(SETTINGS_KEY, json.dumps(store, ensure_ascii=False))


def _clean_overrides(values: dict[str, Any] | None) -> dict[str, float]:
    cleaned: dict[str, float] = {}
    for key, raw in (values or {}).items():
        if key not in DEFAULT_ASSUMPTIONS or raw is None or raw == "":
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value):
            continue
        if value < 0:
            continue
        if key.endswith("_pct") and value > 100:
            continue
        cleaned[key] = value
    return cleaned


def get_assumptions(field_id: str | None = None) -> dict[str, float]:
    store = _load_store()
    merged = {**DEFAULT_ASSUMPTIONS}
    merged.update(_clean_overrides(store.get("global")))
    if field_id:
        merged.update(_clean_overrides((store.get("fields") or {}).get(field_id)))
    return merged


def save_assumptions(
    values: dict[str, Any], *, field_id: str | None = None
) -> dict[str, float]:
    store = _load_store()
    cleaned = _clean_overrides(values)
    if field_id:
        fields = dict(store.get("fields") or {})
        fields[field_id] = {**(fields.get(field_id) or {}), **cleaned}
        store["fields"] = fields
    else:
        store["global"] = {**(store.get("global") or {}), **cleaned}
    _save_store(store)
    return get_assumptions(field_id)


def _service_totals() -> dict[str, float]:
    equipment = agro_store.list_equipment()
    service_count = 0
    cost = 0.0
    hours = 0.0
    for item in equipment:
        for row in agro_store.list_service(str(item["equipment_id"]), 500):
            service_count += 1
            cost += float(row.get("cost") or 0)
            hours += float(row.get("hours") or 0)
    return {
        "service_cost_total": round(cost, 2),
        "service_hours_total": round(hours, 2),
        "service_records": service_count,
        "equipment_count": len(equipment),
    }


def _surveys_for_field(field: dict[str, Any], observations: list[dict[str, Any]]) -> int:
    project_id = str(field.get("project_id") or "")
    if project_id:
        try:
            project = workspace.get_project(project_id)
            if project is not None:
                return len(project.get("series", []))
        except Exception:  # noqa: BLE001 - a missing project should not break costing
            pass
    days = {str(item.get("created_at") or "")[:10] for item in observations if item.get("created_at")}
    return len(days)


def resolve_field(field_id: str) -> dict[str, Any] | None:
    """Resolve an agro field or a platform field for economics calculations.

    Agro 2.0 fields live in ``agro_fields``; platform fields live in
    ``platform_fields``. Economics formulas are shared; only the field lookup
    and observation adaptor differ so demo and real enterprise data stay in
    their own tables.
    """

    field = agro_store.get_field(field_id)
    if field is not None:
        return field
    try:
        from kardon.core import platform as platform_store

        row = platform_store.get_field(field_id)
    except Exception:  # noqa: BLE001 - platform tables may be absent in isolated agro tests
        return None
    if row is None:
        return None
    return {
        "field_id": str(row.get("id") or field_id),
        "name": row.get("name") or "",
        "crop": row.get("crop") or "",
        "season": row.get("season") or "",
        "area_ha": float(row.get("area_ha") or 0),
        "project_id": "",
        "enterprise_id": str(row.get("enterprise_id") or ""),
        "_source": "platform",
    }


def _observations_for(field: dict[str, Any], fid: str) -> list[dict[str, Any]]:
    if field.get("_source") == "platform":
        try:
            from kardon.core import platform as platform_store

            rows = platform_store.list_observations(
                str(field.get("enterprise_id") or ""), field_id=fid, limit=1000
            )
        except Exception:  # noqa: BLE001
            rows = []
        return [
            {
                "id": row.get("id"),
                "created_at": row.get("created_at") or row.get("observed_at") or "",
                "review_status": row.get("review_status") or "pending",
                "field_id": fid,
            }
            for row in rows
        ]
    return agro_store.list_observations(1000, fid or None)


def _context(field: dict[str, Any], fid: str) -> dict[str, Any]:
    observations = _observations_for(field, fid)
    surveys = _surveys_for_field(field, observations)
    service = _service_totals()
    assumptions = get_assumptions(fid or None)
    return {
        "observations": observations,
        "surveys": surveys,
        "service": service,
        "assumptions": assumptions,
    }


def _compute(field: dict[str, Any], fid: str, assumptions: dict[str, float], context: dict[str, Any]) -> dict[str, Any]:
    observations = context["observations"]
    surveys = context["surveys"]
    service = context["service"]
    area = max(0.0, float(field.get("area_ha") or 0))
    confirmed = [o for o in observations if o.get("review_status") in ("confirmed", "corrected")]
    pending = [o for o in observations if o.get("review_status") in ("pending", "deferred", "needs_survey")]
    corrected = [o for o in observations if o.get("review_status") == "corrected"]
    rejected = [o for o in observations if o.get("review_status") == "rejected"]

    labor_rate = assumptions["labor_rate_rub_h"]
    field_hours = assumptions["field_hours_per_survey"]
    travel_hours = assumptions["travel_hours_per_survey"]
    travel_cost = assumptions["travel_cost_rub_per_survey"]
    manual_hours = assumptions["manual_processing_hours_per_survey"]
    kardon_hours = assumptions["kardon_processing_hours_per_survey"]
    kardon_cost = assumptions["kardon_cost_rub_per_field"]
    planned = assumptions["planned_cost_rub"]

    field_labor = field_hours * labor_rate * surveys
    travel_labor = travel_hours * labor_rate * surveys
    survey_labor = field_labor + travel_labor
    survey_travel = travel_cost * surveys
    processing_labor = kardon_hours * labor_rate * surveys
    manual_processing_cost = manual_hours * labor_rate * surveys
    actual_cost = survey_labor + survey_travel + processing_labor + kardon_cost
    baseline_cost = survey_labor + survey_travel + manual_processing_cost
    saved_hours = max(0.0, manual_hours - kardon_hours) * surveys
    saved_rub = saved_hours * labor_rate - kardon_cost
    before_hours_per_survey = field_hours + travel_hours + manual_hours
    after_hours_per_survey = field_hours + travel_hours + kardon_hours
    before_cost_per_survey = before_hours_per_survey * labor_rate + travel_cost
    after_cost_per_survey = after_hours_per_survey * labor_rate + travel_cost
    per_ha = (actual_cost / area) if area else None
    budget_delta = (actual_cost - planned) if planned > 0 else None

    price = assumptions["market_price_rub_t"]
    yield_t_ha = assumptions["expected_yield_t_ha"]
    response = assumptions["response_effectiveness_pct"] / 100.0
    gross_value = area * yield_t_ha * price
    scenarios = []
    for key, label, note in (
        ("loss_pct_conservative", "Консервативный", "минимальная оценка потерь"),
        ("loss_pct_base", "Базовый", "рабочее допущение для планирования"),
        ("loss_pct_optimistic", "Оптимистичный", "верхняя граница сценария"),
    ):
        loss_pct = assumptions[key]
        potential = gross_value * loss_pct / 100.0
        scenarios.append(
            {
                "id": key.replace("loss_pct_", ""),
                "label": label,
                "note": note,
                "loss_pct": loss_pct,
                "potential_loss_rub": round(potential, 2),
                "prevented_loss_rub": round(potential * response, 2),
                "response_effectiveness_pct": assumptions["response_effectiveness_pct"],
            }
        )

    assumptions_meta = [
        {
            "key": key,
            "label": ASSUMPTION_LABELS.get(key, key),
            "value": assumptions[key],
            "kind": "assumption",
        }
        for key in DEFAULT_ASSUMPTIONS
    ]
    return {
        "field": {
            "field_id": fid,
            "name": field.get("name", ""),
            "crop": field.get("crop", ""),
            "season": field.get("season", ""),
            "area_ha": area,
            "project_id": field.get("project_id", ""),
        },
        "measured": {
            "area_ha": area,
            "surveys": surveys,
            "observations_total": len(observations),
            "observations_confirmed": len(confirmed),
            "observations_pending": len(pending),
            "observations_corrected": len(corrected),
            "observations_rejected": len(rejected),
            **service,
        },
        "assumptions": assumptions,
        "assumption_labels": ASSUMPTION_LABELS,
        "assumptions_meta": assumptions_meta,
        "survey_cost": {
            "field_labor_rub": round(field_labor, 2),
            "travel_labor_rub": round(travel_labor, 2),
            "labor_rub": round(survey_labor, 2),
            "travel_rub": round(survey_travel, 2),
            "processing_rub": round(processing_labor, 2),
            "kardon_rub": round(kardon_cost, 2),
            "total_rub": round(actual_cost, 2),
            "per_ha_rub": round(per_ha, 2) if per_ha is not None else None,
            "per_survey_rub": round(actual_cost / surveys, 2) if surveys else None,
        },
        "baseline": {
            "manual_processing_hours_per_survey": manual_hours,
            "manual_processing_cost_rub": round(manual_processing_cost, 2),
            "total_rub": round(baseline_cost, 2),
            "per_ha_rub": round(baseline_cost / area, 2) if area else None,
        },
        "efficiency": {
            "manual_hours_total": round(manual_hours * surveys, 2),
            "kardon_hours_total": round(kardon_hours * surveys, 2),
            "saved_hours": round(saved_hours, 2),
            "saved_hours_per_survey": round(max(0.0, manual_hours - kardon_hours), 2),
            "saved_rub": round(saved_rub, 2),
            "saved_per_ha_rub": round(saved_rub / area, 2) if area else None,
            "known_savings": saved_rub >= 0 and surveys > 0,
        },
        "per_survey": {
            "before_hours": round(before_hours_per_survey, 2),
            "after_hours": round(after_hours_per_survey, 2),
            "before_cost_rub": round(before_cost_per_survey, 2),
            "after_cost_rub": round(after_cost_per_survey, 2),
            "time_delta_hours": round(before_hours_per_survey - after_hours_per_survey, 2),
            "process_savings_rub": round(before_cost_per_survey - after_cost_per_survey, 2),
            "field_software_cost_rub": round(kardon_cost, 2),
        },
        "plan_vs_actual": {
            "planned_cost_rub": planned,
            "actual_cost_rub": round(actual_cost, 2),
            "delta_rub": round(budget_delta, 2) if budget_delta is not None else None,
            "available": planned > 0,
        },
        "loss_scenarios": scenarios,
        "measured_service": service,
        "limitations": LIMITATIONS,
    }


def calculate_field(field: dict[str, Any], *, field_id: str | None = None) -> dict[str, Any]:
    fid = str(field.get("field_id") or field_id or "")
    context = _context(field, fid)
    return _compute(field, fid, context["assumptions"], context)


def field_economics(field_id: str) -> dict[str, Any] | None:
    field = resolve_field(field_id)
    if field is None:
        return None
    return calculate_field(field, field_id=field_id)


def _sensitivity_range(key: str, base: float) -> tuple[float, float]:
    if key in {"loss_pct_conservative", "loss_pct_base", "loss_pct_optimistic"}:
        low = max(0.0, base * 0.2)
        high = min(100.0, max(base * 3.0, 5.0))
        return low, high
    if key == "response_effectiveness_pct":
        return max(0.0, base * 0.4), min(100.0, max(base * 1.6, 20.0))
    if key == "kardon_cost_rub_per_field":
        return 0.0, max(base * 2.0, 20000.0)
    if key == "travel_cost_rub_per_survey":
        return 0.0, max(base * 2.0, 1600.0)
    if base <= 0:
        return 0.0, 1.0
    return base * 0.5, base * 1.5


def sensitivity(
    field_id: str,
    *,
    x_key: str,
    y_key: str,
    metric: str = "survey_cost",
    steps: int = 13,
) -> dict[str, Any] | None:
    """Two-factor sensitivity grid computed by the same economics formulas."""
    if x_key not in SENSITIVITY_AXES or y_key not in SENSITIVITY_AXES:
        raise ValueError("Неизвестный параметр чувствительности.")
    if metric not in SENSITIVITY_METRICS:
        raise ValueError("Неизвестный показатель чувствительности.")
    if x_key == y_key:
        raise ValueError("Выберите два разных параметра.")
    field = resolve_field(field_id)
    if field is None:
        return None
    fid = str(field.get("field_id") or field_id)
    context = _context(field, fid)
    base_assumptions = context["assumptions"]
    steps = max(5, min(25, int(steps)))
    x_low, x_high = _sensitivity_range(x_key, base_assumptions[x_key])
    y_low, y_high = _sensitivity_range(y_key, base_assumptions[y_key])

    def linspace(low: float, high: float, count: int) -> list[float]:
        if count <= 1 or high == low:
            return [round(low, 4)] * count
        return [round(low + (high - low) * index / (count - 1), 4) for index in range(count)]

    x_values = linspace(x_low, x_high, steps)
    y_values = linspace(y_low, y_high, steps)
    grid: list[list[float]] = []
    for y_value in y_values:
        row: list[float] = []
        for x_value in x_values:
            assumptions = {**base_assumptions, x_key: x_value, y_key: y_value}
            computed = _compute(field, fid, assumptions, context)
            if metric == "survey_cost":
                value = computed["survey_cost"]["total_rub"]
            elif metric == "cost_per_ha":
                value = computed["survey_cost"]["per_ha_rub"] or 0.0
            elif metric == "prevented_base":
                base = next(item for item in computed["loss_scenarios"] if item["id"] == "base")
                value = base["prevented_loss_rub"]
            else:
                base = next(item for item in computed["loss_scenarios"] if item["id"] == "base")
                value = base["prevented_loss_rub"] - computed["survey_cost"]["total_rub"]
            row.append(round(float(value), 2))
        grid.append(row)
    flat = [cell for row in grid for cell in row]
    return {
        "field_id": fid,
        "x": {"key": x_key, "label": SENSITIVITY_AXES[x_key], "values": x_values},
        "y": {"key": y_key, "label": SENSITIVITY_AXES[y_key], "values": y_values},
        "metric": {"key": metric, "label": SENSITIVITY_METRICS[metric], "values": grid},
        "min": min(flat) if flat else 0.0,
        "max": max(flat) if flat else 0.0,
        "base": {
            "x": base_assumptions[x_key],
            "y": base_assumptions[y_key],
        },
        "note": (
            "Сетка рассчитана существующим экономическим ядром при прочих неизменных допущениях. "
            "Это сценарный расчёт, а не измерение и не гарантия эффекта."
        ),
        "limitations": LIMITATIONS,
    }


def farm_economics() -> dict[str, Any]:
    fields = agro_store.list_fields()
    rows = [calculate_field(field, field_id=str(field["field_id"])) for field in fields]
    area = sum(row["measured"]["area_ha"] for row in rows)
    actual = sum(row["survey_cost"]["total_rub"] for row in rows)
    baseline = sum(row["baseline"]["total_rub"] for row in rows)
    saved_hours = sum(row["efficiency"]["saved_hours"] for row in rows)
    saved_rub = sum(row["efficiency"]["saved_rub"] for row in rows)
    scenarios = []
    for scenario_id in ("conservative", "base", "optimistic"):
        total = sum(
            next(s["potential_loss_rub"] for s in row["loss_scenarios"] if s["id"] == scenario_id)
            for row in rows
        )
        prevented = sum(
            next(s["prevented_loss_rub"] for s in row["loss_scenarios"] if s["id"] == scenario_id)
            for row in rows
        )
        scenarios.append(
            {
                "id": scenario_id,
                "label": {"conservative": "Консервативный", "base": "Базовый", "optimistic": "Оптимистичный"}[scenario_id],
                "potential_loss_rub": round(total, 2),
                "prevented_loss_rub": round(prevented, 2),
            }
        )
    return {
        "fields": rows,
        "totals": {
            "fields": len(rows),
            "area_ha": round(area, 2),
            "survey_cost_rub": round(actual, 2),
            "baseline_cost_rub": round(baseline, 2),
            "cost_per_ha_rub": round(actual / area, 2) if area else None,
            "saved_hours": round(saved_hours, 2),
            "saved_rub": round(saved_rub, 2),
            "service_cost_rub": _service_totals()["service_cost_total"],
        },
        "loss_scenarios": scenarios,
        "assumptions": get_assumptions(),
        "limitations": LIMITATIONS,
    }
