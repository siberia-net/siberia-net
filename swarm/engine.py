from app.schemas import DroneState
from swarm.dispatcher import assign_routes, generate_grid
from swarm.drone import Drone

class SwarmEngine:
    def __init__(
        self,
        base_x: float = 0.0,
        base_y: float = 0.0,
        n_drones: int = 5,
        prefix: str = 'UNIT',
        speed: float = 0.005,
    ):
        self.tick = 0
        self.drones = [
            Drone(f'{prefix}-{i + 1:02d}', base_x, base_y + i * 0.002, speed=speed)
            for i in range(n_drones)
        ]

    def start_mission(self, polygon_coords: list[tuple[float, float]], step: float = 0.01) -> int:
        waypoints = generate_grid(polygon_coords, step)
        assign_routes(self.drones, waypoints)
        return len(waypoints)

    def step(self) -> list[DroneState]:
        self.tick += 1
        return [drone.move(self.tick) for drone in self.drones]

from app.schemas import DRONE_STATUSES, DroneState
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
    ):
        self.tick = 0
        self.pending_waypoints: list[tuple[float, float]] = []
        self.drones = [
            Drone(f'{prefix}-{i + 1:02d}', base_x, base_y + i * 0.002, speed=speed)
            for i in range(n_drones)
        ]

    def start_mission(self, polygon_coords: list[tuple[float, float]], step: float = 0.01) -> int:
        waypoints = generate_grid(polygon_coords, step)
        self.pending_waypoints = []
        assign_routes(self.drones, waypoints)
        return len(waypoints)

    def set_status(self, drone_id: str, status: str) -> None:
        if status not in DRONE_STATUSES:
            raise ValueError(f'status must be one of {DRONE_STATUSES}')
        for d in self.drones:
            if d.drone_id == drone_id:
                d.status = status
                break
        self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

    def step(self) -> list[DroneState]:
        self.tick += 1
        prev_statuses = [d.status for d in self.drones]
        states = [drone.move(self.tick) for drone in self.drones]

        status_changed = any(prev != d.status for prev, d in zip(prev_statuses, self.drones))
        has_orphans = bool(self.pending_waypoints) or any(
            d.status != 'active' and d.route for d in self.drones
        )
        if status_changed or has_orphans:
            self.pending_waypoints = rebalance_routes(self.drones, self.pending_waypoints)

        return states