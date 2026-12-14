from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Callable

from kardon.core.schemas import Command
from research.swarm.engine import SwarmEngine

DEFAULT_ZONE = [
    (57.10, 83.60),
    (57.14, 83.60),
    (57.14, 83.66),
    (57.10, 83.66),
]

MOCK_LABELS = [
    ('Очаг задымления', 0.87),
    ('Сухостой / ветровал', 0.81),
    ('Незаконная вырубка', 0.92),
    ('Техника в лесу', 0.78),
]

IMAGE_SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp'}


class MissionRunner:
    def __init__(
        self,
        zone: list[tuple[float, float]] | None = None,
        n_drones: int = 5,
        seed: int = 42,
        mode: str = 'mock',
        frames_dir: str | Path | None = None,
        inspector: Callable[[str, tuple[float, float]], tuple[str, float] | None] | None = None,
    ):
        self.zone = list(zone) if zone else list(DEFAULT_ZONE)
        self.n_drones = n_drones
        self.seed = seed
        self.mode = mode
        self.frames_dir = Path(frames_dir) if frames_dir else None
        self.inspector = inspector
        self._frame_paths = self._scan_frames()
        self._frame_idx = 0
        self._rng = random.Random(seed)
        self._cmd_tick = 0
        self._last_signed_cmd: dict[str, Command] = {}
        self.findings: list[dict] = []
        self.visited: list[tuple[float, float]] = []
        self.total_waypoints = 0
        self.engine = self._build_engine()

    def _scan_frames(self) -> list[Path]:
        if not self.frames_dir or not self.frames_dir.exists():
            return []
        return sorted(
            p for p in self.frames_dir.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
        )

    def _build_engine(self) -> SwarmEngine:
        lats = [p[0] for p in self.zone]
        lons = [p[1] for p in self.zone]
        span = max(max(lats) - min(lats), max(lons) - min(lons), 0.02)
        step = round(span / 6, 4)
        speed = round(step / 2, 4)
        engine = SwarmEngine(
            base_x=min(lats),
            base_y=min(lons),
            n_drones=self.n_drones,
            speed=speed,
        )
        res = engine.start_mission(self.zone, step=step)
        if isinstance(res, int):
            self.total_waypoints = res
        elif isinstance(res, list):
            self.total_waypoints = len(res)
        else:
            self.total_waypoints = sum(len(d.route) for d in engine.drones)
        return engine

    def reset(
        self,
        zone: list[tuple[float, float]] | None = None,
        n_drones: int | None = None,
        mode: str | None = None,
        frames_dir: str | Path | None = None,
    ) -> None:
        if zone is not None:
            self.zone = list(zone)
        if n_drones is not None:
            self.n_drones = n_drones
        if mode is not None:
            self.mode = mode
        if frames_dir is not None:
            self.frames_dir = Path(frames_dir) if frames_dir else None
            self._frame_paths = self._scan_frames()
        self._frame_idx = 0
        self._rng = random.Random(self.seed)
        self._cmd_tick = 0
        self._last_signed_cmd = {}
        self.findings = []
        self.visited = []
        self.engine = self._build_engine()

    def _record_finding(
        self,
        drone_id: str,
        point: tuple[float, float],
        label: str,
        confidence: float,
        source: str,
    ) -> None:
        self.findings.append(
            {
                'tick': self.engine.tick,
                'drone_id': drone_id,
                'lat': round(point[0], 5),
                'lon': round(point[1], 5),
                'label': label,
                'confidence': round(confidence, 2),
                'source': source,
            }
        )

    def _inspect_point(self, drone_id: str, point: tuple[float, float]) -> None:
        if self.inspector is not None:
            custom = self.inspector(drone_id, point)
            if custom is not None:
                self._record_finding(drone_id, point, str(custom[0]), float(custom[1]), 'custom')
            return

        if self.mode == 'vision' and self._frame_paths:
            frame = self._frame_paths[self._frame_idx % len(self._frame_paths)]
            self._frame_idx += 1
            try:
                from kardon.vision.pipeline import analyze_image

                result = analyze_image(frame)
                label = getattr(result, 'category', None) or getattr(result, 'status', 'Объект')
                conf = float(getattr(result, 'confidence', 0.0) or 0.0)
                self._record_finding(drone_id, point, str(label), conf, 'vision')
                return
            except Exception:
                pass

        if self._rng.random() < 0.28:
            label, conf = self._rng.choice(MOCK_LABELS)
            self._record_finding(drone_id, point, label, conf, 'mock')

    def step(self, steps: int = 1) -> list:
        states = []
        for _ in range(steps):
            targets = {
                d.drone_id: d.route[0]
                for d in self.engine.drones
                if d.status == 'active' and d.route
            }
            states = self.engine.step()
            for d in self.engine.drones:
                prev_target = targets.get(d.drone_id)
                if prev_target is None or d.status != 'active':
                    continue
                if not d.route or d.route[0] != prev_target:
                    if prev_target not in self.visited:
                        self.visited.append(prev_target)
                        self._inspect_point(d.drone_id, prev_target)
        return states

    def active_drone_ids(self) -> list[str]:
        return [d.drone_id for d in self.engine.drones if d.status == 'active']

    def trigger_failure(self, drone_id: str) -> None:
        self.engine.set_status(drone_id, 'failed')

    def trigger_gps_spoof(self, drone_id: str) -> list:
        if self.engine.tick == 0:
            self.step(1)
        for d in self.engine.drones:
            if d.drone_id == drone_id:
                d.x += 2.0
                break
        return self.step(1)

    def trigger_geofence_attack(self, drone_id: str) -> bool:
        self._cmd_tick = max(self._cmd_tick, self.engine.tick) + 1
        out_lat = max(p[0] for p in self.zone) + 5.0
        out_lon = max(p[1] for p in self.zone) + 5.0
        cmd = self.engine.auth.sign(drone_id, self._cmd_tick, out_lat, out_lon)
        self._last_signed_cmd[drone_id] = cmd
        return self.engine.send_command(cmd)

    def trigger_bad_hmac(self, drone_id: str) -> bool:
        self._cmd_tick = max(self._cmd_tick, self.engine.tick) + 1
        center_lat = sum(p[0] for p in self.zone) / len(self.zone)
        center_lon = sum(p[1] for p in self.zone) / len(self.zone)
        forged = Command(
            drone_id=drone_id,
            tick=self._cmd_tick,
            target_x=center_lat,
            target_y=center_lon,
            signature='0' * 64,
        )
        return self.engine.send_command(forged)

    def trigger_replay(self, drone_id: str) -> bool:
        cmd = self._last_signed_cmd.get(drone_id)
        if cmd is None:
            self._cmd_tick = max(self._cmd_tick, self.engine.tick) + 1
            center_lat = sum(p[0] for p in self.zone) / len(self.zone)
            center_lon = sum(p[1] for p in self.zone) / len(self.zone)
            cmd = self.engine.auth.sign(drone_id, self._cmd_tick, center_lat, center_lon)
            self._last_signed_cmd[drone_id] = cmd
            self.engine.send_command(cmd)
        return self.engine.send_command(cmd)

    def reset_drone_trust(self, drone_id: str) -> dict:
        return self.engine.reset_drone_trust(drone_id)

    def tamper_audit_log(self) -> bool:
        if not self.engine.audit.entries:
            return False
        self.engine.audit.entries[0]['event'] = 'tampered_event'
        return True

    def run_preset(self, preset: str) -> dict:
        self.reset()
        if preset == 'patrol':
            self.step(5)
        elif preset == 'failure':
            self.step(2)
            active = self.active_drone_ids()
            if active:
                self.trigger_failure(active[0])
            self.step(3)
        elif preset == 'attack':
            self.step(2)
            active = self.active_drone_ids()
            if active:
                self.trigger_gps_spoof(active[0])
            active = self.active_drone_ids()
            if active:
                self.trigger_geofence_attack(active[0])
        return self.get_metrics()

    def get_metrics(self) -> dict:
        drones = self.engine.drones
        pending = getattr(self.engine, 'pending_waypoints', [])
        remaining = sum(len(d.route) for d in drones) + len(pending)
        done = max(0, self.total_waypoints - remaining)
        coverage = round((done / self.total_waypoints) * 100, 1) if self.total_waypoints else 0.0
        active_count = sum(1 for d in drones if d.status == 'active')
        avg_battery = round(sum(d.battery for d in drones) / len(drones), 1) if drones else 0.0
        trust_scores = [self.engine.trust.get_score(d.drone_id) for d in drones]
        avg_trust = round(sum(trust_scores) / len(trust_scores), 1) if trust_scores else 100.0
        revoked_count = sum(
            1 for d in drones if self.engine.trust.get_level(d.drone_id) == 'revoked'
        )
        incidents = sum(
            1
            for e in self.engine.audit.entries
            if e['event'] in ('anomaly_detected', 'command_rejected')
        )
        return {
            'tick': self.engine.tick,
            'coverage': coverage,
            'active': active_count,
            'total_drones': len(drones),
            'avg_battery': avg_battery,
            'avg_trust': avg_trust,
            'revoked': revoked_count,
            'incidents': incidents,
            'findings': len(self.findings),
            'audit_valid': self.engine.audit.verify_chain(),
        }

    def export_report(self) -> str:
        snap = self.engine.trust.snapshot()
        payload = {
            'metrics': self.get_metrics(),
            'zone': self.zone,
            'drones': [
                {
                    'drone_id': d.drone_id,
                    'status': d.status,
                    'battery': round(d.battery, 1),
                    'lat': round(d.x, 5),
                    'lon': round(d.y, 5),
                    'remaining_points': len(d.route),
                    'trust': snap.get(
                        d.drone_id,
                        {
                            'score': self.engine.trust.get_score(d.drone_id),
                            'level': self.engine.trust.get_level(d.drone_id),
                            'revoked': False,
                            'violations': 0,
                            'last_reason': None,
                        },
                    ),
                }
                for d in self.engine.drones
            ],
            'findings': self.findings,
            'audit_log': self.engine.audit.entries,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)