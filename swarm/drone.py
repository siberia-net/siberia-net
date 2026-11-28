import math
import numpy as np
from app.schemas import DroneState


class Drone:
    def __init__(
        self,
        drone_id: str,
        x: float,
        y: float,
        speed: float = 0.005,
        drain_rate: float = 1.5,
        safety_margin: float = 3.0,
        charge_rate: float = 20.0,
    ):
        self.drone_id = drone_id
        self.x = x
        self.y = y
        self.base_x = x
        self.base_y = y
        self.speed = speed
        self.drain_rate = drain_rate
        self.safety_margin = safety_margin
        self.charge_rate = charge_rate
        self.battery = 100.0
        self.status = 'active'
        self.route: list[tuple[float, float]] = []

    def battery_to_base(self) -> float:
        dist = float(np.hypot(self.base_x - self.x, self.base_y - self.y))
        ticks_home = math.ceil(max(0.0, dist / self.speed - 1e-9))
        return round(ticks_home * self.drain_rate, 2)

    def needs_charge(self) -> bool:
        return self.battery <= self.battery_to_base() + self.safety_margin

    def _step_towards(self, tx: float, ty: float) -> bool:
        dx = tx - self.x
        dy = ty - self.y
        dist = float(np.hypot(dx, dy))
        if dist <= self.speed + 1e-9:
            self.x, self.y = tx, ty
            return True
        self.x += (dx / dist) * self.speed
        self.y += (dy / dist) * self.speed
        return False

    def move(self, tick: int) -> DroneState:
        if self.status == 'charging':
            if self.x != self.base_x or self.y != self.base_y:
                self._step_towards(self.base_x, self.base_y)
                self.battery = max(0.0, round(self.battery - self.drain_rate, 2))
            else:
                self.battery = min(100.0, round(self.battery + self.charge_rate, 2))
                if self.battery >= 100.0:
                    self.status = 'active'
            return self.get_state(tick)

        if self.status != 'active' or not self.route:
            return self.get_state(tick)

        if self.needs_charge():
            self.status = 'charging'
            return self.get_state(tick)

        tx, ty = self.route[0]
        if self._step_towards(tx, ty):
            self.route.pop(0)

        self.battery = max(0.0, round(self.battery - self.drain_rate, 2))
        if self.needs_charge():
            self.status = 'charging'

        return self.get_state(tick)

    def get_state(self, tick: int) -> DroneState:
        return DroneState(
            drone_id=self.drone_id,
            tick=tick,
            x=round(self.x, 6),
            y=round(self.y, 6),
            battery=self.battery,
            status=self.status,
        )

import math
import numpy as np
from shapely.geometry import Point, Polygon
from app.schemas import Command, DroneState

class Drone:
    def __init__(
        self,
        drone_id: str,
        x: float,
        y: float,
        speed: float = 0.005,
        drain_rate: float = 1.5,
        safety_margin: float = 3.0,
        charge_rate: float = 20.0,
        geofence: list[tuple[float, float]] | None = None,
    ):
        self.drone_id = drone_id
        self.x = x
        self.y = y
        self.base_x = x
        self.base_y = y
        self.speed = speed
        self.drain_rate = drain_rate
        self.safety_margin = safety_margin
        self.charge_rate = charge_rate
        self.battery = 100.0
        self.status = 'active'
        self.route: list[tuple[float, float]] = []
        self.geofence = Polygon(geofence) if geofence else None

    def apply_command(self, cmd: Command, auth) -> bool:
        if cmd.drone_id != self.drone_id or not auth.verify(cmd):
            return False
        if self.geofence is not None and not self.geofence.covers(Point(cmd.target_x, cmd.target_y)):
            self.route = []
            self.status = 'charging'
            return False
        self.route = [(cmd.target_x, cmd.target_y)]
        return True

    def battery_to_base(self) -> float:
        dist = float(np.hypot(self.base_x - self.x, self.base_y - self.y))
        ticks_home = math.ceil(max(0.0, dist / self.speed - 1e-9))
        return round(ticks_home * self.drain_rate, 2)

    def needs_charge(self) -> bool:
        return self.battery <= self.battery_to_base() + self.safety_margin

    def _step_towards(self, tx: float, ty: float) -> bool:
        dx = tx - self.x
        dy = ty - self.y
        dist = float(np.hypot(dx, dy))
        if dist <= self.speed + 1e-9:
            self.x, self.y = tx, ty
            return True
        self.x += (dx / dist) * self.speed
        self.y += (dy / dist) * self.speed
        return False

    def move(self, tick: int) -> DroneState:
        if self.status == 'charging':
            if self.x != self.base_x or self.y != self.base_y:
                self._step_towards(self.base_x, self.base_y)
                self.battery = max(0.0, round(self.battery - self.drain_rate, 2))
            else:
                self.battery = min(100.0, round(self.battery + self.charge_rate, 2))
                if self.battery >= 100.0:
                    self.status = 'active'
            return self.get_state(tick)

        if self.status != 'active' or not self.route:
            return self.get_state(tick)

        if self.needs_charge():
            self.status = 'charging'
            return self.get_state(tick)

        tx, ty = self.route[0]
        if self._step_towards(tx, ty):
            self.route.pop(0)

        self.battery = max(0.0, round(self.battery - self.drain_rate, 2))
        if self.needs_charge():
            self.status = 'charging'

        return self.get_state(tick)

    def get_state(self, tick: int) -> DroneState:
        return DroneState(
            drone_id=self.drone_id,
            tick=tick,
            x=round(self.x, 6),
            y=round(self.y, 6),
            battery=self.battery,
            status=self.status,
        )