"""KARDON Intelligence 2.0 API: overview, queue, fields, economics, tasks, reports."""

from __future__ import annotations

import csv
import io
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from kardon.agro import store as agro_store
from kardon.core import economics, intelligence, organization, storage, tasks, workspace

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])
tasks_router = APIRouter(prefix="/api/tasks", tags=["tasks"])

ROOT = Path(__file__).resolve().parents[2]


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _org() -> dict[str, Any]:
    try:
        return organization.load(_data_dir())
    except Exception:  # noqa: BLE001
        return {"name": "", "unit": "", "footer": "", "logo": ""}


def _pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _csv_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _report_error(error: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail=str(error))


class QueueActionIn(BaseModel):
    action: Literal["confirm", "correct", "reject", "defer", "needs_survey", "comment"]
    crop: str = Field(default="", max_length=80)
    disease: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=1000)
    reviewer: str = Field(default="", max_length=120)


class AssumptionsIn(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class TaskCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=2000)
    kind: Literal["review", "survey", "treatment", "other"] = "review"
    field_id: str = Field(default="", max_length=80)
    project_id: str = Field(default="", max_length=80)
    priority: int = Field(default=2, ge=1, le=3)
    source_kind: str = Field(default="", max_length=40)
    source_id: str = Field(default="", max_length=120)


class TaskUpdateIn(BaseModel):
    status: Literal["open", "done"] | None = None
    title: str | None = Field(default=None, max_length=240)
    description: str | None = Field(default=None, max_length=2000)
    priority: int | None = Field(default=None, ge=1, le=3)


@router.get("/overview")
def intelligence_overview(limit: int = Query(default=8, ge=1, le=40)) -> dict[str, Any]:
    return intelligence.overview(limit)


@router.get("/queue")
def intelligence_queue(
    limit: int = Query(default=100, ge=1, le=300),
    field_id: str | None = Query(default=None),
) -> dict[str, Any]:
    return intelligence.review_queue(limit=limit, field_id=field_id or None)


