from __future__ import annotations
from dataclasses import dataclass
import math
from kardon.core.schemas import DroneState

@dataclass
class ConsensusReport:
    suspect_ids: list[str]
    estimated_positions: dict[str, tuple[float, float]]
    votes_against: dict[str, list[str]]

class SwarmConsensus:
    def __init__(self, tolerance: float = 0.003, min_peers: int = 2) -> None:
        self.tolerance = float(tolerance)
        self.min_peers = max(1, int(min_peers))

    @staticmethod
    def _get_measured_distance(
        distances: dict[tuple[str, str], float],
        a: str,
        b: str,
    ) -> float | None:
        val = distances.get((a, b))
        if val is None:
            val = distances.get((b, a))
        return float(val) if val is not None else None

    def estimate_position(
        self,
        anchor_positions: list[tuple[float, float, float]],
        init_xy: tuple[float, float],
        steps: int = 80,
        lr: float = 0.1,
    ) -> tuple[float, float]:
        if not anchor_positions:
            return (float(init_xy[0]), float(init_xy[1]))

        x, y = float(init_xy[0]), float(init_xy[1])
        eps = 1e-9

        for _ in range(max(1, steps)):
            grad_x = 0.0
            grad_y = 0.0
            for px, py, target_dist in anchor_positions:
                dx = x - px
                dy = y - py
                dist = math.hypot(dx, dy)
                if dist < eps:
                    continue
                diff = dist - target_dist
                grad_x += 2.0 * diff * (dx / dist)
                grad_y += 2.0 * diff * (dy / dist)
            x -= lr * grad_x
            y -= lr * grad_y
        return (x, y)
    
    def evaluate(
        self,
        states: list[DroneState],
        measured_distances: dict[tuple[str, str], float],
    ) -> ConsensusReport:
        if not states or not measured_distances:
            return ConsensusReport(suspect_ids = [], estimated_positions = {}, votes_against = {})
        
        by_id = {s.drone_id: s for s in states}
        suspect_ids: list[str] = []
        estimated_positions: dict[str, tuple[float, float]] = {}
        votes_against: dict[str, list[str]] = {}

        for target in states:
            accusers: list[str] = []
            honest_anchors: list[tuple[float, float, float]] = []
            checked_peers = 0

            for peer in states:
                if peer.drone_id == target.drone_id:
                    continue
                measured = self._get_measured_distance(
                    measured_distances,
                    target.drone_id,
                    peer.drone_id,
                )
                if measured is None:
                    continue
                checked_peers += 1
                gps_dist = math.hypot(target.x - peer.x, target.y - peer.y)
                if abs(gps_dist - measured) > self.tolerance:
                    accusers.append(peer.drone_id)
                else:
                    honest_anchors.append((peer.x, peer.y, measured))
            votes_against[target.drone_id] = accusers

            if checked_peers >= self.min_peers and len(accusers) > checked_peers / 2.0:
                suspect_ids.append(target.drone_id)
                anchors = honest_anchors if honest_anchors else [
                    (
                        by_id[pid].x,
                        by_id[pid].y,
                        self._get_measured_distance(measured_distances, target.drone_id, pid) or 0.0,
                    )
                    for pid in accusers
                    if pid in by_id and self._get_measured_distance(measured_distances, target.drone_id, pid) is not None
                ]
                estimated_positions[target.drone_id] = self.estimate_position(
                    anchors,
                    (target.x, target.y),
                )
        return ConsensusReport(
            suspect_ids = suspect_ids,
            estimated_positions = estimated_positions,
            votes_against = votes_against,
        )