from __future__ import annotations
import asyncio
import threading
from typing import Literal
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from security.trust import SAFE_ACTIONS
from swarm.mavlink_bridge import MavlinkBridge
from swarm.mission_runner import MissionRunner
from swarm.auto_flight import AutoFlightLoop

router = APIRouter(prefix='/api/swarm', tags=['swarm'])
_lock = threading.Lock()
_runner = MissionRunner()
auto_flight = None

def _auto_step():
    if _runner is None:
        return
    with _lock:
        if hasattr(_runner, 'step'):
            _runner.step()
        elif hasattr(_runner, 'engine'):
            _runner.engine.step()
def get_auto_flight():
    global auto_flight
    if auto_flight is None:
        auto_flight = AutoFlightLoop(_auto_step, interval=0.5)
    return auto_flight

@router.post('/auto/start')
def api_auto_start(interval=None):
    loop = get_auto_flight()
    if interval is not None:
        loop.interval = float(interval)
    loop.start()
    return {'running': True, 'interval': loop.interval}

@router.post('/auto/stop')
def api_auto_stop():
    loop = get_auto_flight()
    loop.stop()
    return {'running': False, 'interval': loop.interval}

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

class _ReadOnlyAuth:
    def __init__(self, auth) -> None:
        self._auth = auth

    def verify(self, cmd) -> bool:
        if hasattr(self._auth, 'verify_detailed'):
            ok, _ = self._auth.verify_detailed(cmd, consume_tick=False)
            return ok
        return bool(self._auth.verify(cmd))