@router.post("/queue/{item_id:path}/action")
def intelligence_queue_action_item(item_id: str, body: QueueActionIn) -> dict[str, Any]:
    try:
        return intelligence.perform_queue_action(
            item_id,
            body.action,
            crop=body.crop,
            disease=body.disease,
            note=body.note,
            reviewer=body.reviewer,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/fields")
def intelligence_fields() -> dict[str, Any]:
    return {"items": intelligence.field_cards()}


@router.get("/fields/{field_id}")
def intelligence_field(field_id: str) -> dict[str, Any]:
    detail = intelligence.field_detail(field_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    return detail


@router.get("/analysis/{analysis_id}")
def intelligence_analysis(analysis_id: str) -> dict[str, Any]:
    frame = storage.get(analysis_id)
    if frame is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    data = frame.to_dict()
    reviews = workspace.reviews(analysis_id)
    evidence = intelligence.evidence_for_analysis(data, reviews, data.get("quality") or {})
    return {"analysis_id": analysis_id, "evidence": evidence, "reviews": reviews}


@router.get("/economics")
def intelligence_economics_farm() -> dict[str, Any]:
    return economics.farm_economics()


@router.get("/economics/{field_id}")
def intelligence_economics_field(field_id: str) -> dict[str, Any]:
    data = economics.field_economics(field_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    return data


@router.post("/economics/{field_id}/assumptions")
def intelligence_save_field_assumptions(field_id: str, body: AssumptionsIn) -> dict[str, Any]:
    if agro_store.get_field(field_id) is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    economics.save_assumptions(body.values, field_id=field_id)
    data = economics.field_economics(field_id)
    assert data is not None
    return data


@router.post("/economics/assumptions")
def intelligence_save_global_assumptions(body: AssumptionsIn) -> dict[str, Any]:
    economics.save_assumptions(body.values)
    return economics.farm_economics()


@router.get("/learning")
def intelligence_learning() -> dict[str, Any]:
    return intelligence.learning_summary()


@router.get("/reports/field/{field_id}.pdf")
def report_field_pdf(field_id: str) -> Response:
    detail = intelligence.field_detail(field_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    try:
        from kardon.reports.intelligence import build_field_report_pdf

        content = build_field_report_pdf(detail, _org())
    except Exception as error:  # noqa: BLE001
        raise _report_error(error) from error
    return _pdf_response(content, f"KARDON-field-{field_id}.pdf")


@router.get("/reports/field/{field_id}.csv")
def report_field_csv(field_id: str) -> Response:
    detail = intelligence.field_detail(field_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    from kardon.reports.intelligence import field_report_csv

    return _csv_response(field_report_csv(detail), f"KARDON-field-{field_id}.csv")


@router.get("/reports/economics/{field_id}.pdf")
def report_economics_pdf(field_id: str) -> Response:
    econ = economics.field_economics(field_id)
    if econ is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    try:
        from kardon.reports.intelligence import build_economics_pdf

        content = build_economics_pdf(econ, _org())
    except Exception as error:  # noqa: BLE001
        raise _report_error(error) from error
    return _pdf_response(content, f"KARDON-economics-{field_id}.pdf")


@router.get("/reports/economics/{field_id}.csv")
def report_economics_csv(field_id: str) -> Response:
    econ = economics.field_economics(field_id)
    if econ is None:
        raise HTTPException(status_code=404, detail="Поле не найдено.")
    from kardon.reports.intelligence import economics_csv

    return _csv_response(economics_csv(econ), f"KARDON-economics-{field_id}.csv")


def _period_bounds(date_from: str, date_to: str) -> tuple[str, str]:
    today = datetime.now(UTC).date().isoformat()
    start = (date_from or "").strip()[:10] or "2000-01-01"
    end = (date_to or "").strip()[:10] or today
    for value in (start, end):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Дата должна быть в формате ГГГГ-ММ-ДД.") from error
    if start > end:
        raise HTTPException(status_code=422, detail="Начало периода позже конца.")
    return start, end


@router.get("/reports/period.pdf")
def report_period_pdf(
    date_from: str = Query(default=""), date_to: str = Query(default="")
) -> Response:
    start, end = _period_bounds(date_from, date_to)
    fields = agro_store.list_fields()
    observations = [
        obs for obs in agro_store.list_observations(2000)
        if start <= str(obs.get("created_at") or "")[:10] <= end
    ]
    econ = economics.farm_economics()
    try:
        from kardon.reports.intelligence import build_period_report_pdf

        content = build_period_report_pdf(start, end, fields, observations, econ, _org())
    except Exception as error:  # noqa: BLE001
        raise _report_error(error) from error
    return _pdf_response(content, f"KARDON-period-{start}-{end}.pdf")


@router.get("/reports/period.csv")
def report_period_csv(
    date_from: str = Query(default=""), date_to: str = Query(default="")
) -> Response:
    start, end = _period_bounds(date_from, date_to)
    fields = agro_store.list_fields()
    rows = []
    for field in fields:
        detail = intelligence.field_detail(str(field["field_id"]))
        if not detail:
            continue
        for obs in detail["observations"]:
            created = str(obs.get("created_at") or "")[:10]
            if start <= created <= end:
                rows.append((field.get("name"), obs, detail))
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([
        "field", "observation_id", "created_at", "crop_model", "disease_model", "confidence",
        "review_status", "corrected_crop", "corrected_disease", "evidence_state",
        "evidence_label", "reviewer", "reviewed_at", "review_note", "model", "image_sha256",
    ])
    for field_name, item, _detail in rows:
        evidence = item.get("evidence") or {}
        writer.writerow([
            field_name, item.get("id"), item.get("created_at"), item.get("crop"), item.get("disease"),
            item.get("confidence"), item.get("review_status"), item.get("corrected_crop") or "",
            item.get("corrected_disease") or "", evidence.get("state") or "", evidence.get("label") or "",
            item.get("reviewer") or "", item.get("reviewed_at") or "", item.get("review_note") or "",
            item.get("model") or "", item.get("image_sha256") or "",
        ])
    return _csv_response(("\ufeff" + buffer.getvalue()).encode("utf-8"), f"KARDON-period-{start}-{end}.csv")


# --- follow-up tasks -------------------------------------------------------


@tasks_router.get("")
def tasks_list(
    status: str | None = Query(default=None),
    field_id: str | None = Query(default=None),
    project_id: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
) -> dict[str, Any]:
    return {
        "items": tasks.list_tasks(
            status=status or None,
            field_id=field_id or None,
            project_id=project_id or None,
            limit=limit,
        )
    }


@tasks_router.post("")
def tasks_create(body: TaskCreateIn) -> dict[str, Any]:
    try:
        task = tasks.create_task(
            title=body.title,
            description=body.description,
            kind=body.kind,
            field_id=body.field_id,
            project_id=body.project_id,
            priority=body.priority,
            source_kind=body.source_kind,
            source_id=body.source_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"task": task}


@tasks_router.patch("/{task_id}")
def tasks_update(task_id: str, body: TaskUpdateIn) -> dict[str, Any]:
    try:
        task = tasks.update_task(
            task_id,
            status=body.status,
            title=body.title,
            description=body.description,
            priority=body.priority,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return {"task": task}


@tasks_router.delete("/{task_id}")
def tasks_delete(task_id: str) -> dict[str, Any]:
    if not tasks.delete_task(task_id):
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return {"deleted": task_id}
