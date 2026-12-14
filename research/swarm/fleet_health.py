from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DronePassport:
    drone_id: str
    battery: float = 100.0
    link_ok: bool = True
    ew_level: float = 0.0
    active_tasks: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def status(self):
        if not self.link_ok or self.battery <= 15.0 or self.ew_level >= 0.8 or self.errors:
            return 'CRITICAL'
        if self.battery <= 35.0 or self.ew_level >= 0.4 or self.active_tasks >= 3:
            return 'WARN'
        return 'OK'

    @property
    def ready_for_mission(self):
        return self.status != 'CRITICAL'

    def health_score(self):
        score = max(0.0, min(100.0, float(self.battery)))
        if not self.link_ok:
            score -= 40.0
        score -= max(0.0, min(1.0, float(self.ew_level))) * 35.0
        score -= max(0, int(self.active_tasks)) * 5.0
        score -= len(self.errors) * 15.0
        return round(max(0.0, min(100.0, score)), 2)

    def to_dict(self):
        return {
            'drone_id': self.drone_id,
            'status': self.status,
            'ready_for_mission': self.ready_for_mission,
            'health_score': self.health_score(),
            'battery': round(float(self.battery), 1),
            'link_ok': bool(self.link_ok),
            'ew_level': round(float(self.ew_level), 4),
            'active_tasks': int(self.active_tasks),
            'errors': list(self.errors),
        }

class FleetHealthMonitor:
    def __init__(self):
        self.passports: dict[str, DronePassport] = {}

    def register_drone(self, drone_id: str, battery: float = 100.0) -> DronePassport:
        passport = DronePassport(drone_id=drone_id, battery=float(battery))
        self.passports[drone_id] = passport
        return passport

    def update_drone(
        self,
        drone_id: str,
        *,
        battery: float | None = None,
        link_ok: bool | None = None,
        ew_level: float | None = None,
        active_tasks: int | None = None,
        error: str | None = None,
        clear_errors: bool = False,
    ):
        passport = self.passports.get(drone_id)
        if passport is None:
            passport = self.register_drone(drone_id)

        if battery is not None:
            passport.battery = max(0.0, min(100.0, float(battery)))
        if link_ok is not None:
            passport.link_ok = bool(link_ok)
        if ew_level is not None:
            passport.ew_level = max(0.0, min(1.0, float(ew_level)))
        if active_tasks is not None:
            passport.active_tasks = max(0, int(active_tasks))
        if clear_errors:
            passport.errors.clear()
        if error:
            passport.errors.append(error)
        return passport

    def get_passport(self, drone_id: str):
        return self.passports.get(drone_id)

    def available_drones(self):
        return [
            drone_id
            for drone_id, passport in self.passports.items()
            if passport.ready_for_mission
        ]

    def to_dict(self):
        return {
            drone_id: passport.to_dict()
            for drone_id, passport in self.passports.items()
        }