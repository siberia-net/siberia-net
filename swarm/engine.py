from __future__ import annotations
import secrets
from shapely.geometry import Polygon
from app.schemas import Command, DRONE_STATUSES, DroneState
from security.anomaly import AnomalyDetector
from security.audit import AuditLog
from security.auth import CommandAuthenticator, CommandSigner
from security.trust import PENALTIES, TrustManager
from swarm.dispatcher import assign_routes, generate_grid, rebalance_routes
from swarm.drone import Drone
from security.consensus import ConsensusReport, SwarmConsensus
from swarm.ew_map import EWMap, Point
from swarm.fleet_health import FleetHealthMonitor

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
        self.trust = trust or TrustManager()
        self.consensus = SwarmConsensus(tolerance=speed * 0.6, min_peers=2)
        self.last_consensus: ConsensusReport | None = None
        self.ew_map = EWMap()
        self.health = FleetHealthMonitor()

    def start_mission(self, polygon_coords: list[tuple[float, float]], step: float = 0.01) -> int:
        waypoints = generate_grid(polygon_coords, step)
        self.pending_waypoints = []
        fence = Polygon(polygon_coords)
        for d in self.drones:
            d.geofence = fence
        assign_routes(self.drones, waypoints, health = self.health)
        self.audit.record(self.tick, 'mission_started', {'waypoints': len(waypoints)})
        return len(waypoints)

    def send_command(self, cmd: Command, action: str = 'goto') -> bool:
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

    def step(
        self,
        measured_distances: dict[tuple[str, str], float] | None = None,
    ) -> list[DroneState]:
        self.tick += 1
        prev_statuses = [d.status for d in self.drones]
        states = []
        for drone in self.drones:
            state = drone.move(self.tick)
            if drone.status != 'compromised' and self.detector.check(state):
                drone.status = 'compromised'
                score = self.trust.penalize(drone.drone_id, 'gps_jump')
                state = drone.get_state(self.tick)
                self.audit.record(
                    self.tick,
                    'anomaly_detected',
                    {
                        'drone_id': drone.drone_id,
                        'reason': 'gps_jump',
                        'trust_score': score,
                        'trust_level': self.trust.get_level(drone.drone_id),
                    },
                )
            elif drone.status in ('active', 'charging'):
                self.trust.reward_clean_tick(drone.drone_id)
            states.append(state)
        
        if measured_distances:
            report = self.consensus.evaluate(states, measured_distances)
            self.last_consensus = report
            for suspect_id in report.suspect_ids:
                score = self.trust.penalize(suspect_id, 'consensus_mismatch')
                if self.trust.get_level(suspect_id) == 'revoked':
                    d_obj = next((d for d in self.drones if d.drone_id == suspect_id), None)
                    if d_obj is not None:
                        d_obj.status = 'compromised'
                        d_obj.route = []
                self.audit.record(
                    self.tick,
                    'consensus_mismatch',
                    {
                        'drone_id': suspect_id,
                        'accusers': report.votes_against.get(suspect_id, []),
                        'estimated_pos': report.estimated_positions.get(suspect_id),
                        'trust_score': score,
                        'trust_level': self.trust.get_level(suspect_id),
                    },
                )

        status_changed = any(prev != d.status for prev, d in zip(prev_statuses, self.drones))
        has_orphans = bool(self.pending_waypoints) or any(
            d.status != 'active' and d.route for d in self.drones
        )
        if status_changed or has_orphans:
            self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)
        self.sync_health()
        return states

    def sync_health(self):
        for d in self.drones:
            ew_level = self.ew_map.jammer_level_at(d.x, d.y) if hasattr(self, 'ew_map') else 0.0
            active_tasks = len(getattr(d, 'route', []))
            link_ok = getattr(d, 'status', '') != 'LOST'
            self.health.update_drone(
                d.drone_id,
                battery=getattr(d, 'battery', 100.0),
                link_ok=link_ok,
                ew_level=ew_level,
                active_tasks=active_tasks,
            )

    def route_around_ew(self, drone_id: str, goal: Point) -> list[Point]:
        drone = next((d for d in self.drones if d.drone_id == drone_id), None)
        if drone is None:
            raise KeyError(f'unknown drone_id: {drone_id}')
        path = self.ew_map.find_path((drone.x, drone.y), goal)
        drone.route = path[1:] if len(path) > 1 else path
        return drone.route