class _SwarmStreamManager:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._autoplay_task: asyncio.Task | None = None
        self._interval: float = 0.6

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)
        if not self._clients:
            self.stop_autoplay()

    async def broadcast(self, payload: dict) -> None:
        if not self._clients:
            return
        dead: list[WebSocket] = []
        for ws in list(self._clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def start_autoplay(self, interval: float = 0.6) -> None:
        self._interval = max(0.15, min(5.0, float(interval)))
        if self._autoplay_task is not None and not self._autoplay_task.done():
            return
        self._autoplay_task = asyncio.create_task(self._run_autoplay())

    def stop_autoplay(self) -> None:
        if self._autoplay_task is not None and not self._autoplay_task.done():
            self._autoplay_task.cancel()
        self._autoplay_task = None

    async def _run_autoplay(self) -> None:
        try:
            while self._clients:
                state = await run_in_threadpool(_step_sync, 1)
                await self.broadcast(state)
                await asyncio.sleep(self._interval)
        except asyncio.CancelledError:
            pass
_ws_manager = _SwarmStreamManager()

def _drone_trust_payload(runner: MissionRunner, drone_id: str, snap: dict[str, dict]) -> dict:
    entry = snap.get(drone_id)
    if entry is not None:
        score = entry['score']
        level = entry['level']
        revoked = entry['revoked']
        violations = entry['violations']
        last_reason = entry['last_reason']
    else:
        score = runner.engine.trust.get_score(drone_id)
        level = runner.engine.trust.get_level(drone_id)
        revoked = level == 'revoked'
        violations = 0
        last_reason = None

    if level == 'full':
        allowed: list[str] | str = 'all'
    elif level == 'restricted':
        allowed = sorted(SAFE_ACTIONS)
    else:
        allowed = []
    return {
        'score': score,
        'level': level,
        'revoked': revoked,
        'violations': violations,
        'last_reason': last_reason,
        'allowed_actions': allowed,
    }

def _serialize_state(runner: MissionRunner) -> dict:
    trust_snap = runner.engine.trust.snapshot()
    return {
        'metrics': runner.get_metrics(),
        'config': {
            'n_drones': runner.n_drones,
            'mode': runner.mode,
        },
        'zone': [[p[0], p[1]] for p in runner.zone],
        'ew_map': runner.engine.ew_map.to_dict(),
        'fleet_health': runner.engine.health.to_dict(),
        'drones': [
            {
                'drone_id': d.drone_id,
                'status': d.status,
                'battery': round(d.battery, 1),
                'lat': round(d.x, 5),
                'lon': round(d.y, 5),
                'remaining_points': len(d.route),
                'route': [[p[0], p[1]] for p in d.route],
                'trust': _drone_trust_payload(runner, d.drone_id, trust_snap),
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

def _step_sync(steps: int) -> dict:
    with _lock:
        _runner.step(steps)
        return _serialize_state(_runner)

@router.get('/state')
def get_state() -> dict:
    with _lock:
        return _serialize_state(_runner)

@router.get('/fleet/health')
async def get_fleet_health():
    with _lock:
        return _runner.engine.health.to_dict()

@router.post('/step')
async def step_mission(body: StepRequest | None = None) -> dict:
    steps = body.steps if body is not None else 1
    state = await run_in_threadpool(_step_sync, steps)
    await _ws_manager.broadcast(state)
    return state

@router.post('/reset')
async def reset_mission(body: ResetRequest | None = None) -> dict:
    req = body or ResetRequest()
    if req.zone is not None and len(req.zone) < 3:
        raise HTTPException(status_code=400, detail='Зона должна содержать минимум 3 точки.')
    def _op() -> dict:
        with _lock:
            _runner.reset(
                zone=req.zone,
                n_drones=req.n_drones,
                mode=req.mode,
                frames_dir=req.frames_dir,
            )
            return _serialize_state(_runner)
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/preset')
async def run_preset(body: PresetRequest) -> dict:
    def _op() -> dict:
        with _lock:
            _runner.run_preset(body.preset)
            return _serialize_state(_runner)

    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/drones/{drone_id}/trust/reset')
async def reset_drone_trust(drone_id: str) -> dict:
    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            trust_info = _runner.reset_drone_trust(target)
            data = _serialize_state(_runner)
            data['target'] = target
            data['trust'] = trust_info
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/failure')
async def incident_failure(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            _runner.trigger_failure(target)
            data = _serialize_state(_runner)
            data['target'] = target
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/spoof')
async def incident_spoof(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None

    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            _runner.trigger_gps_spoof(target)
            data = _serialize_state(_runner)
            data['target'] = target
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/geofence')
async def incident_geofence(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            accepted = _runner.trigger_geofence_attack(target)
            data = _serialize_state(_runner)
            data['target'] = target
            data['command_accepted'] = accepted
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/bad_hmac')
async def incident_bad_hmac(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            accepted = _runner.trigger_bad_hmac(target)
            data = _serialize_state(_runner)
            data['target'] = target
            data['command_accepted'] = accepted
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/replay')
async def incident_replay(body: TargetRequest | None = None) -> dict:
    drone_id = body.drone_id if body is not None else None
    def _op() -> dict:
        with _lock:
            target = _pick_drone(_runner, drone_id)
            accepted = _runner.trigger_replay(target)
            data = _serialize_state(_runner)
            data['target'] = target
            data['command_accepted'] = accepted
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.post('/incidents/tamper')
async def incident_tamper() -> dict:
    def _op() -> dict:
        with _lock:
            tampered = _runner.tamper_audit_log()
            data = _serialize_state(_runner)
            data['tampered'] = tampered
            return data
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.get('/mavlink')
def mavlink_preview() -> dict:
    with _lock:
        bridge = MavlinkBridge(
            dry_run=True,
            auth=_ReadOnlyAuth(_runner.engine.auth),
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

@router.websocket('/ws')
async def swarm_ws(ws: WebSocket) -> None:
    await _ws_manager.connect(ws)
    try:
        with _lock:
            initial = _serialize_state(_runner)
        await ws.send_json(initial)
        while True:
            msg = await ws.receive_json()
            action = msg.get('action')
            if action == 'play':
                _ws_manager.start_autoplay(float(msg.get('interval', 0.6)))
            elif action == 'pause':
                _ws_manager.stop_autoplay()
            elif action == 'step':
                steps = max(1, min(50, int(msg.get('steps', 1))))
                state = await run_in_threadpool(_step_sync, steps)
                await _ws_manager.broadcast(state)
            elif action == 'reset_trust' and msg.get('drone_id'):
                drone_id = str(msg['drone_id'])
                def _reset_op() -> dict:
                    with _lock:
                        _pick_drone(_runner, drone_id)
                        _runner.reset_drone_trust(drone_id)
                        return _serialize_state(_runner)
                try:
                    state = await run_in_threadpool(_reset_op)
                    await _ws_manager.broadcast(state)
                except HTTPException:
                    await ws.send_json({'error': f'unknown drone_id: {drone_id}'})
    except WebSocketDisconnect:
        _ws_manager.disconnect(ws)
    except Exception:
        _ws_manager.disconnect(ws)

class EwZoneRequest(BaseModel):
    zone_id: str = Field(min_length=1, max_length=64)
    x: float
    y: float
    radius: float = Field(gt=0.0)
    intensity: float = Field(default=1.0, ge=0.0, le=5.0)

@router.post('/ew/zones')
async def add_ew_zone(body: EwZoneRequest) -> dict:
    def _op() -> dict:
        with _lock:
            _runner.engine.ew_map.add_zone(
                zone_id=body.zone_id,
                x=body.x,
                y=body.y,
                radius=body.radius,
                intensity=body.intensity,
            )
            return _serialize_state(_runner)
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state

@router.delete('/ew/zones')
async def clear_ew_zones() -> dict:
    def _op() -> dict:
        with _lock:
            _runner.engine.ew_map.clear_zones()
            return _serialize_state(_runner)
    state = await run_in_threadpool(_op)
    await _ws_manager.broadcast(state)
    return state