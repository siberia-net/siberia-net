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