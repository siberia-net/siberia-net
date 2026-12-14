"""Продуктовые API: диагностика, бэкапы, поиск, culling и сравнение моделей."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from kardon.core import annotation_studio
from kardon.core import culling
from kardon.core import delta
from kardon.core import diagnostics
from kardon.core import fts
from kardon.core import organization
from kardon.core import pdf_diff
from kardon.core import plugins
from kardon.core import search
from kardon.core import storage
from kardon.core import workspace
from kardon.lab.objects import ObjectsModelUnavailable, analyze_objects
from kardon.version import __version__
from kardon.vision.pipeline import analyze_image

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
MODELS = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
APP_VERSION = __version__
router = APIRouter(prefix="/api", tags=["product"])


class BackupIn(BaseModel):
    note: str = ""
    include_reports: bool = True


class RestoreIn(BaseModel):
    name: str


class DeltaIn(BaseModel):
    note: str = ""


class CompareIn(BaseModel):
    analysis_id: str
    thresholds: list[float] = Field(default_factory=lambda: [0.5, 0.85])


class AnnotationIn(BaseModel):
    payload: dict
    name: str = ""
    note: str = ""


class OrganizationIn(BaseModel):
    name: str = ""
    unit: str = ""
    footer: str = ""
    logo_data_url: str | None = None


class PluginRunIn(BaseModel):
    project_id: str = ""
    text: str = ""


class PluginToggleIn(BaseModel):
    enabled: bool = True


class PluginInstallIn(BaseModel):
    manifest: dict


@router.get("/diagnostics")
def diagnostics_snapshot(deep: bool = Query(default=False)) -> dict:
    return diagnostics.snapshot(
        version=APP_VERSION,
        data_dir=DATA,
        models_dir=MODELS,
        db_path=storage.DEFAULT_DB,
        deep=deep,
    )


@router.get("/backups")
def backups() -> dict:
    return {"items": diagnostics._list_backups(DATA), "dir": str(DATA / "backups")}


@router.post("/backup")
def create_backup(payload: BackupIn) -> dict:
    try:
        result = diagnostics.backup(
            data_dir=DATA,
            db_path=storage.DEFAULT_DB,
            note=payload.note,
            include_reports=payload.include_reports,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_create", "database", {"name": result["name"], "note": payload.note})
    return result


@router.post("/restore")
def restore_backup(payload: RestoreIn) -> dict:
    name = Path(payload.name).name
    if name != payload.name or not name.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Укажите имя ZIP-файла из папки backups.")
    folder = (DATA / "backups").resolve()
    candidate = (folder / name).resolve()
    if folder not in candidate.parents:
        raise HTTPException(status_code=400, detail="Бэкап должен лежать в папке backups.")
    if not candidate.exists():
        raise HTTPException(status_code=404, detail="Бэкап не найден.")
    try:
        result = diagnostics.restore(
            archive_path=candidate,
            data_dir=DATA,
            db_path=storage.DEFAULT_DB,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_restore", "database", {"name": payload.name})
    return result


@router.get("/backups/delta")
def delta_snapshots() -> dict:
    return {"items": delta.list_snapshots(DATA), "dir": str(DATA / "backups" / "delta")}


@router.post("/backups/delta")
def create_delta(payload: DeltaIn) -> dict:
    try:
        result = delta.snapshot(data_dir=DATA, db_path=storage.DEFAULT_DB, note=payload.note)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_create", "delta", {"id": result["id"], "note": payload.note})
    return result


@router.post("/backups/delta/{snapshot_id}/restore")
def restore_delta(snapshot_id: str) -> dict:
    try:
        result = delta.restore(data_dir=DATA, db_path=storage.DEFAULT_DB, snapshot_id=snapshot_id)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_restore", "delta", {"id": snapshot_id})
    try:
        fts.rebuild(DATA, storage.DEFAULT_DB)
    except Exception:
        pass
    return result


@router.get("/search")
def search_everything(q: str = Query(..., min_length=1, max_length=300), limit: int = Query(default=40, ge=1, le=200)) -> dict:
    result = search.search(q, limit=limit)
    try:
        result["documents"] = fts.search(DATA, q, limit=min(limit, 20))
    except (OSError, ValueError):
        result["documents"] = []
    return result


@router.post("/search/rebuild")
def rebuild_search() -> dict:
    return fts.rebuild(DATA, storage.DEFAULT_DB)


@router.get("/series/{series_id}/culling")
def series_culling(series_id: str) -> dict:
    try:
        return culling.series_culling(series_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/projects/{project_id}/culling")
def project_culling(project_id: str) -> dict:
    try:
        return culling.project_culling(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _analysis_or_404(analysis_id: str):
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Кадр не найден в архиве.")
    return item


@router.get("/annotation-studio/{analysis_id}")
def annotation_get(analysis_id: str) -> dict:
    item = _analysis_or_404(analysis_id)
    stored = workspace.get_annotation(analysis_id)
    payload = stored["payload"] if stored else annotation_studio.empty_payload(item.width, item.height)
    return {
        "analysis_id": analysis_id,
        "source_id": item.source_id,
        "width": item.width,
        "height": item.height,
        "image_url": f"/api/analysis/{analysis_id}/image",
        "exists": stored is not None,
        "updated_at": stored["updated_at"] if stored else None,
        "payload": payload,
        "note": "Ручные пометки хранятся локально и не меняют результат модели.",
    }


def _decorate_annotation(analysis_id: str, saved: dict) -> dict:
    item = _analysis_or_404(analysis_id)
    saved["source_id"] = item.source_id
    saved["image_url"] = f"/api/analysis/{analysis_id}/image"
    saved["width"] = saved.get("width") or item.width
    saved["height"] = saved.get("height") or item.height
    saved["exists"] = True
    return saved


@router.put("/annotation-studio/{analysis_id}")
def annotation_save(analysis_id: str, body: AnnotationIn) -> dict:
    item = _analysis_or_404(analysis_id)
    try:
        payload = annotation_studio.validate(body.payload, width=item.width, height=item.height)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        saved = workspace.save_annotation(
            analysis_id,
            payload,
            name=body.name or item.source_id,
            note=body.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append(
        "annotation_save",
        f"analysis:{analysis_id}",
        {"version_id": saved.get("version_id"), "shapes": len(payload["shapes"]), "note": body.note[:160]},
    )
    try:
        fts.index_annotation(DATA, analysis_id, storage.DEFAULT_DB)
    except Exception:
        pass
    return _decorate_annotation(analysis_id, saved)


@router.get("/annotation-studio/{analysis_id}/versions")
def annotation_versions(analysis_id: str, limit: int = Query(default=40, ge=1, le=200)) -> dict:
    _analysis_or_404(analysis_id)
    return {
        "items": workspace.list_annotation_versions(analysis_id, limit=limit),
        "current": workspace.get_annotation(analysis_id),
    }


@router.post("/annotation-studio/versions/{version_id}/restore")
def annotation_restore(version_id: str) -> dict:
    try:
        restored = workspace.restore_annotation_version(version_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _decorate_annotation(restored["analysis_id"], restored)


def _export_annotation(analysis_id: str, payload: dict, fmt: str, *, stem: str = "") -> FileResponse | JSONResponse:
    if fmt == "json":
        return JSONResponse(payload)
    if fmt not in ("png", "pdf"):
        raise HTTPException(status_code=400, detail="Поддерживаются форматы png, pdf и json.")
    item = _analysis_or_404(analysis_id)
    try:
        result = annotation_studio.export(
            analysis_id=analysis_id,
            image_path=item.image_path,
            payload=payload,
            output_dir=DATA / "exports" / "annotations",
            fmt=fmt,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    path = Path(result["path"])
    media = "application/pdf" if fmt == "pdf" else "image/png"
    return FileResponse(
        path,
        media_type=media,
        filename=f"KARDON-{stem or analysis_id}.{fmt}",
    )


@router.get("/annotation-studio/{analysis_id}/export", response_model=None)
def annotation_export(
    analysis_id: str,
    format: str = Query(default="png", pattern="^(png|pdf|json)$"),
):
    stored = workspace.get_annotation(analysis_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Сначала сохраните разметку.")
    return _export_annotation(analysis_id, stored["payload"], format)


@router.get("/annotation-studio/versions/{version_id}/export", response_model=None)
def annotation_version_export(
    version_id: str,
    format: str = Query(default="png", pattern="^(png|pdf|json)$"),
):
    version = workspace.get_annotation_version(version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="Версия разметки не найдена.")
    return _export_annotation(version["analysis_id"], version["payload"], format, stem=version_id)


@router.get("/organization")
def organization_get() -> dict:
    profile = organization.load(DATA)
    return {**profile, "logo_url": "/api/organization/logo" if profile.get("logo") else None}


@router.put("/organization")
def organization_save(body: OrganizationIn) -> dict:
    try:
        profile = organization.save(DATA, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("organization_save", "settings", {"name": profile.get("name", "")})
    return {**profile, "logo_url": "/api/organization/logo" if profile.get("logo") else None}


@router.get("/organization/logo")
def organization_logo() -> FileResponse:
    path = organization.logo_path(DATA)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Логотип не загружен.")
    return FileResponse(path, media_type="image/png", filename="kardon-logo.png")


@router.post("/support-bundle")
def create_support_bundle() -> dict:
    try:
        result = diagnostics.support_bundle(
            version=APP_VERSION,
            data_dir=DATA,
            models_dir=MODELS,
            db_path=storage.DEFAULT_DB,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("support_bundle", "diagnostics", {"name": result["name"]})
    return {**result, "download_url": f"/api/support-bundles/{result['name']}"}


@router.get("/support-bundles")
def support_bundles() -> dict:
    return {"items": diagnostics.list_support_bundles(DATA)}


@router.get("/support-bundles/{name}")
def support_bundle_download(name: str) -> FileResponse:
    clean = Path(name).name
    if clean != name or not clean.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Некорректное имя пакета.")
    path = (DATA / "support" / clean).resolve()
    if (DATA / "support").resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Пакет не найден.")
    return FileResponse(path, media_type="application/zip", filename=clean)


@router.post("/plugins/{plugin_id}/run")
def plugin_run(plugin_id: str, body: PluginRunIn) -> dict:
    try:
        result = plugins.run(plugin_id, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("plugin_run", f"plugin:{plugin_id}", {"project_id": body.project_id, "rows": result.get("rows", 0)})
    return result


@router.post("/plugins/{plugin_id}/toggle")
def plugin_toggle(plugin_id: str, body: PluginToggleIn) -> dict:
    try:
        return plugins.set_enabled(plugin_id, body.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/plugins/install")
def plugin_install(body: PluginInstallIn) -> dict:
    try:
        result = plugins.install(body.manifest)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("plugin_install", f"plugin:{result['id']}", {"type": result.get("type", "")})
    return result


@router.delete("/plugins/{plugin_id}")
def plugin_delete(plugin_id: str) -> dict:
    try:
        result = plugins.delete(plugin_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("plugin_delete", f"plugin:{plugin_id}", {})
    return result


def _report_summary(report_id: str) -> dict | None:
    folder = DATA / "reports" / report_id
    data_path = folder / "kardon-report.json"
    if not data_path.exists():
        return None
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    frames = data.get("frames") or []
    findings = sum(len(frame.get("detections") or []) for frame in frames)
    return {
        "report_id": report_id,
        "title": data.get("title") or "Отчёт",
        "project": data.get("project") or "",
        "generated_at": data.get("generated_at") or "",
        "frames": len(frames),
        "findings": findings,
        "frame_ids": [frame.get("analysis_id") for frame in frames if frame.get("analysis_id")],
        "signed": (folder / "kardon-report.sig").exists(),
        "pdf_url": f"/api/reports/{report_id}/pdf",
        "json_url": f"/api/reports/{report_id}/json",
        "zip_url": f"/api/reports/{report_id}/zip",
        "verify_url": f"/api/reports/{report_id}/verify",
    }


@router.get("/version")
def version_info() -> dict:
    return {
        "name": "KARDON",
        "version": APP_VERSION,
        "channel": os.environ.get("KARDON_CHANNEL", "stable"),
        "updates": "github",
        "platform": "windows" if os.name == "nt" else "linux",
    }


@router.get("/reports")
def reports_history(limit: int = Query(default=30, ge=1, le=200)) -> dict:
    folder = DATA / "reports"
    items = []
    if folder.exists():
        for path in sorted((entry for entry in folder.iterdir() if entry.is_dir() and entry.name.startswith("RPT-")), reverse=True)[:limit]:
            item = _report_summary(path.name)
            if item:
                items.append(item)
    return {"items": items, "total": len(items)}


@router.get("/reports/compare")
def reports_compare(a: str = Query(..., min_length=1), b: str = Query(..., min_length=1)) -> dict:
    left = _report_summary(Path(a).name)
    right = _report_summary(Path(b).name)
    if left is None or right is None:
        raise HTTPException(status_code=404, detail="Один из отчётов не найден.")
    left_frames = set(left["frame_ids"])
    right_frames = set(right["frame_ids"])
    changes = []
    if left["title"] != right["title"]:
        changes.append({"kind": "title", "label": "Заголовок", "from": left["title"], "to": right["title"]})
    if left["project"] != right["project"]:
        changes.append({"kind": "project", "label": "Проект", "from": left["project"], "to": right["project"]})
    for frame_id in sorted(right_frames - left_frames):
        changes.append({"kind": "frame_added", "label": "Добавлен кадр", "value": frame_id})
    for frame_id in sorted(left_frames - right_frames):
        changes.append({"kind": "frame_removed", "label": "Удалён кадр", "value": frame_id})
    if left["findings"] != right["findings"]:
        changes.append(
            {
                "kind": "findings",
                "label": "Число находок",
                "from": left["findings"],
                "to": right["findings"],
            }
        )
    return {
        "left": left,
        "right": right,
        "changes": changes,
        "note": "Сравниваются только паспорт и состав отчёта. Изображения и PDF не изменяются.",
    }


def _report_dir(name: str) -> Path:
    clean = Path(name).name
    if clean != name or not clean.startswith("RPT-"):
        raise HTTPException(status_code=400, detail="Некорректный номер отчёта.")
    folder = (DATA / "reports" / clean).resolve()
    root = (DATA / "reports").resolve()
    if root not in folder.parents:
        raise HTTPException(status_code=400, detail="Отчёт вне каталога отчётов.")
    return folder


@router.get("/reports/visual-diff")
def reports_visual_diff(a: str = Query(..., min_length=1), b: str = Query(..., min_length=1)) -> dict:
    left_folder = _report_dir(a)
    right_folder = _report_dir(b)
    left_pdf = left_folder / "kardon-report.pdf"
    right_pdf = right_folder / "kardon-report.pdf"
    if not left_pdf.exists() or not right_pdf.exists():
        raise HTTPException(status_code=404, detail="PDF одного из отчётов не найден.")
    try:
        result = pdf_diff.compare(
            left_id=left_folder.name,
            right_id=right_folder.name,
            left_pdf=left_pdf,
            right_pdf=right_pdf,
            output_root=DATA / "exports" / "report-diff",
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Не удалось сравнить PDF: {exc}") from exc
    return result


@router.get("/reports/visual-diff/{diff_id}/{kind}/{page}")
def reports_visual_diff_page(diff_id: str, kind: str, page: int) -> FileResponse:
    try:
        path = pdf_diff.image(DATA / "exports" / "report-diff", diff_id, kind, page)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Страница сравнения не найдена.") from exc
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


def _describe(item) -> dict:
    detections = []
    for detection in getattr(item, "detections", []) or []:
        detections.append(
            {
                "class_name": detection.class_name,
                "confidence": detection.confidence,
                "x1": detection.x1,
                "y1": detection.y1,
                "x2": detection.x2,
                "y2": detection.y2,
            }
        )
    return {
        "category": getattr(item, "category", ""),
        "confidence": getattr(item, "confidence", None),
        "detections": detections,
        "model_id": getattr(getattr(item, "model", None), "model_id", ""),
        "status": getattr(item, "status", ""),
        "degraded": (getattr(item, "meta", {}) or {}).get("degraded", ""),
    }


@router.post("/models/compare")
def compare_models(payload: CompareIn) -> dict:
    item = storage.get(payload.analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    path = Path(item.image_path)
    if not path.exists():
        raise HTTPException(status_code=410, detail="Файл кадра отсутствует на диске.")

    runs = []
    started = time.perf_counter()
    try:
        fire = analyze_image(path, source_id=item.source_id, persist=False)
        runs.append(
            {
                "key": "fire-smoke",
                "title": "Огонь и дым",
                "ok": True,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                **_describe(fire),
            }
        )
    except Exception as exc:  # noqa: BLE001
        runs.append({"key": "fire-smoke", "title": "Огонь и дым", "ok": False, "reason": str(exc)[:240]})

    started = time.perf_counter()
    try:
        objects = analyze_objects(path, source_id=item.source_id, persist=False)
        runs.append(
            {
                "key": "objects",
                "title": "Объекты",
                "ok": True,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                **_describe(objects),
            }
        )
    except ObjectsModelUnavailable as exc:
        runs.append(
            {
                "key": "objects",
                "title": "Объекты",
                "ok": False,
                "degraded": "objects_model_unavailable",
                "reason": str(exc)[:240],
            }
        )
    except Exception as exc:  # noqa: BLE001
        runs.append({"key": "objects", "title": "Объекты", "ok": False, "reason": str(exc)[:240]})

    return {
        "analysis_id": payload.analysis_id,
        "source_id": item.source_id,
        "thumb_url": f"/api/analysis/{payload.analysis_id}/thumb",
        "runs": runs,
        "note": "Сравнение выполняется на одном кадре; результаты не сохраняются в архив.",
    }
