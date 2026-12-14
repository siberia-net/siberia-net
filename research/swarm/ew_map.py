from __future__ import annotations
from dataclasses import dataclass
import heapq
import math

Point = tuple[float, float]
GridCell = tuple[int, int]

@dataclass
class JammerZone:
    zone_id: str
    x: float
    y: float
    radius: float
    intensity: float = 1.0

    def risk_at(self, px: float, py: float) -> float:
        if self.radius <= 0.0 or self.intensity <= 0.0:
            return 0.0
        dist = math.hypot(px - self.x, py - self.y)
        if dist >= self.radius:
            return 0.0
        falloff = 1.0 - (dist / self.radius)
        return round(self.intensity * falloff, 4)

class EWMap:
    def __init__(self, cell_size: float = 0.002, jammer_penalty: float = 25.0) -> None:
        self.cell_size = max(1e-6, float(cell_size))
        self.jammer_penalty = float(jammer_penalty)
        self.zones: list[JammerZone] = []

    def add_zone(
        self,
        zone_id: str,
        x: float,
        y: float,
        radius: float,
        intensity: float = 1.0,
    ) -> JammerZone:
        zone = JammerZone(
            zone_id = zone_id,
            x = float(x),
            y = float(y),
            radius = max(0.0, float(radius)),
            intensity = max(0.0, float(intensity)),
        )
        self.zone = [z for z in self.zone if z.zone_id != zone_id]
        self.zone.append(zone)
        return zone

    def remove_zone(self, zone_id: str) -> bool:
        before = len(self.zones)
        self.zones = [z for z in self.zones if z.zone_id != zone_id]
        return len(self.zones) < before

    def clear_zones(self) -> None:
        self.zones.clear()

    def jammer_level_at(self, px: float, py: float) -> float:
        total = 0.0
        for z in self.zones:
            total += z.risk_at(px, py)
        return min(1.0, round(total, 4))
    
    def cell_cost(self, px: float, py: float, step_dist: float) -> float:
        level = self.jammer_level_at(px, py)
        return step_dist * (1.0 + self.jammer_penalty * (level ** 2))

    def _to_cell(self, pt: Point) -> GridCell:
        return (
            round(pt[0] / self.cell_size),
            round(pt[1] / self.cell_size),
        )

    def _to_point(self, cell: GridCell) -> Point:
        return (
            round(cell[0] * self.cell_size, 6),
            round(cell[1] * self.cell_size, 6),
        )

    def find_path(
        self,
        start: Point,
        goal: Point,
        max_expansions: int = 8000,
    ) -> list[Point]:
        if start == goal:
            return [goal]

        start_cell = self._to_cell(start)
        goal_cell = self._to_cell(goal)

        if start_cell == goal_cell:
            return [start, goal]

        neighbors = [
            (1, 0, 1.0),
            (-1, 0, 1.0),
            (0, 1, 1.0),
            (0, -1, 1.0),
            (1, 1, math.sqrt(2.0)),
            (1, -1, math.sqrt(2.0)),
            (-1, 1, math.sqrt(2.0)),
            (-1, -1, math.sqrt(2.0)),
        ]

        open_heap: list[tuple[float, GridCell]] = []
        heapq.heappush(open_heap, (0.0, start_cell))

        came_from: dict[GridCell, GridCell] = {}
        g_score: dict[GridCell, float] = {start_cell: 0.0}
        closed: set[GridCell] = set()
        expansions = 0

        while open_heap and expansions < max_expansions:
            _, current = heapq.heappop(open_heap)
            if current in closed:
                continue
            closed.add(current)
            expansions += 1

            if current == goal_cell:
                path: list[Point] = [goal]
                node: GridCell | None = current
                while node is not None and node in came_from:
                    prev = came_from[node]
                    if prev != start_cell:
                        path.append(self._to_point(prev))
                    node = prev
                path.reverse()
                if path[0] != start:
                    path.insert(0, start)
                return path

            for dx, dy, factor in neighbors:
                nxt = (current[0] + dx, current[1] + dy)
                if nxt in closed:
                    continue

                nxt_pt = self._to_point(nxt)
                step_cost = self.cell_cost(nxt_pt[0], nxt_pt[1], self.cell_size * factor)
                tentative_g = g_score[current] + step_cost

                if tentative_g < g_score.get(nxt, float('inf')):
                    came_from[nxt] = current
                    g_score[nxt] = tentative_g
                    h = math.hypot(goal_cell[0] - nxt[0], goal_cell[1] - nxt[1]) * self.cell_size
                    heapq.heappush(open_heap, (tentative_g + h, nxt))

        return [start, goal]

    def to_dict(self) -> dict:
        return {
            'cell_size': self.cell_size,
            'jammer_penalty': self.jammer_penalty,
            'zones': [
                {
                    'zone_id': z.zone_id,
                    'x': z.x,
                    'y': z.y,
                    'radius': z.radius,
                    'intensity': z.intensity,
                }
                for z in self.zones
            ],
        }