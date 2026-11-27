import numpy as np
from app.schemas import DroneState

class Drone:
    def __init__(self, drone_id: str, x: float, y: float,  speed: float = 0.005):
        self.drone_id = drone_id
        self.x = x
        self.y = y
        self.speed = speed
        self.battery = 100.0
        self.status = 'active'
        self.route: list[tuple[float, float]] = []

    def move(self, tick: int) -> DroneState:
        if self.status != 'active' or not self.route:
            return self.get_state(tick)

        tx, ty = self.route[0]
        dx = tx = self.x
        dy = ty = self.y
        dist = float(np.hypot(dx, dy))

        if dist <= self.speed:
            self.x, self.y = tx, ty
            self.route.pop(0)
        else:
            self.x += (dx / dist) * self.speed
            self.y += (dy / dist) * self.speed

        self.battery = max(0.0, round(self.battery - 1.5, 2))
        if self.battery <= 20.0:
            self.status = 'charging'

        return self.get_state(tick)

    def get_state(self, tick: int) -> DroneState:
        return DroneState(
            drone_id = self.drone_id,
            tick = tick,
            x = round(self.x, 6),
            y = round(self.y, 6),
            battery = self.battery,
            status = self.status,
        )