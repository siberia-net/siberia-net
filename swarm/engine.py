import secrets
from shapely.geometry import Polygon
from app.schemas import Command, DRONE_STATUSES, DroneState
from security.anomaly import AnomalyDetector
from security.audit import AuditLog
from security.auth import CommandAuthenticator
from swarm.dispatcher import assign_routes, generate_grid, rebalance_routes
from swarm.drone import Drone


class SwarmEngine:
    def __init__(
        self,
        base_x: float = 0.0,
        base_y: float = 0.0,
        n_drones: int = 5,
        prefix: str = 'UNIT',
        speed: float = 0.005,
        keys: dict[str, str] | None = None,
    ):
        self.tick = 0
        self.pending_waypoints: list[tuple[float, float]] = []
        self.drones = [
            Drone(f'{prefix}-{i + 1:02d}', base_x, base_y + i * 0.002, speed=speed)
            for i in range(n_drones)
        ]
        drone_keys = keys or {d.drone_id: secrets.token_hex(16) for d in self.drones}
        self.auth = CommandAuthenticator(drone_keys)
        self.detector = AnomalyDetector(max_speed=speed)
        self.audit = AuditLog()

    def start_mission(self, polygon_coords: list[tuple[float, float]], step: float = 0.01) -> int:
        waypoints = generate_grid(polygon_coords, step)
        self.pending_waypoints = []
        fence = Polygon(polygon_coords)
        for d in self.drones:
            d.geofence = fence
        assign_routes(self.drones, waypoints)
        self.audit.record(self.tick, 'mission_started', {'waypoints': len(waypoints)})
        return len(waypoints)

    def send_command(self, cmd: Command) -> bool:
        for d in self.drones:
            if d.drone_id == cmd.drone_id:
                prev_route = list(d.route)
                ok = d.apply_command(cmd, self.auth)
                event = 'command_accepted' if ok else 'command_rejected'
                self.audit.record(self.tick, event, {'drone_id': cmd.drone_id, 'tick': cmd.tick})
                if not ok and d.status != 'active':
                    if not d.route and prev_route:
                        self.pending_waypoints.extend(prev_route)
                    self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)
                return ok
        self.audit.record(self.tick, 'command_rejected', {'drone_id': cmd.drone_id, 'reason': 'unknown'})
        return False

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
            if drone.status != 'compromised' and self.detector.check(state):
                drone.status = 'compromised'
                state = drone.get_state(self.tick)
                self.audit.record(self.tick, 'anomaly_detected', {'drone_id': drone.drone_id})
            states.append(state)

        status_changed = any(prev != d.status for prev, d in zip(prev_statuses, self.drones))
        has_orphans = bool(self.pending_waypoints) or any(
            d.status != 'active' and d.route for d in self.drones
        )
        if status_changed or has_orphans:
            self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

        return states