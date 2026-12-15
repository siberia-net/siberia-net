"""KARDON Demo Experience API: catalog, lifecycle, materials and isolated proxy."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from kardon.core import demo_experience as demo

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.get("/catalog")
def demo_catalog() -> dict[str, Any]:
    try:
        return demo.catalog()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/status")
def demo_status() -> dict[str, Any]:
    return demo.status()


@router.post("/prepare")
def demo_prepare(wait: bool = Query(default=False)) -> dict[str, Any]:
    try:
        return demo.prepare(wait=wait)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/reset")
def demo_reset(wait: bool = Query(default=False)) -> dict[str, Any]:
    try:
        return demo.reset(wait=wait)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/delete")
def demo_delete() -> dict[str, Any]:
    try:
        return demo.delete()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/visibility")
def demo_visibility(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    if "visible" not in payload:
        raise HTTPException(status_code=422, detail="Нужно поле visible.")
    return demo.set_visible(bool(payload.get("visible")))


@router.get("/materials/{material_id}")
def demo_material(material_id: str) -> FileResponse:
    try:
        path, material, media_type = demo.material_file_info(material_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(
        path,
        media_type=media_type,
        filename=path.name,
        content_disposition_type="inline",
        headers={"Cache-Control": "public, max-age=86400", "X-KARDON-Demo-Material": str(material.get("id"))},
    )


@router.api_route("/backend/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def demo_backend(path: str, request: Request) -> Response:
    if not path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Демонстрационный API не найден.")
    if demo._is_worker():
        raise HTTPException(status_code=503, detail="Вложенный демо-прокси недоступен.")
    body = await request.body()
    headers = {key.lower(): value for key, value in request.headers.items()}
    try:
        status_code, content, response_headers = await run_in_threadpool(
            demo.backend_request,
            request.method,
            path,
            query=request.url.query,
            headers=headers,
            content=body,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Демонстрационный профиль недоступен: {exc}") from exc
    return Response(content=content, status_code=status_code, headers=response_headers)
