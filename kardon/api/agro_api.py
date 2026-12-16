"""Agro planning API. Offline analytics only, no flight control.

The demo field is synthetic and clearly labelled as such. Plans stay in memory
for the session; a human must approve a plan before any export.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import asdict, replace
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from kardon.agro.ask import ask as ask_farm
from kardon.agro.contracts import (
    DronePassport,
    MissionPlan,
    MissionTask,
    Sector,
    approve,
    request_review,
)
from kardon.agro.demo import make_demo_field
from kardon.agro.exchange import build_packet, render
from kardon.agro.export import PlanNotApproved, to_csv, to_exchange_xml, to_json
from kardon.agro.models import (
    active_model_id,
    available_models,
    model_dir,
    select_model,
)
from kardon.agro.one_c import build_payload, load_config, validate_payload
from kardon.agro.one_c import send as send_to_1c
from kardon.agro.planner import compare_strategies, plan_field
from kardon.agro.report import (
    ReportUnavailable,
    build_farm_pdf,
    build_field_pdf,
    build_plan_pdf,
    build_service_pdf,
)
from kardon.agro.risk import ModelUnavailable
from kardon.agro.store import (
    ensure_demo_equipment,
    ensure_demo_field,
    equipment_anomalies,
    find_exchange,
    get_equipment,
    get_field,
    get_observation,
    get_plan,
    get_setting,
    list_confirmed_observations,
    list_equipment,
    list_exchanges,
    list_fields,
    list_measurements,
    list_observations,
    list_plans,
    list_service,
    observation_detail,
    observation_history,
    review_observation,
    save_equipment,
    save_exchange,
    save_field,
    save_measurement,
    save_observation,
    save_plan,
    save_service,
    search_observations,
    set_setting,
)
from kardon.agro.vision import AgroVisionModel

router = APIRouter(prefix='/api/agro', tags=['agro'])

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('KARDON_DATA_DIR') or ROOT / 'data')

_lock = threading.Lock()
_field = make_demo_field(seed=7)
_plans: dict[str, MissionPlan] = {}
_plan_seq = 0
_vision: AgroVisionModel | None = None


class PlanRequest(BaseModel):
    budget_l: float | None = Field(default=None, ge=1, le=500)
    wind_ms: float | None = Field(default=None, ge=0, le=30)
    seed: int = Field(default=7, ge=0, le=10_000)


class ApproveRequest(BaseModel):
    operator: str = Field(min_length=2, max_length=120)


class FieldCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    crop: str = Field(default='', max_length=80)
    season: str = Field(default='', max_length=20)
    area_ha: float = Field(gt=0, le=100_000)
    soil: str = Field(default='', max_length=200)
    notes: str = Field(default='', max_length=2000)
    project_id: str = Field(default='', max_length=80)


class EquipmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(min_length=1, max_length=60)
    serial: str = Field(default='', max_length=80)
    year: int = Field(default=0, ge=0, le=2100)
    hours: float = Field(default=0, ge=0, le=1_000_000)
    status: Literal['OK', 'WARN', 'CRITICAL'] = 'OK'
    next_service: str = Field(default='', max_length=40)
    notes: str = Field(default='', max_length=2000)


class MeasurementCreate(BaseModel):
    metric: Literal['temperature', 'vibration', 'pressure', 'current']
    value: float = Field(ge=-1_000_000, le=1_000_000)
    recorded_at: str = Field(default='', max_length=40)


class RoleRequest(BaseModel):
    role: Literal['viewer', 'operator', 'expert']


class ReviewRequest(BaseModel):
    decision: Literal['confirm', 'correct', 'reject', 'defer', 'needs_survey']
    crop: str = Field(default='', max_length=80)
    disease: str = Field(default='', max_length=120)
    reviewer: str = Field(default='', max_length=120)
    note: str = Field(default='', max_length=1000)


class OneCSendRequest(BaseModel):
    dry_run: bool = True
    confirm: bool = False


class ServiceCreate(BaseModel):
    kind: Literal['maintenance', 'repair', 'inspection']
    description: str = Field(min_length=1, max_length=500)
    hours: float = Field(default=0, ge=0, le=1_000_000)
    cost: float = Field(default=0, ge=0, le=1_000_000_000)
    performed_at: str = Field(default='', max_length=40)


def _fleet_for_budget(
    fleet: tuple[DronePassport, ...], budget_l: float | None
) -> tuple[DronePassport, ...]:
    available = sum(drone.tank_l for drone in fleet if drone.can_treat)
    if budget_l is None or budget_l >= available:
        return fleet
    ratio = budget_l / available
    adjusted: list[DronePassport] = []
    for drone in fleet:
        if not drone.can_treat:
            adjusted.append(drone)
            continue
        tank = max(0.5, round(drone.tank_l * ratio, 2))
        adjusted.append(
            replace(
                drone,
                tank_l=tank,
                tank_capacity_l=max(drone.tank_capacity_l, tank),
            )
        )
    return tuple(adjusted)


def _sectors_for_wind(
    sectors: tuple[Sector, ...], wind_ms: float | None
) -> tuple[Sector, ...]:
    if wind_ms is None:
        return sectors
    return tuple(replace(sector, wind_ms=wind_ms) for sector in sectors)


def _field_payload(
    sectors: tuple[Sector, ...], fleet: tuple[DronePassport, ...]
) -> dict[str, object]:
    return {
        'id': 'demo-field',
        'title': 'Демо-поле · 100 секторов',
        'synthetic': True,
        'area_ha': round(sum(sector.area_ha for sector in sectors), 2),
        'candidates': len(_field.findings),
        'problem_sectors': len(_field.truth),
        'sectors': [
            {
                'sector_id': sector.sector_id,
                'lat': sector.lat,
                'lon': sector.lon,
                'crop': sector.crop,
                'area_ha': sector.area_ha,
                'wind_ms': sector.wind_ms,
                'moisture': sector.moisture,
                'history': sector.history,
            }
            for sector in sectors
        ],
        'fleet': [
            {
                **asdict(drone),
                'available': drone.available,
                'can_scout': drone.can_scout,
                'can_treat': drone.can_treat,
            }
            for drone in fleet
        ],
    }


def _plan_from_payload(payload: dict[str, Any]) -> MissionPlan:
    tasks = tuple(MissionTask(**task) for task in payload['tasks'])
    return MissionPlan(
        plan_id=str(payload['plan_id']),
        state=payload['state'],
        tasks=tasks,
        skipped=dict(payload.get('skipped', {})),
        drained_l=dict(payload.get('drained_l', {})),
        pheromone=dict(payload.get('pheromone', {})),
        seed=int(payload.get('seed', 0)),
        approved_by=str(payload.get('approved_by', '')),
    )


def _load_plan(plan_id: str) -> MissionPlan | None:
    plan = _plans.get(plan_id)
    if plan is None:
        stored = get_plan(plan_id)
        if stored is not None:
            plan = _plan_from_payload(stored)
            _plans[plan_id] = plan
    return plan


def _plan_payload(plan: MissionPlan) -> dict[str, object]:
    treat = plan.treat_tasks
    return {
        'plan_id': plan.plan_id,
        'state': plan.state,
        'approved_by': plan.approved_by,
        'model': 'heuristic-v1',
        'seed': plan.seed,
        'tasks': [asdict(task) for task in plan.tasks],
        'scout_count': len(plan.scout_tasks),
        'treat_count': len(treat),
        'liters': round(sum(task.volume_l for task in treat), 2),
        'skipped': plan.skipped,
        'drained_l': plan.drained_l,
        'pheromone': plan.pheromone,
    }


def _comparison_payload(
    sectors: tuple[Sector, ...],
    fleet: tuple[DronePassport, ...],
    seed: int,
) -> list[dict[str, object]]:
    rows = compare_strategies(
        sectors, _field.findings, _field.rules, fleet, _field.truth, seed=seed
    )
    return [
        {
            'name': row.name,
            'selected': row.selected,
            'positive': row.positive,
            'liters': row.liters,
            'expected': row.expected,
        }
        for row in rows
    ]


@router.get('/field')
def field_overview() -> dict[str, object]:
    with _lock:
        fleet = _fleet_for_budget(_field.fleet, None)
        return {
            'field': _field_payload(_field.sectors, fleet),
            'comparison': _comparison_payload(_field.sectors, fleet, 7),
        }


@router.post('/plan')
def build_plan(body: PlanRequest) -> dict[str, object]:
    global _plan_seq
    with _lock:
        sectors = _sectors_for_wind(_field.sectors, body.wind_ms)
        fleet = _fleet_for_budget(_field.fleet, body.budget_l)
        draft = plan_field(
            sectors,
            _field.findings,
            _field.rules,
            fleet,
            seed=body.seed,
        )
        _plan_seq += 1
        draft = replace(draft, plan_id=f'plan-{_plan_seq:04d}')
        _plans[draft.plan_id] = draft
        save_plan(
            draft.plan_id, draft.state, draft.approved_by, _plan_payload(draft)
        )
        return {
            'field': _field_payload(sectors, fleet),
            'plan': _plan_payload(draft),
            'comparison': _comparison_payload(sectors, fleet, body.seed),
        }


@router.get('/plans')
def plans(limit: int = 10) -> dict[str, object]:
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..100')
    return {'items': list_plans(limit)}


@router.get('/plans/{plan_id}')
def plan_detail(plan_id: str) -> dict[str, object]:
    plan = get_plan(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail='план не найден')
    return {'plan': plan}


@router.post('/plans/{plan_id}/approve')
def approve_plan(plan_id: str, body: ApproveRequest) -> dict[str, object]:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        if get_setting('agro_role', 'operator') == 'viewer':
            raise HTTPException(
                status_code=403, detail='роль viewer не может утверждать план'
            )
        if plan.state == 'APPROVED':
            return {'plan': _plan_payload(plan)}
        if plan.state == 'DRAFT':
            plan = request_review(plan)
        try:
            plan = approve(plan, body.operator.strip())
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        _plans[plan_id] = plan
        save_plan(plan.plan_id, plan.state, plan.approved_by, _plan_payload(plan))
        return {'plan': _plan_payload(plan)}


@router.get('/plans/{plan_id}/export')
def export_plan(
    plan_id: str,
    format: Literal['csv', 'json', 'xml'] = 'csv',
) -> Response:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        try:
            content = {
                'csv': lambda: to_csv(plan),
                'json': lambda: to_json(plan),
                'xml': lambda: to_exchange_xml(plan),
            }[format]()
        except PlanNotApproved as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
    media = {
        'csv': 'text/csv; charset=utf-8',
        'json': 'application/json; charset=utf-8',
        'xml': 'application/xml; charset=utf-8',
    }[format]
    return Response(
        content=content,
        media_type=media,
        headers={
            'Content-Disposition': (
                f'attachment; filename="{plan.plan_id}.{format}"'
            )
        },
    )


@router.get('/plans/{plan_id}/report.pdf')
def plan_report(plan_id: str) -> Response:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        if plan.state != 'APPROVED':
            raise HTTPException(
                status_code=409, detail='PDF доступен только для утверждённого плана'
            )
        sectors = {sector.sector_id: sector for sector in _field.sectors}
        try:
            data = build_plan_pdf(plan, sectors)
        except ReportUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(
        content=data,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="{plan.plan_id}.pdf"'
        },
    )


@router.get('/plans/{plan_id}/exchange/preview')
def exchange_preview(plan_id: str) -> dict[str, object]:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        sectors = {sector.sector_id: sector for sector in _field.sectors}
        packet = build_packet(plan, sectors)
    return packet.summary()


@router.get('/plans/{plan_id}/exchange')
def exchange_file(
    plan_id: str,
    format: Literal['csv', 'json', 'xml'] = 'xml',
    force: bool = False,
) -> Response:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        sectors = {sector.sector_id: sector for sector in _field.sectors}
        packet = build_packet(plan, sectors)
        if not packet.valid:
            raise HTTPException(
                status_code=409, detail='; '.join(packet.issues)
            )
        existing = find_exchange(plan_id, packet.sha256)
        duplicate = existing is not None and not force
        if duplicate and existing is not None:
            exchange_id = str(existing['id'])
        else:
            exchange_id = save_exchange(
                plan_id=plan_id,
                fmt=format,
                sha256=packet.sha256,
                rows=len(packet.rows),
                liters=packet.liters,
                message='; '.join(packet.warnings),
            )
        content = render(packet, plan, format)
    media = {
        'csv': 'text/csv; charset=utf-8',
        'json': 'application/json; charset=utf-8',
        'xml': 'application/xml; charset=utf-8',
    }[format]
    return Response(
        content=content,
        media_type=media,
        headers={
            'Content-Disposition': f'attachment; filename="{plan_id}-1c.{format}"',
            'X-Kardon-Exchange-Id': exchange_id,
            'X-Kardon-Duplicate': '1' if duplicate else '0',
        },
    )


@router.get('/exchanges')
def exchanges(limit: int = 20) -> dict[str, object]:
    if not 1 <= limit <= 200:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..200')
    return {'items': list_exchanges(limit)}


@router.get('/1c/status')
def one_c_status() -> dict[str, object]:
    config = load_config()
    return {
        **config.masked(),
        'schema_version': '1.0',
        'dry_run_default': True,
        'note': 'Файловый обмен проверен; OData требует конфигурации хозяйства.',
    }


@router.get('/plans/{plan_id}/1c/preview')
def one_c_preview(plan_id: str) -> dict[str, object]:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        sectors = {sector.sector_id: sector for sector in _field.sectors}
        packet = build_packet(plan, sectors)
        if not packet.valid:
            raise HTTPException(status_code=409, detail='; '.join(packet.issues))
        payload = build_payload(plan, packet, load_config())
    return {'payload': payload, 'issues': validate_payload(payload)}


@router.post('/plans/{plan_id}/1c/send')
def one_c_send(plan_id: str, body: OneCSendRequest) -> dict[str, object]:
    with _lock:
        plan = _load_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        sectors = {sector.sector_id: sector for sector in _field.sectors}
        packet = build_packet(plan, sectors)
        if not packet.valid:
            raise HTTPException(status_code=409, detail='; '.join(packet.issues))
        payload = build_payload(plan, packet, load_config())
    try:
        return send_to_1c(
            payload, load_config(), dry_run=body.dry_run, confirm=body.confirm
        )
    except ValueError as error:
        status = 409 if 'настроена' in str(error) else 422
        raise HTTPException(status_code=status, detail=str(error)) from error


def _vision_model() -> AgroVisionModel:
    global _vision
    current = active_model_id()
    if _vision is None or _vision.model_path.parent.name != current:
        _vision = AgroVisionModel(model_dir(current) / 'model.onnx')
    return _vision


class SelectModelRequest(BaseModel):
    model: str = Field(min_length=1, max_length=120)


@router.get('/models')
def models() -> dict[str, object]:
    return {'active': active_model_id(), 'items': available_models()}


@router.post('/models/select')
def select(body: SelectModelRequest) -> dict[str, object]:
    try:
        selected = select_model(body.model)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {'active': selected, 'items': available_models()}


@router.get('/model')
def model_info() -> dict[str, object]:
    current = active_model_id()
    directory = model_dir(current)
    metrics_path = directory / 'metrics.json'
    metrics: dict[str, object] | None = None
    if metrics_path.exists():
        raw = json.loads(metrics_path.read_text(encoding='utf-8'))
        metrics = {
            'dataset': raw.get('dataset'),
            'license': raw.get('license'),
            'architecture': raw.get('architecture'),
            'classes': len(raw.get('classes', [])),
            'train_images': raw.get('train_images'),
            'val_images': raw.get('val_images'),
            'test_images': raw.get('test_images'),
            'test_accuracy': raw.get('test_accuracy'),
            'test_macro_f1': raw.get('test_macro_f1'),
            'gpu_peak_mb': raw.get('gpu_peak_mb'),
            'manifest': raw.get('manifest'),
            'manifest_version': raw.get('manifest_version'),
            'manifest_digest': raw.get('manifest_digest'),
            'split': raw.get('split'),
            'best_val_macro_f1': raw.get('best_val_macro_f1'),
            'epochs': raw.get('epochs'),
            'class_names': raw.get('classes', []),
            'per_class': raw.get('per_class') or {},
            'confusion': raw.get('confusion') or [],
            'history': raw.get('history') or [],
        }
    calibration: dict[str, object] | None = None
    calibration_path = directory / 'calibration.json'
    if calibration_path.exists():
        try:
            calibration = json.loads(calibration_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            calibration = None
    available = (directory / 'model.onnx').exists() and metrics is not None
    dataset = str((metrics or {}).get('dataset') or '')
    is_field_model = 'plantdoc' in current.lower() or 'plantdoc' in dataset.lower()
    is_clean = 'clean' in current.lower() or (metrics or {}).get('manifest') == 'plantdoc-clean'
    if is_clean:
        accuracy = (metrics or {}).get('test_accuracy')
        macro_f1 = (metrics or {}).get('test_macro_f1')
        count = (metrics or {}).get('test_images')
        acc_text = f"{round(float(accuracy) * 100, 1)}%" if isinstance(accuracy, (int, float)) else '—'
        f1_text = f"{round(float(macro_f1) * 100, 1)}%" if isinstance(macro_f1, (int, float)) else '—'
        note = (
            f'Полевая модель обучена на очищенном PlantDoc (27 классов; дубликаты и конфликтные метки '
            f'исключены, сплиты без пересечения групп). На независимом тесте {count or "—"} фото: '
            f'accuracy {acc_text}, macro-F1 {f1_text}. Это черновой помощник, а не диагноз: '
            'похожие болезни различаются ненадёжно, проверка специалиста обязательна.'
        )
    elif is_field_model:
        note = (
            'Историческая полевая модель PlantDoc v2 (официальный сплит с дубликатами test↔train). '
            'Метрики на официальном тесте около 0,59–0,61 несопоставимы с очищенным протоколом; '
            'оставлена для сравнения, не выбирайте её для новой работы.'
        )
    else:
        note = (
            'PlantVillage снят в лабораторных условиях; качество на полевых '
            'фотографиях заметно ниже и требует проверки специалистом.'
        )
    return {
        'available': available,
        'model': current,
        'path': str(directory),
        'metrics': metrics,
        'calibration': calibration,
        'items': available_models(),
        'note': note,
    }


def _save_image(payload: bytes, sha: str) -> str:
    directory = DATA / 'agro' / 'images'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f'{sha}.jpg'
    if not path.exists():
        path.write_bytes(payload)
    return str(path)


def _save_diagnosis(
    payload: bytes,
    filename: str | None,
    result: object,
    field_id: str,
    sector_id: str,
    source: str,
) -> dict[str, object]:
    diagnosis = result.as_dict()
    sha = hashlib.sha256(payload).hexdigest()
    observation_id = save_observation(
        sector_id=sector_id,
        field_id=field_id,
        crop=result.crop,
        disease=result.disease,
        confidence=result.confidence,
        needs_review=result.needs_review,
        model=result.model,
        source=source,
        image_sha256=sha,
        image_path=_save_image(payload, sha),
        payload=diagnosis,
    )
    return {
        'file': filename,
        'observation_id': observation_id,
        'diagnosis': diagnosis,
        'note': 'результат модели требует подтверждения специалистом',
    }


def _run_diagnosis(
    payload: bytes,
    filename: str | None,
    field_id: str,
    sector_id: str,
    source: str,
) -> dict[str, object]:
    if len(payload) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail='файл больше 10 МБ')
    try:
        with Image.open(BytesIO(payload)) as image:
            image.load()
            result = _vision_model().predict(image)
    except UnidentifiedImageError as error:
        raise HTTPException(status_code=422, detail='не удалось открыть изображение') from error
    except ModelUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return _save_diagnosis(payload, filename, result, field_id, sector_id, source)


@router.post('/diagnose')
async def diagnose(
    file: Annotated[UploadFile, File()],
    field_id: Annotated[str, Form()] = '',
    sector_id: Annotated[str, Form()] = 'manual',
    source: Annotated[str, Form()] = 'upload',
) -> dict[str, object]:
    if not (file.content_type or '').startswith('image/'):
        raise HTTPException(status_code=415, detail='нужен файл изображения')
    payload = await file.read()
    return _run_diagnosis(payload, file.filename, field_id, sector_id, source)


@router.post('/diagnose/batch')
async def diagnose_batch(
    files: Annotated[list[UploadFile], File()],
    field_id: Annotated[str, Form()] = '',
    sector_id: Annotated[str, Form()] = 'batch',
    source: Annotated[str, Form()] = 'batch',
) -> dict[str, object]:
    if not files:
        raise HTTPException(status_code=422, detail='нет файлов')
    if len(files) > 20:
        raise HTTPException(status_code=413, detail='не больше 20 файлов за раз')
    prepared: list[tuple[int, object, bytes, Image.Image]] = []
    items: list[dict[str, object]] = [{} for _ in files]
    errors = 0
    for index, file in enumerate(files):
        if not (file.content_type or '').startswith('image/'):
            items[index] = {'file': file.filename, 'error': 'нужен файл изображения'}
            errors += 1
            continue
        try:
            payload = await file.read()
            if len(payload) > 10 * 1024 * 1024:
                raise HTTPException(status_code=413, detail='файл больше 10 МБ')
            try:
                image = Image.open(BytesIO(payload))
                image.load()
            except UnidentifiedImageError as error:
                raise HTTPException(status_code=422, detail='не удалось открыть изображение') from error
            prepared.append((index, file, payload, image))
        except HTTPException as error:
            items[index] = {'file': file.filename, 'error': error.detail}
            errors += 1
    if prepared:
        try:
            results = _vision_model().predict_many([entry[3] for entry in prepared])
        except ModelUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        for (index, file, payload, _image), result in zip(prepared, results):
            items[index] = _save_diagnosis(payload, file.filename, result, field_id, sector_id, source)
    return {
        'items': items,
        'total': len(files),
        'errors': errors,
        'runtime': _vision_model().last_batch_runtime if prepared else 'none',
    }


def _public_observation(row: dict[str, object]) -> dict[str, object]:
    """Не отдавать клиенту абсолютный путь к файлу на диске."""
    item = dict(row)
    name = Path(str(item.get('image_path') or '')).name
    item['image_path'] = name
    return item


@router.get('/history')
def history(
    limit: int = 50, field_id: str | None = None
) -> dict[str, object]:
    if not 1 <= limit <= 200:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..200')
    return {
        'items': [
            _public_observation(row) for row in list_observations(limit, field_id)
        ]
    }


@router.post('/observations/{observation_id}/review')
def review(observation_id: str, body: ReviewRequest) -> dict[str, object]:
    try:
        item = review_observation(
            observation_id,
            body.decision,
            crop=body.crop,
            disease=body.disease,
            reviewer=body.reviewer,
            note=body.note,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if item is None:
        raise HTTPException(status_code=404, detail='наблюдение не найдено')
    return {'observation': _public_observation(item)}


@router.get('/observations/{observation_id}')
def observation_card(observation_id: str) -> dict[str, object]:
    item = observation_detail(observation_id)
    if item is None:
        raise HTTPException(status_code=404, detail='наблюдение не найдено')
    from kardon.core.intelligence import evidence_for_observation

    evidence = evidence_for_observation(item, detail=item)
    return {
        **item,
        'image_path': Path(str(item.get('image_path') or '')).name,
        'evidence': evidence,
        'image_url': (
            f'/api/agro/observations/{observation_id}/image'
            if item.get('image_path')
            else None
        ),
    }


@router.get('/observations/{observation_id}/history')
def observation_review_history(observation_id: str) -> dict[str, object]:
    if get_observation(observation_id) is None:
        raise HTTPException(status_code=404, detail='наблюдение не найдено')
    return {'items': observation_history(observation_id)}


@router.get('/observations/{observation_id}/image')
def observation_image(observation_id: str) -> FileResponse:
    item = get_observation(observation_id)
    if item is None:
        raise HTTPException(status_code=404, detail='наблюдение не найдено')
    path = Path(str(item.get('image_path') or '')).resolve()
    roots = {(DATA / 'agro' / 'images').resolve(), (ROOT / 'data' / 'agro' / 'images').resolve()}
    if not path.is_file() or not any(root in path.parents for root in roots):
        raise HTTPException(status_code=404, detail='снимок наблюдения недоступен')
    return FileResponse(path)


@router.get('/training/export')
def training_export(
    format: Literal['jsonl', 'csv'] = 'jsonl',
) -> Response:
    rows = list_confirmed_observations(500)
    if format == 'csv':
        lines = ['image;crop;disease;confidence;model;status;reviewer']
        for row in rows:
            crop = row['corrected_crop'] or row['crop']
            disease = row['corrected_disease'] or row['disease']
            lines.append(
                ';'.join(
                    [
                        str(row['image_path']),
                        str(crop),
                        str(disease).replace(';', ','),
                        f"{float(row['confidence']):.4f}",
                        str(row['model']),
                        str(row['review_status']),
                        str(row['reviewer']),
                    ]
                )
            )
        content = '\n'.join(lines) + '\n'
        media = 'text/csv; charset=utf-8'
        name = 'confirmed-labels.csv'
    else:
        lines = []
        for row in rows:
            lines.append(
                json.dumps(
                    {
                        'image': row['image_path'],
                        'crop': row['corrected_crop'] or row['crop'],
                        'disease': row['corrected_disease'] or row['disease'],
                        'confidence': row['confidence'],
                        'model': row['model'],
                        'status': row['review_status'],
                        'reviewer': row['reviewer'],
                    },
                    ensure_ascii=False,
                )
            )
        content = '\n'.join(lines) + ('\n' if lines else '')
        media = 'application/jsonl; charset=utf-8'
        name = 'confirmed-labels.jsonl'
    return Response(
        content=content,
        media_type=media,
        headers={'Content-Disposition': f'attachment; filename="{name}"'},
    )


@router.get('/search')
def search(q: str, limit: int = 20) -> dict[str, object]:
    text = q.strip()
    if not 2 <= len(text) <= 120:
        raise HTTPException(status_code=422, detail='запрос должен быть от 2 до 120 символов')
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..100')
    return {'query': text, 'items': search_observations(text, limit)}


@router.get('/ask')
def ask(q: str, limit: int = 5) -> dict[str, object]:
    try:
        return ask_farm(q, limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get('/role')
def role() -> dict[str, object]:
    return {'role': get_setting('agro_role', 'operator')}


@router.post('/role')
def set_role(body: RoleRequest) -> dict[str, object]:
    set_setting('agro_role', body.role)
    return {'role': body.role}


@router.get('/fields')
def fields() -> dict[str, object]:
    items = list_fields()
    if not items:
        ensure_demo_field()
        items = list_fields()
    return {'items': items}


@router.post('/fields')
def create_field(body: FieldCreate) -> dict[str, object]:
    field_id = save_field(
        name=body.name,
        crop=body.crop,
        season=body.season,
        area_ha=body.area_ha,
        soil=body.soil,
        notes=body.notes,
        project_id=body.project_id,
    )
    field = get_field(field_id)
    return {'field': field}


@router.get('/fields/{field_id}')
def field_card(field_id: str) -> dict[str, object]:
    field = get_field(field_id)
    if field is None:
        raise HTTPException(status_code=404, detail='поле не найдено')
    return {
        'field': field,
        'observations': [
            _public_observation(row) for row in list_observations(20, field_id)
        ],
    }


@router.get('/fields/{field_id}/report.pdf')
def field_report(field_id: str) -> Response:
    field = get_field(field_id)
    if field is None:
        raise HTTPException(status_code=404, detail='поле не найдено')
    observations = list_observations(100, field_id)
    try:
        data = build_field_pdf(field, observations)
    except ReportUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(
        content=data,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="{field_id}-passport.pdf"'
        },
    )


def _service_days_left(value: object) -> int | None:
    """Сколько дней осталось до планового ТО; None, если дата не задана."""
    text = str(value or '').strip()[:10]
    if not text:
        return None
    try:
        planned = date.fromisoformat(text)
    except ValueError:
        return None
    return (planned - date.today()).days


@router.get('/summary.pdf')
def farm_summary() -> Response:
    """Сводка хозяйства: поля, наблюдения, планы, техника и работы."""
    fields = list_fields()
    observations = list_observations(500)
    plans = list_plans(20)
    equipment = ensure_demo_equipment()
    service = [
        row
        for item in equipment
        for row in list_service(str(item['equipment_id']), 200)
    ]
    try:
        data = build_farm_pdf(fields, observations, plans, equipment, service)
    except ReportUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(
        content=data,
        media_type='application/pdf',
        headers={'Content-Disposition': 'attachment; filename="farm-summary.pdf"'},
    )


@router.get('/economics')
def economics() -> dict[str, object]:
    """Фактические затраты по журналу ТО и площадь хозяйства."""
    equipment = list_equipment()
    service = [
        row for item in equipment for row in list_service(str(item['equipment_id']), 500)
    ]
    fields = list_fields()
    area = sum(float(field.get('area_ha') or 0) for field in fields)
    cost = sum(float(row.get('cost') or 0) for row in service)
    hours = sum(float(row.get('hours') or 0) for row in service)
    by_kind: dict[str, float] = {}
    for row in service:
        key = str(row.get('kind') or 'other')
        by_kind[key] = by_kind.get(key, 0.0) + float(row.get('cost') or 0)
    return {
        'service_cost_total': round(cost, 2),
        'service_hours_total': round(hours, 2),
        'service_records': len(service),
        'service_by_kind': by_kind,
        'equipment_count': len(equipment),
        'area_ha': round(area, 2),
        'service_cost_per_ha': round(cost / area, 2) if area else None,
    }


@router.get('/equipment')
def equipment() -> dict[str, object]:
    items = ensure_demo_equipment()
    anomalies = equipment_anomalies()
    counts: dict[str, int] = {}
    for finding in anomalies:
        key = str(finding['equipment_id'])
        counts[key] = counts.get(key, 0) + 1
    cards = [
        {
            **item,
            'anomalies': counts.get(str(item['equipment_id']), 0),
            'service_days_left': _service_days_left(item.get('next_service')),
        }
        for item in items
    ]
    overdue = sum(1 for card in cards if (card['service_days_left'] or 0) < 0)
    soon = sum(1 for card in cards if 0 <= (card['service_days_left'] or 10**6) <= 14)
    return {
        'items': cards,
        'anomalies': anomalies,
        'service_due': {'overdue': overdue, 'soon': soon},
    }


@router.post('/equipment')
def create_equipment(body: EquipmentCreate) -> dict[str, object]:
    equipment_id = save_equipment(
        name=body.name,
        kind=body.kind,
        serial=body.serial,
        year=body.year,
        hours=body.hours,
        status=body.status,
        next_service=body.next_service,
        notes=body.notes,
    )
    return {'equipment': get_equipment(equipment_id)}


@router.get('/equipment/{equipment_id}')
def equipment_card(equipment_id: str) -> dict[str, object]:
    item = get_equipment(equipment_id)
    if item is None:
        raise HTTPException(status_code=404, detail='оборудование не найдено')
    return {'equipment': item}


@router.post('/equipment/{equipment_id}/measurements')
def add_measurement(
    equipment_id: str, body: MeasurementCreate
) -> dict[str, object]:
    if get_equipment(equipment_id) is None:
        raise HTTPException(status_code=404, detail='оборудование не найдено')
    measurement_id = save_measurement(
        equipment_id=equipment_id,
        metric=body.metric,
        value=body.value,
        recorded_at=body.recorded_at,
    )
    return {
        'measurement_id': measurement_id,
        'anomalies': equipment_anomalies(),
    }


@router.post('/equipment/{equipment_id}/service')
def add_service(equipment_id: str, body: ServiceCreate) -> dict[str, object]:
    try:
        service_id = save_service(
            equipment_id=equipment_id,
            kind=body.kind,
            description=body.description,
            hours=body.hours,
            cost=body.cost,
            performed_at=body.performed_at,
        )
    except ValueError as error:
        status = 404 if 'not found' in str(error) else 422
        raise HTTPException(status_code=status, detail=str(error)) from error
    return {'service_id': service_id, 'items': list_service(equipment_id)}


@router.get('/equipment/{equipment_id}/service')
def service_log(equipment_id: str, limit: int = 50) -> dict[str, object]:
    if not 1 <= limit <= 500:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..500')
    if get_equipment(equipment_id) is None:
        raise HTTPException(status_code=404, detail='оборудование не найдено')
    return {'items': list_service(equipment_id, limit)}


@router.get('/equipment/{equipment_id}/service.pdf')
def service_report(equipment_id: str) -> Response:
    equipment = get_equipment(equipment_id)
    if equipment is None:
        raise HTTPException(status_code=404, detail='оборудование не найдено')
    try:
        data = build_service_pdf(equipment, list_service(equipment_id, 500))
    except ReportUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return Response(
        content=data,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="{equipment_id}-service.pdf"'
        },
    )


@router.get('/equipment/{equipment_id}/measurements')
def measurements(
    equipment_id: str, metric: str | None = None, limit: int = 50
) -> dict[str, object]:
    if not 1 <= limit <= 500:
        raise HTTPException(status_code=422, detail='limit вне диапазона 1..500')
    if get_equipment(equipment_id) is None:
        raise HTTPException(status_code=404, detail='оборудование не найдено')
    return {'items': list_measurements(equipment_id, metric, limit)}
