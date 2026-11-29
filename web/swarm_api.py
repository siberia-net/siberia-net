from __future__ import annotations

import threading
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from swarm.mavlink_bridge import MavlinkBridge
from swarm.mission_runner import MissionRunner

router = APIRouter(prefix='/api/swarm', tags=['swarm'])

_lock = threading.Lock()
_runner = MissionRunner()


class StepRequest(BaseModel):
    steps: int = Field(default=1, ge=1, le=50)


class ResetRequest(BaseModel):
    n_drones: int | None = Field(default=None, ge=1, le=20)
    zone: list[tuple[float, float]] | None = None
    mode: Literal['mock', 'vision'] | None = None
    frames_dir: str | None = None


class TargetRequest(BaseModel):
    drone_id: str | None = None


class PresetRequest(BaseModel):
    preset: Literal['patrol', 'failure', 'attack']


def _serialize_state(runner: MissionRunner) -> dict:
    return {
        'metrics': runner.get_metrics(),
        'config': {
            'n_drones': runner.n_drones,
            'mode': runner.mode,
        },
        'zone': [[p[0], p[1]] for p in runner.zone],
        'drones': [
            {
                'drone_id': d.drone_id,
                'status': d.status,
                'battery': round(d.battery, 1),
                'lat': round(d.x, 5),
                'lon': round(d.y, 5),
                'remaining_points': len(d.route),
                'route': [[p[0], p[1]] for p in d.route],
            }
            for d in runner.engine.drones
        ],
        'findings': runner.findings,
        'audit_log': runner.engine.audit.entries[-50:],
    }


def _pick_drone(runner: MissionRunner, drone_id: str | None) -> str:
    ids = [d.drone_id for d in runner.engine.drones]
    if drone_id is None:
        active = runner.active_drone_ids()
        if active:
            return active[0]
        if ids:
            return ids[0]
        raise HTTPException(status_code=404, detail='Нет доступных дронов.')
    if drone_id not in ids:
        raise HTTPException(status_code=404, detail='Дрон не найден.')
    return drone_id


@router.get('/state')
def get_state() -> dict:
    with _lock:
        return _serialize_state(_runner)


@router.post('/step')
def step_mission(body: StepRequest | None = None) -> dict:
    steps = body.steps if body is not None else 1
    with _lock:
        _runner.step(steps)
        return _serialize_state(_runner)


@router.post('/reset')
def reset_mission(body: ResetRequest | None = None) -> dict:
    req = body or ResetRequest()
    if req.zone is not None and len(req.zone) < 3:
        raise HTTPException(status_code=400, detail='Зона должна содержать минимум 3 точки.')
    with _lock:
        _runner.reset(
            zone=req.zone,
            n_drones=req.n_drones,
            mode=req.mode,
            frames_dir=req.frames_dir,
        )
        return _serialize_state(_runner)


@router.post('/preset')
def run_preset(body: PresetRequest) -> dict:
    with _lock:
        _runner.run_preset(body.preset)
        return _serialize_state(_runner)


@router.post('/incidents/failure')
def incident_failure(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    with _lock:
        target = _pick_drone(_runner, drone_id)
        _runner.trigger_failure(target)
        data = _serialize_state(_runner)
        data['target'] = target
        return data


@router.post('/incidents/spoof')
def incident_spoof(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    with _lock:
        target = _pick_drone(_runner, drone_id)
        _runner.trigger_gps_spoof(target)
        data = _serialize_state(_runner)
        data['target'] = target
        return data


@router.post('/incidents/geofence')
def incident_geofence(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    with _lock:
        target = _pick_drone(_runner, drone_id)
        accepted = _runner.trigger_geofence_attack(target)
        data = _serialize_state(_runner)
        data['target'] = target
        data['command_accepted'] = accepted
        return data


@router.post('/incidents/tamper')
def incident_tamper() -> dict:
    with _lock:
        tampered = _runner.tamper_audit_log()
        data = _serialize_state(_runner)
        data['tampered'] = tampered
        return data


@router.get('/mavlink')
def mavlink_preview() -> dict:
    with _lock:
        bridge = MavlinkBridge(
            dry_run=True,
            geofence=_runner.zone,
        )
        bridge.connect()
        next_tick = _runner.engine.tick + 1
        packets = []
        for d in _runner.engine.drones:
            if d.status == 'active' and d.route:
                lat, lon = d.route[0]
                cmd = _runner.engine.auth.sign(d.drone_id, next_tick, lat, lon)
                packet = bridge.send_command(cmd)
                if packet is not None:
                    packets.append(packet)
            elif d.status in ('charging', 'compromised'):
                packets.append(bridge.send_rtl(d.drone_id))
        return {
            'tick': _runner.engine.tick,
            'packets': packets,
            'rejected': bridge.rejected,
        }


@router.get('/report')
def download_report() -> Response:
    with _lock:
        tick = _runner.engine.tick
        content = _runner.export_report()
    return Response(
        content=content,
        media_type='application/json; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="KARDON-swarm-tick-{tick}.json"'},
    )