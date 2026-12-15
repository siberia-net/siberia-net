from __future__ import annotations

import secrets

from shapely.geometry import Polygon
from research.security.fuse import SafetyFuse
from kardon.core.schemas import Command, DRONE_STATUSES, DroneState
from research.security.anomaly import AnomalyDetector
from research.security.audit import AuditLog
from research.security.auth import CommandAuthenticator, CommandSigner
from research.security.trust import PENALTIES, TrustManager
from research.swarm.dispatcher import assign_routes, generate_grid, rebalance_routes
from research.swarm.drone import Drone


class SwarmEngine:
    def __init__(
        self,
        base_x: float = 0.0,
        base_y: float = 0.0,
        n_drones: int = 5,
        prefix: str = 'UNIT',
        speed: float = 0.005,
        keys: dict[str, str] | None = None,
        signer: CommandSigner | None = None,
        trust: TrustManager | None = None,
    ):
        self.tick = 0
        self.pending_waypoints: list[tuple[float, float]] = []
        self.drones = [
            Drone(f'{prefix}-{i + 1:02d}', base_x, base_y + i * 0.002, speed=speed)
            for i in range(n_drones)
        ]
        drone_keys = keys or {d.drone_id: secrets.token_hex(16) for d in self.drones}
        self.auth: CommandSigner = signer or CommandAuthenticator(drone_keys)
        self.detector = AnomalyDetector(max_speed=speed)
        self.audit = AuditLog()
        self.trust = trust or TrustManager()
        self.fuse = SafetyFuse(
            trust=self.trust,
            auth=self.auth,
            anomaly=self.detector,
            consensus=None,     
            audit=self.audit,
            ttl_ticks=10,
        )

    def start_mission(self, polygon_coords: list[tuple[float, float]], step: float = 0.01) -> int:
        waypoints = generate_grid(polygon_coords, step)
        self.pending_waypoints = []
        fence = Polygon(polygon_coords)
        for d in self.drones:
            d.geofence = fence
        assign_routes(self.drones, waypoints)
        self.audit.record(self.tick, 'mission_started', {'waypoints': len(waypoints)})
        return len(waypoints)

    def send_command(self, cmd: Command, action: str = 'goto') -> bool:
        ok_fuse, fuse_reason = self.fuse.validate_command(cmd, self.tick)
        if not ok_fuse:
            self.audit.record(
                self.tick,
                'command_rejected',
                {
                    'drone_id': cmd.drone_id,
                    'tick': cmd.tick,
                    'reason': fuse_reason,
                    'action': action,
                },
            )
            return False

        for d in self.drones:
            if d.drone_id == cmd.drone_id:
                if not self.trust.can_execute(cmd.drone_id, action):
                    self.audit.record(
                        self.tick,
                        'command_rejected',
                        {
                            'drone_id': cmd.drone_id,
                            'tick': cmd.tick,
                            'reason': 'trust_blocked',
                            'action': action,
                            'trust_score': self.trust.get_score(cmd.drone_id),
                            'trust_level': self.trust.get_level(cmd.drone_id),
                        },
                    )
                    return False

                prev_route = list(d.route)
                ok, reason = d.apply_command_detailed(cmd, self.auth)
                if not ok and reason in PENALTIES:
                    self.trust.penalize(cmd.drone_id, reason)
                if self.trust.get_level(cmd.drone_id) == 'revoked':
                    d.status = 'compromised'
                    d.route = []

                event = 'command_accepted' if ok else 'command_rejected'
                self.audit.record(
                    self.tick,
                    event,
                    {
                        'drone_id': cmd.drone_id,
                        'tick': cmd.tick,
                        'reason': reason,
                        'trust_score': self.trust.get_score(cmd.drone_id),
                        'trust_level': self.trust.get_level(cmd.drone_id),
                    },
                )
                if not ok and d.status != 'active':
                    if not d.route and prev_route:
                        self.pending_waypoints.extend(prev_route)
                    self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)
                return ok

        self.audit.record(self.tick, 'command_rejected', {'drone_id': cmd.drone_id, 'reason': 'unknown'})
        return False

    def reset_drone_trust(self, drone_id: str) -> dict:
        drone = next((d for d in self.drones if d.drone_id == drone_id), None)
        if drone is None:
            raise KeyError(f'unknown drone_id: {drone_id}')

        self.trust.reset_drone(drone_id)
        self.fuse.reset(drone_id, self.tick)
        if drone.status == 'compromised':
            drone.status = 'active'
            self.detector._last_state[drone_id] = drone.get_state(self.tick)
            if self.pending_waypoints:
                self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

        info = self.trust.snapshot()[drone_id]
        self.audit.record(
            self.tick,
            'trust_reset',
            {
                'drone_id': drone_id,
                'trust_score': info['score'],
                'trust_level': info['level'],
            },
        )
        return info

    def set_status(self, drone_id: str, status: str) -> None:
        if status not in DRONE_STATUSES:
            raise ValueError(f'status must be one of {DRONE_STATUSES}')
        for d in self.drones:
            if d.drone_id == drone_id:
                d.status = status
                self.audit.record(self.tick, 'status_changed', {'drone_id': drone_id, 'status': status})
                break
        self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

    def step(self) -> list[DroneState]:
        self.tick += 1
        prev_statuses = [d.status for d in self.drones]
        states = []
        
        for drone in self.drones:
            state = drone.move(self.tick)
            if drone.status != 'compromised':
                alive = self.fuse.check_state(state)
                if not alive:
                    drone.status = 'compromised'
                    prev_route = list(drone.route)
                    drone.route = []
                    if prev_route:
                        self.pending_waypoints.extend(prev_route)
                    state = drone.get_state(self.tick)
                else:
                    self.trust.reward_clean_tick(drone.drone_id)
                    self.fuse.heartbeat(drone.drone_id, self.tick)
            states.append(state)

        status_changed = any(prev != d.status for prev, d in zip(prev_statuses, self.drones))
        has_orphans = bool(self.pending_waypoints) or any(
            d.status != 'active' and d.route for d in self.drones
        )
        if status_changed or has_orphans:
            self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

        return states