"""KARDON 3.0 platform API: farm model, equipment health, memory, land, production, integrations, BOX."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from kardon.core import imagery
from kardon.core import platform as pf
from kardon.core import platform_adapters as adapters
from kardon.core import platform_genesis as gen
from kardon.core import platform_integrations as integ
from kardon.core import platform_users as users

router = APIRouter(prefix="/api/platform", tags=["platform"])


def _wrap(action):
    try:
        return action()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        if "psycopg" in message or "connection" in message.lower() or "postgres" in message.lower():
            raise HTTPException(status_code=503, detail=f"Корпоративная база недоступна: {message[:280]}") from exc
        raise


@router.get("/boot")
def boot() -> dict[str, Any]:
    enterprises = pf.list_enterprises()
    default = pf.ensure_default_enterprise()
    demo = next((item for item in enterprises if item.get("is_demo")), None)
    try:
        gen.maybe_run_scheduled_backup()
    except Exception:  # noqa: BLE001
        pass
    return {
        "enterprises": enterprises,
        "default_enterprise_id": default["id"],
        "demo_enterprise_id": demo["id"] if demo else "",
        "backend": pf.active_mode(),
        "box_mode": pf.load_config().get("box_mode", False),
        "profiles": {key: pf.profile_info(key) for key in pf.ENTERPRISE_PROFILES},
        "demo_scenarios": gen.demo_scenarios()["items"],
        "auth": users.auth_status(),
    }


@router.post("/enterprises")
def create_enterprise(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_enterprise(body))


@router.patch("/enterprises/{enterprise_id}")
def update_enterprise(enterprise_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.update_enterprise(enterprise_id, body))


@router.get("/overview")
def overview(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: pf.enterprise_overview(enterprise_id))


@router.post("/departments")
def create_department(enterprise_id: str = Query(...), body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_department(enterprise_id, body))


@router.get("/fields")
def fields(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_fields(enterprise_id)})


@router.post("/fields")
def create_field(enterprise_id: str = Query(...), body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_field(enterprise_id, body))


@router.get("/fields/{field_id}")
def field_detail(field_id: str) -> dict[str, Any]:
    def run():
        item = pf.get_field(field_id)
        if not item:
            raise LookupError("Поле не найдено.")
        item["timeline"] = gen.object_context("field", field_id)["timeline"][:80]
        return item
    return _wrap(run)


@router.get("/parcels")
def parcels(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_parcels(enterprise_id)})


@router.post("/parcels")
def create_parcel(enterprise_id: str = Query(...), body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_parcel(enterprise_id, body))


@router.get("/parcels/{parcel_id}")
def parcel_detail(parcel_id: str) -> dict[str, Any]:
    def run():
        item = pf.get_parcel(parcel_id)
        if not item:
            raise LookupError("Участок не найден.")
        return item
    return _wrap(run)


@router.patch("/parcels/{parcel_id}")
def update_parcel(parcel_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.update_parcel(parcel_id, body))


@router.get("/parcels/{parcel_id}/imagery")
def parcel_imagery(parcel_id: str) -> dict[str, Any]:
    def run():
        if pf.get_parcel(parcel_id) is None:
            raise LookupError("Участок не найден.")
        return {"items": imagery.list_images(parcel_id=parcel_id)}
    return _wrap(run)


@router.post("/parcels/{parcel_id}/imagery")
async def parcel_imagery_upload(
    parcel_id: str,
    file: UploadFile = File(...),
    name: str = Form(""),
    source: str = Form(""),
    south: str = Form(""),
    west: str = Form(""),
    north: str = Form(""),
    east: str = Form(""),
) -> dict[str, Any]:
    parcel = pf.get_parcel(parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Участок не найден.")
    enterprise = pf.get_enterprise(str(parcel.get("enterprise_id") or ""))
    if enterprise and int(enterprise.get("is_demo") or 0):
        raise HTTPException(status_code=422, detail="Для учебного участка импорт локальных снимков отключён.")
    parts = [part.strip() for part in (south, west, north, east)]
    bounds = None
    if any(parts):
        if not all(parts):
            raise HTTPException(status_code=422, detail="Заполните все четыре угла или оставьте поля пустыми.")
        try:
            bounds = imagery.validate_bounds([float(part.replace(",", ".")) for part in parts])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in imagery.FORMATS:
        raise HTTPException(status_code=422, detail="Поддерживаются снимки JPG, PNG и WebP.")
    incoming = imagery.incoming_path(suffix)
    total = 0
    try:
        with incoming.open("wb") as handle:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > imagery.MAX_BYTES:
                    raise HTTPException(status_code=413, detail=f"Файл больше {imagery.MAX_MB} МБ.")
                handle.write(chunk)
        return _wrap(lambda: imagery.import_file(
            incoming,
            file.filename or f"image{suffix}",
            parcel_id=parcel_id,
            name=name,
            source=source,
            bounds=bounds,
        ))
    finally:
        incoming.unlink(missing_ok=True)


@router.get("/equipment")
def equipment(enterprise_id: str = Query(...), category: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_equipment(enterprise_id, category=category or None), "categories": pf.EQUIPMENT_CATEGORIES, "states": pf.HEALTH_STATES})


@router.post("/equipment")
def create_equipment(enterprise_id: str = Query(...), body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_equipment(enterprise_id, body))


@router.get("/equipment/{equipment_id}")
def equipment_detail(equipment_id: str) -> dict[str, Any]:
    def run():
        item = pf.get_equipment(equipment_id)
        if not item:
            raise LookupError("Оборудование не найдено.")
        item["timeline"] = gen.object_context("equipment", equipment_id)["timeline"][:80]
        return item
    return _wrap(run)


@router.patch("/equipment/{equipment_id}")
def update_equipment(equipment_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.update_equipment(equipment_id, body))


@router.post("/equipment/{equipment_id}/maintenance")
def equipment_maintenance(equipment_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.add_maintenance(equipment_id, body))


@router.post("/equipment/{equipment_id}/metrics")
def equipment_metrics(equipment_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.add_metric(equipment_id, body))


@router.post("/equipment/{equipment_id}/incidents")
def equipment_incident(equipment_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.create_incident(equipment_id, body))


@router.get("/incidents")
def incidents(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_incidents(enterprise_id)})


@router.patch("/incidents/{incident_id}")
def update_incident(incident_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.update_incident(incident_id, body))


@router.get("/notifications")
def notifications(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_notifications(enterprise_id)})


@router.post("/notifications/{notification_id}/read")
def notification_read(notification_id: str) -> dict[str, Any]:
    return _wrap(lambda: (pf.mark_notification(notification_id), {"ok": True})[1])


@router.get("/safety/demo")
def safety_demo(equipment_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"operation": pf.demo_operation(equipment_id), "equipment_id": equipment_id})


@router.post("/safety/demo/start")
def safety_start(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    equipment_id = str(body.get("equipment_id") or "")
    return _wrap(lambda: pf.start_demo_operation(equipment_id, body))


@router.post("/safety/demo/fault")
def safety_fault(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    equipment_id = str(body.get("equipment_id") or "")
    return _wrap(lambda: pf.simulate_fault(equipment_id, body))


@router.post("/safety/demo/confirm-resume")
def safety_resume(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    equipment_id = str(body.get("equipment_id") or "")
    return _wrap(lambda: pf.resume_demo_operation(equipment_id, body))


@router.post("/safety/demo/reset")
def safety_reset(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    equipment_id = str(body.get("equipment_id") or "")
    return _wrap(lambda: pf.reset_safety_demo(equipment_id))


@router.get("/memory")
def memory_list(
    enterprise_id: str = Query(...),
    query: str = Query(default=""),
    kind: str = Query(default=""),
    category: str = Query(default=""),
    status: str = Query(default="active"),
    entity_type: str = Query(default=""),
    entity_id: str = Query(default=""),
    author: str = Query(default=""),
    date_from: str = Query(default=""),
    date_to: str = Query(default=""),
    has_document: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    return _wrap(lambda: pf.list_memory(enterprise_id, query=query, kind=kind, category=category, status=status, entity_type=entity_type, entity_id=entity_id, author=author, date_from=date_from, date_to=date_to, has_document=has_document, limit=limit))


@router.post("/memory")
def memory_create(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    actor = str(body.get("actor") or body.get("author") or "")
    return _wrap(lambda: pf.create_memory(enterprise_id, body, actor=actor))


@router.get("/memory/export")
def memory_export(enterprise_id: str = Query(...), format: str = Query(default="json")) -> Response:
    def run():
        content, media, filename = pf.export_memory(enterprise_id, format)
        return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
    return _wrap(run)


@router.get("/memory/{entry_id}")
def memory_detail(entry_id: str) -> dict[str, Any]:
    def run():
        item = pf.get_memory(entry_id)
        if not item:
            raise LookupError("Запись памяти не найдена.")
        return item
    return _wrap(run)


@router.patch("/memory/{entry_id}")
def memory_update(entry_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    actor = str(body.pop("actor", "") or "")
    return _wrap(lambda: pf.update_memory(entry_id, body, actor=actor))


@router.post("/memory/{entry_id}/archive")
def memory_archive(entry_id: str) -> dict[str, Any]:
    return _wrap(lambda: pf.archive_memory(entry_id))


@router.post("/memory/{entry_id}/restore")
def memory_restore(entry_id: str) -> dict[str, Any]:
    return _wrap(lambda: pf.restore_memory(entry_id))


@router.get("/documents")
def documents_list(enterprise_id: str = Query(...), query: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_documents(enterprise_id, query)})


@router.post("/documents/upload")
async def document_upload(
    file: UploadFile = File(...),
    enterprise_id: str = Form(...),
    title: str = Form(default=""),
    source: str = Form(default="upload"),
    doc_date: str = Form(default=""),
    ocr: bool = Form(default=True),
    entity_type: str = Form(default=""),
    entity_id: str = Form(default=""),
) -> dict[str, Any]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=422, detail="Файл пустой.")
    if len(content) > 60 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Файл больше 60 МБ.")
    suffix = Path(file.filename or "document.pdf").suffix.lower()
    allowed = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".txt", ".csv"}
    if suffix not in allowed:
        raise HTTPException(status_code=415, detail="Поддерживаются PDF, изображения, TXT и CSV.")

    def run():
        from kardon.core import documents as docs_mod

        dest_dir = pf.media_dir() / "documents"
        dest_dir.mkdir(parents=True, exist_ok=True)
        sha = pf.sha256_bytes(content)
        dest = dest_dir / f"{sha[:16]}-{Path(file.filename or 'doc').name}"
        dest.write_bytes(content)
        text = ""
        engine = ""
        if suffix == ".txt":
            text = content.decode("utf-8", errors="replace")
            engine = "text"
        elif suffix == ".csv":
            text = content.decode("utf-8-sig", errors="replace")
            engine = "csv"
        elif ocr:
            try:
                ingested = docs_mod.ingest(pf.data_dir(), dest, title=title or dest.stem, run_ocr=True, ocr_limit=3, filename=file.filename or dest.name)
                text = str(ingested.get("text") or "")
                engine = str(ingested.get("engine") or "rapidocr")
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"OCR не выполнен: {exc}") from exc
        links = [{"entity_type": entity_type, "entity_id": entity_id}] if entity_type and entity_id else []
        return pf.add_document(enterprise_id, {"title": title or (file.filename or dest.stem), "filename": file.filename or dest.name, "file_path": str(dest), "source": source, "doc_date": doc_date or pf.now_iso()[:10], "ocr_text": text, "engine": engine, "status": "recognized" if text else "new", "linked": links}, dest)
    return _wrap(run)


@router.get("/documents/{doc_id}")
def document_detail(doc_id: str) -> dict[str, Any]:
    def run():
        item = pf.get_document(doc_id)
        if not item:
            raise LookupError("Документ не найден.")
        return item
    return _wrap(run)


@router.get("/documents/{doc_id}/file")
def document_file(doc_id: str) -> FileResponse:
    def run():
        path = pf.document_file(doc_id)
        if not path:
            raise LookupError("Файл документа отсутствует.")
        return FileResponse(path, filename=path.name)
    return _wrap(run)


@router.post("/documents/{doc_id}/to-memory")
def document_to_memory(doc_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    def run():
        doc = pf.get_document(doc_id)
        if not doc:
            raise LookupError("Документ не найден.")
        payload = {
            "enterprise_id": doc["enterprise_id"],
            "kind": body.get("kind") or "confirmed_fact",
            "category": body.get("category") or "documents",
            "title": body.get("title") or doc["title"],
            "body": body.get("body") or (doc.get("ocr_text") or "")[:4000],
            "author": body.get("author") or "Память предприятия",
            "observed_at": body.get("observed_at") or doc.get("doc_date") or pf.now_iso()[:10],
            "tags": body.get("tags") or ["документ"],
            "linked": body.get("linked") or doc.get("linked") or [],
            "source_document_id": doc_id,
        }
        return pf.create_memory(doc["enterprise_id"], payload, actor=str(body.get("actor") or body.get("author") or "Память предприятия"))
    return _wrap(run)


@router.get("/performance")
def production_list(enterprise_id: str = Query(...), department_id: str = Query(default=""), field_id: str = Query(default=""), kind: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_production(enterprise_id, department_id=department_id, field_id=field_id, kind=kind)})


@router.post("/production")
def production_create(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    return _wrap(lambda: pf.create_production_record(enterprise_id, body))


@router.get("/observations")
def observations_list(enterprise_id: str = Query(...), field_id: str = Query(default=""), kind: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: {"items": pf.list_observations(enterprise_id, field_id=field_id, kind=kind)})


@router.post("/observations")
def observations_create(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    return _wrap(lambda: pf.create_observation(enterprise_id, body))


@router.post("/observations/{observation_id}/review")
def observations_review(observation_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.review_observation(observation_id, body))


@router.get("/observations/{observation_id}/image")
def observation_image(observation_id: str) -> FileResponse:
    def run():
        path = pf.observation_image(observation_id)
        if not path:
            raise LookupError("Изображение наблюдения отсутствует.")
        return FileResponse(path)
    return _wrap(run)


@router.get("/plants/model")
def plants_model() -> dict[str, Any]:
    return _wrap(pf.plant_model_info)


@router.post("/plants/select")
def plants_select(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: pf.select_plant_model(str(body.get("model") or "")))


@router.post("/plants/diagnose")
async def plants_diagnose(
    file: UploadFile = File(...),
    enterprise_id: str = Form(...),
    field_id: str = Form(default=""),
    department_id: str = Form(default=""),
    observed_at: str = Form(default=""),
    author: str = Form(default=""),
    model: str = Form(default=""),
) -> dict[str, Any]:
    content = await file.read()
    return _wrap(lambda: pf.diagnose_plant_file(enterprise_id, {"field_id": field_id, "department_id": department_id, "observed_at": observed_at, "author": author, "model": model}, filename=file.filename or "leaf.jpg", content=content))


@router.post("/plants/diagnose-batch")
async def plants_diagnose_batch(
    files: list[UploadFile] = File(...),
    enterprise_id: str = Form(...),
    field_id: str = Form(default=""),
    department_id: str = Form(default=""),
    observed_at: str = Form(default=""),
    author: str = Form(default=""),
    model: str = Form(default=""),
) -> dict[str, Any]:
    payload = {"field_id": field_id, "department_id": department_id, "observed_at": observed_at, "author": author, "model": model}
    entries = [{"filename": item.filename or "leaf.jpg", "content": await item.read()} for item in files]
    return _wrap(lambda: pf.diagnose_plant_batch(enterprise_id, payload, entries))


@router.get("/demo-asset/{path:path}")
def demo_asset(path: str) -> FileResponse:
    def run():
        asset = pf.demo_asset(path)
        if not asset:
            raise LookupError("Демонстрационный материал не найден.")
        return FileResponse(asset, filename=asset.name)
    return _wrap(run)


@router.get("/demo/scenarios")
def demo_scenarios() -> dict[str, Any]:
    return _wrap(gen.demo_scenarios)


@router.post("/demo/seed")
def demo_seed(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    scenario = str(body.get("scenario") or "mixed")
    return _wrap(lambda: gen.seed_demo_scenario(scenario, force=bool(body.get("force", False))))


@router.post("/demo/reset")
def demo_reset() -> dict[str, Any]:
    return _wrap(pf.reset_demo)


@router.post("/demo/remove")
def demo_remove() -> dict[str, Any]:
    return _wrap(gen.remove_demo_data)


@router.post("/import/table/preview")
async def import_table_preview(
    file: UploadFile = File(...),
    enterprise_id: str = Form(...),
    entity: str = Form(default="equipment"),
) -> dict[str, Any]:
    content = await file.read()
    return _wrap(lambda: pf.preview_table_import(enterprise_id, entity, file.filename or "table.csv", content))


@router.post("/import/table/confirm")
async def import_table_confirm(
    file: UploadFile = File(...),
    enterprise_id: str = Form(...),
    entity: str = Form(default="equipment"),
    mapping: str = Form(default="{}"),
) -> dict[str, Any]:
    content = await file.read()
    parsed = json.loads(mapping or "{}")
    if isinstance(parsed, dict):
        parsed = {str(key): str(value) for key, value in parsed.items() if value}
    return _wrap(lambda: pf.confirm_table_import(enterprise_id, entity, file.filename or "table.csv", content, parsed))


@router.get("/export")
def export_data(enterprise_id: str = Query(...), format: str = Query(default="json")) -> Response:
    def run():
        if format == "geojson":
            payload = pf.export_geojson(enterprise_id)
            return Response(content=json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"), media_type="application/geo+json; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="kardon-farm.geojson"'})
        payload = pf.export_platform(enterprise_id)
        return Response(content=json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"), media_type="application/json; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="kardon-farm.json"'})
    return _wrap(run)


@router.get("/reports/enterprise.pdf")
def report_enterprise(enterprise_id: str = Query(...)) -> Response:
    return _wrap(lambda: Response(content=pf.enterprise_report(enterprise_id), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="kardon-enterprise.pdf"'}))


@router.get("/parcels/{parcel_id}/materials")
def parcel_materials(parcel_id: str) -> dict[str, Any]:
    return _wrap(lambda: pf.parcel_materials(parcel_id))


@router.post("/parcels/{parcel_id}/materials")
async def parcel_materials_upload(
    parcel_id: str,
    file: UploadFile = File(...),
    name: str = Form(""),
    source: str = Form(""),
) -> dict[str, Any]:
    from kardon.core import terrain

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in terrain.FORMATS:
        raise HTTPException(status_code=400, detail="Поддерживаются форматы LAS, LAZ, PLY, OBJ, GLB и GLTF.")
    incoming = terrain.incoming_path(suffix)
    total = 0
    try:
        with incoming.open("wb") as handle:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > terrain.MAX_BYTES:
                    raise HTTPException(status_code=413, detail=f"Файл больше {terrain.MAX_MB} МБ.")
                handle.write(chunk)
        return _wrap(lambda: pf.import_parcel_material(parcel_id, incoming, file.filename or f"model{suffix}", name=name, source=source))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        incoming.unlink(missing_ok=True)


@router.post("/parcels/{parcel_id}/materials/{model_id}/link")
def parcel_material_link(parcel_id: str, model_id: str) -> dict[str, Any]:
    return _wrap(lambda: pf.link_parcel_material(parcel_id, model_id))


@router.delete("/parcels/{parcel_id}/materials/{model_id}")
def parcel_material_unlink(parcel_id: str, model_id: str) -> dict[str, Any]:
    return _wrap(lambda: pf.unlink_parcel_material(parcel_id, model_id))


@router.get("/reports/field/{field_id}.pdf")
def report_field(field_id: str) -> Response:
    return _wrap(lambda: Response(content=pf.field_report(field_id), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="kardon-field-{field_id}.pdf"'}))


@router.get("/reports/field/{field_id}.csv")
def report_field_csv(field_id: str) -> Response:
    return _wrap(lambda: Response(content=pf.field_observations_csv(field_id), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="kardon-field-{field_id}.csv"'}))


@router.get("/reports/parcel/{parcel_id}.pdf")
def report_parcel(parcel_id: str) -> Response:
    return _wrap(lambda: Response(content=pf.parcel_report(parcel_id), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="kardon-parcel-{parcel_id}.pdf"'}))


@router.get("/reports/equipment/{equipment_id}.pdf")
def report_equipment(equipment_id: str) -> Response:
    return _wrap(lambda: Response(content=pf.equipment_report(equipment_id), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="kardon-equipment-{equipment_id}.pdf"'}))


@router.get("/integrations/postgres")
def pg_status() -> dict[str, Any]:
    return _wrap(integ.postgres_status)


@router.post("/integrations/postgres/test")
def pg_test(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.postgres_test(body))


@router.post("/integrations/postgres/save")
def pg_save(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.postgres_save(body))


@router.post("/integrations/postgres/switch")
def pg_switch(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.postgres_switch(str(body.get("mode") or "sqlite")))


@router.post("/integrations/postgres/migrate")
def pg_migrate(preview: bool = Query(default=False)) -> dict[str, Any]:
    return _wrap(lambda: integ.postgres_migrate(preview=preview))


@router.post("/integrations/postgres/backup")
def pg_backup() -> dict[str, Any]:
    return _wrap(integ.postgres_backup)


@router.get("/integrations/1c")
def one_c_status(enterprise_id: str = Query(...)) -> dict[str, Any]:
    def run():
        data = integ.one_c_status(enterprise_id)
        data["profiles"] = integ.list_exchange_profiles(enterprise_id)
        data["field_aliases"] = integ.ALIASES
        return data
    return _wrap(run)


@router.post("/integrations/1c/profiles")
def one_c_profile_save(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    return _wrap(lambda: integ.save_exchange_profile(enterprise_id, body))


@router.delete("/integrations/1c/profiles/{profile_id}")
def one_c_profile_delete(profile_id: str, enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: integ.delete_exchange_profile(profile_id, enterprise_id))


@router.post("/integrations/1c/config")
def one_c_config(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.save_one_c_config(body))


@router.post("/integrations/1c/test")
def one_c_test(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.test_one_c(str(body.get("enterprise_id") or "")))


@router.post("/integrations/1c/stand/seed")
def one_c_stand_seed(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.seed_1c_stand(str(body.get("enterprise_id") or "")))


@router.get("/integrations/1c/export")
def one_c_export(enterprise_id: str = Query(...), entity: str = Query(...), format: str = Query(default="json"), confirm: bool = Query(default=False), profile_id: str = Query(default=""), selected_ids: str = Query(default="")) -> dict[str, Any]:
    ids = [item.strip() for item in selected_ids.split(",") if item.strip()]
    return _wrap(lambda: integ.export_1c(enterprise_id, entity, format=format, confirm=confirm, profile_id=profile_id, selected_ids=ids or None))


@router.post("/integrations/1c/import/preview")
def one_c_import_preview(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.preview_1c_import(str(body.get("enterprise_id") or ""), str(body.get("entity") or "equipment"), profile_id=str(body.get("profile_id") or "")))


@router.post("/integrations/1c/import/confirm")
def one_c_import_confirm(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: integ.confirm_1c_import(str(body.get("enterprise_id") or ""), str(body.get("preview_id") or ""), actor=str(body.get("actor") or "")))


@router.get("/integrations/journal")
def exchange_journal(enterprise_id: str = Query(...), limit: int = Query(default=50, ge=1, le=500)) -> dict[str, Any]:
    def run():
        with pf.get_db() as (db, mode):
            rows = pf._q(db, "SELECT * FROM platform_exchange_journal WHERE enterprise_id = ? ORDER BY created_at DESC LIMIT ?", (enterprise_id, limit))
        return {"items": rows}
    return _wrap(run)


@router.get("/box/status")
def box_status() -> dict[str, Any]:
    return _wrap(pf.box_status)


@router.post("/box/backup")
def box_backup(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    def run():
        result = pf.backup_data(note=str(body.get("note") or ""))
        gen.log_event(str(body.get("enterprise_id") or ""), "box", "info", "Создана резервная копия", result["name"], str(body.get("actor") or ""))
        return result
    return _wrap(run)


@router.get("/box/events")
def box_events(enterprise_id: str = Query(default=""), limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    return _wrap(lambda: gen.list_events(enterprise_id, limit))


@router.post("/box/schedule")
def box_schedule(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: gen.set_backup_schedule(body))


@router.post("/box/backups/verify")
def box_backup_verify(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: gen.verify_backup(str(body.get("name") or "")))


@router.post("/box/backups/restore")
def box_backup_restore(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: gen.restore_backup_new_enterprise(str(body.get("name") or ""), str(body.get("new_name") or ""), str(body.get("source_enterprise_id") or ""), str(body.get("actor") or "")))


@router.get("/search")
def global_search(enterprise_id: str = Query(...), query: str = Query(...), limit: int = Query(default=40, ge=1, le=100)) -> dict[str, Any]:
    return _wrap(lambda: gen.global_search(enterprise_id, query, limit))


@router.get("/knowledge/context/{entity_type}/{entity_id}")
def knowledge_context(entity_type: str, entity_id: str) -> dict[str, Any]:
    return _wrap(lambda: gen.object_context(entity_type, entity_id))


@router.get("/knowledge/handover")
def knowledge_handover(enterprise_id: str = Query(...), department_id: str = Query(default=""), title: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: gen.onboarding_pack(enterprise_id, department_id, title))


@router.get("/knowledge/handover.pdf")
def knowledge_handover_pdf(enterprise_id: str = Query(...), department_id: str = Query(default=""), title: str = Query(default="")) -> Response:
    return _wrap(lambda: Response(content=gen.onboarding_pack_pdf(enterprise_id, department_id, title), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="kardon-handover.pdf"'}))


@router.get("/knowledge/duplicates")
def knowledge_duplicates(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: gen.duplicate_candidates(enterprise_id))


@router.get("/knowledge/insights")
def knowledge_insights(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: gen.knowledge_insights(enterprise_id))


@router.get("/land/economics/{parcel_id}")
def land_economics(parcel_id: str) -> dict[str, Any]:
    return _wrap(lambda: gen.parcel_economics(parcel_id))


@router.get("/land/economics")
def land_economics_compare(enterprise_id: str = Query(...), ids: str = Query(default="")) -> dict[str, Any]:
    parcel_ids = [item.strip() for item in ids.split(",") if item.strip()]
    return _wrap(lambda: gen.compare_parcels(enterprise_id, parcel_ids or None))


@router.get("/export/bundle")
def export_bundle(enterprise_id: str = Query(...)) -> Response:
    def run():
        content, filename = gen.export_bundle(enterprise_id)
        return Response(content=content, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
    return _wrap(run)


@router.post("/import/batch/preview")
async def import_batch_preview(
    files: list[UploadFile] = File(...),
    enterprise_id: str = Form(...),
    mode: str = Form(default="documents"),
    ocr: bool = Form(default=True),
) -> dict[str, Any]:
    payload = [(file.filename or "file", await file.read()) for file in files]
    return _wrap(lambda: gen.batch_import_preview(enterprise_id, payload, mode=mode, ocr=ocr))


@router.post("/import/batch/confirm")
async def import_batch_confirm(
    files: list[UploadFile] = File(...),
    enterprise_id: str = Form(...),
    mode: str = Form(default="documents"),
    ocr: bool = Form(default=True),
    actor: str = Form(default=""),
) -> dict[str, Any]:
    payload = [(file.filename or "file", await file.read()) for file in files]
    return _wrap(lambda: gen.batch_import_confirm(enterprise_id, payload, mode=mode, ocr=ocr, actor=actor))


@router.get("/import/jobs")
def import_jobs(enterprise_id: str = Query(...), limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return _wrap(lambda: {"items": gen.list_import_jobs(enterprise_id, limit)})


@router.post("/import/jobs/{job_id}/cancel")
def import_job_cancel(job_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: gen.cancel_import_job(job_id, str(body.get("enterprise_id") or ""), str(body.get("actor") or "")))


@router.get("/adapters")
def adapters_list() -> dict[str, Any]:
    return _wrap(adapters.list_adapters)


@router.post("/adapters/register")
def adapters_register(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: adapters.register_adapter(body))


@router.delete("/adapters/{adapter_id}")
def adapters_delete(adapter_id: str) -> dict[str, Any]:
    return _wrap(lambda: adapters.delete_adapter(adapter_id))


@router.post("/adapters/{adapter_id}/preview")
async def adapters_preview(adapter_id: str, file: UploadFile = File(...), enterprise_id: str = Form(...)) -> dict[str, Any]:
    content = await file.read()
    return _wrap(lambda: adapters.preview_adapter(enterprise_id, adapter_id, file.filename or "table.csv", content))


@router.post("/adapters/{adapter_id}/apply")
async def adapters_apply(adapter_id: str, file: UploadFile = File(...), enterprise_id: str = Form(...), mapping: str = Form(default="{}"), actor: str = Form(default="")) -> dict[str, Any]:
    content = await file.read()
    mapping_parsed = json.loads(mapping or "{}")
    return _wrap(lambda: adapters.apply_adapter(enterprise_id, adapter_id, file.filename or "table.csv", content, mapping_parsed if isinstance(mapping_parsed, dict) else {}, actor))


@router.get("/auth/status")
def auth_status(enterprise_id: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: users.auth_status(enterprise_id))


@router.post("/auth/mode")
def auth_mode(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: users.set_corporate_auth(bool(body.get("enabled")), str(body.get("actor") or "")))


@router.post("/auth/login")
def auth_login(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: users.login(str(body.get("enterprise_id") or ""), str(body.get("username") or ""), str(body.get("password") or "")))


@router.post("/auth/logout")
def auth_logout(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: users.logout(str(body.get("token") or "")))


@router.get("/users")
def users_list(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: {"items": users.list_users(enterprise_id), "roles": {key: value["label"] for key, value in users.ROLES.items()}})


@router.post("/users")
def users_create(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    return _wrap(lambda: users.create_user(enterprise_id, body, str(body.get("actor") or "")))


@router.patch("/users/{user_id}")
def users_update(user_id: str, body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    return _wrap(lambda: users.update_user(user_id, body, str(body.get("actor") or "")))


@router.delete("/users/{user_id}")
def users_delete(user_id: str, actor: str = Query(default="")) -> dict[str, Any]:
    return _wrap(lambda: users.delete_user(user_id, actor))


# ------------------------------------------------- KARDON Foundation endpoints


@router.get("/enterprise/passport")
def enterprise_passport(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: gen.enterprise_passport(enterprise_id))


@router.get("/reports/enterprise-passport.pdf")
def report_enterprise_passport(enterprise_id: str = Query(...)) -> Response:
    def run():
        pdf = gen.enterprise_passport_pdf(enterprise_id)
        return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="kardon-enterprise-passport.pdf"'})
    return _wrap(run)


@router.get("/knowledge/entity-links")
def entity_links(enterprise_id: str = Query(...)) -> dict[str, Any]:
    return _wrap(lambda: gen.entity_resolution_candidates(enterprise_id))


@router.post("/knowledge/entity-links/confirm")
def entity_link_confirm(body: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    enterprise_id = str(body.get("enterprise_id") or "")
    return _wrap(lambda: gen.confirm_entity_link(enterprise_id, body, str(body.get("actor") or "")))


@router.get("/adapters/export")
def adapters_export(enterprise_id: str = Query(...), entity: str = Query(default="equipment"), format: str = Query(default="json")) -> Response:
    def run():
        content, media, filename = adapters.export_normalized(enterprise_id, entity, format)
        return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
    return _wrap(run)
