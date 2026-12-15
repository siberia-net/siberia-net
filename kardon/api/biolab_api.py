"""BioLab API: studies, groups, plant images, measurements, comparison, export."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from kardon.core import biolab

router = APIRouter(prefix="/api/biolab", tags=["biolab"])


class StudyIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    crop: str = Field(default="", max_length=80)
    hypothesis: str = Field(default="", max_length=1000)
    notes: str = Field(default="", max_length=2000)
    conditions: str = Field(default="", max_length=2000)
    design: dict[str, str] = Field(default_factory=dict)


class StudyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    crop: str | None = Field(default=None, max_length=80)
    hypothesis: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)
    conditions: str | None = Field(default=None, max_length=2000)
    design: dict[str, str] | None = None


class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    treatment: str = Field(default="", max_length=200)


@router.get("/studies")
def studies() -> dict[str, object]:
    return {"items": biolab.list_studies()}


@router.post("/studies")
def create_study(body: StudyIn) -> dict[str, object]:
    try:
        return {"study": biolab.create_study(
            name=body.name,
            crop=body.crop,
            hypothesis=body.hypothesis,
            notes=body.notes,
            conditions=body.conditions,
            design=body.design,
        )}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.patch("/studies/{study_id}")
def update_study(study_id: str, body: StudyUpdate) -> dict[str, object]:
    fields = body.model_dump(exclude_unset=True, exclude_none=True)
    updated = biolab.update_study(study_id, fields=fields)
    if updated is None:
        raise HTTPException(status_code=404, detail="Исследование не найдено.")
    return {"study": updated}


@router.get("/studies/{study_id}/protocol.json")
def study_protocol(study_id: str) -> dict[str, object]:
    detail = biolab.get_study(study_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Исследование не найдено.")
    return {"protocol": detail["protocol"]}


@router.post("/studies/{study_id}/reanalyze")
def reanalyze_study(study_id: str) -> dict[str, object]:
    try:
        result = biolab.reanalyze_study(study_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {"result": result}


@router.get("/studies/{study_id}")
def study_detail(study_id: str) -> dict[str, object]:
    detail = biolab.get_study(study_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Исследование не найдено.")
    return detail


@router.delete("/studies/{study_id}")
def delete_study(study_id: str) -> dict[str, object]:
    if not biolab.delete_study(study_id):
        raise HTTPException(status_code=404, detail="Исследование не найдено.")
    return {"deleted": study_id}


@router.post("/studies/{study_id}/groups")
def create_group(study_id: str, body: GroupIn) -> dict[str, object]:
    try:
        return {"group": biolab.add_group(study_id, name=body.name, treatment=body.treatment)}
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/studies/{study_id}/observations")
async def add_observation(
    study_id: str,
    file: Annotated[UploadFile, File()],
    group_id: Annotated[str, Form()] = "",
    plant_label: Annotated[str, Form()] = "",
    captured_at: Annotated[str, Form()] = "",
    day_index: Annotated[int, Form()] = 0,
    calibration_px_per_cm: Annotated[str, Form()] = "",
) -> dict[str, object]:
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Нужен файл изображения JPG, PNG или WebP.")
    payload = await file.read()
    if len(payload) > biolab.MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Файл больше 15 МБ.")
    calibration = None
    if calibration_px_per_cm.strip():
        try:
            calibration = float(calibration_px_per_cm.replace(",", "."))
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Калибровка должна быть числом px/см.") from error
        if calibration <= 0:
            raise HTTPException(status_code=422, detail="Калибровка должна быть больше нуля.")
    try:
        item = biolab.add_observation(
            study_id,
            group_id=group_id,
            filename=file.filename or "image.jpg",
            data=payload,
            plant_label=plant_label,
            captured_at=captured_at,
            day_index=day_index,
            calibration_px_per_cm=calibration,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"observation": item}


@router.get("/observations/{observation_id}/image")
def observation_image(observation_id: str) -> FileResponse:
    path = biolab.observation_file(observation_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Снимок не найден.")
    return FileResponse(path)


@router.get("/observations/{observation_id}/overlay")
def observation_overlay(observation_id: str) -> Response:
    content = biolab.overlay_png(observation_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Снимок не найден.")
    return Response(
        content=content,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.delete("/observations/{observation_id}")
def delete_observation(observation_id: str) -> dict[str, object]:
    if not biolab.delete_observation(observation_id):
        raise HTTPException(status_code=404, detail="Наблюдение не найдено.")
    return {"deleted": observation_id}


@router.get("/studies/{study_id}/export.csv")
def study_csv(study_id: str) -> Response:
    try:
        content = biolab.export_csv(study_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="KARDON-biolab-{study_id}.csv"'},
    )


@router.get("/studies/{study_id}/report.pdf")
def study_pdf(study_id: str) -> Response:
    detail = biolab.get_study(study_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Исследование не найдено.")
    if not detail.get("observations") and not detail.get("groups"):
        raise HTTPException(status_code=422, detail="В исследовании пока нет данных для отчёта.")
    try:
        from kardon.reports.intelligence import build_biolab_pdf

        content = build_biolab_pdf(detail)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="KARDON-biolab-{study_id}.pdf"'},
    )
