"""Pheromone field: how risk becomes a shared trail for the planner.

The metaphor is borrowed from ants, the implementation is ordinary math: a
per-sector weight that decays over time and is reinforced where the model sees
risk. Nothing here talks to a drone; it only orders work.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import log2

PHEROMONE_FLOOR = 0.02


def entropy(probability: float) -> float:
    """Normalised binary entropy in [0, 1]; 1 means "model has no idea"."""

    if not 0.0 <= probability <= 1.0:
        raise ValueError(f'{probability} outside [0, 1]')
    if probability in (0.0, 1.0):
        return 0.0
    raw = -probability * log2(probability) - (1 - probability) * log2(1 - probability)
    return raw


def initial_field(risks: Mapping[str, float]) -> dict[str, float]:
    """Start the trail from current risk scores with a small floor."""

    field: dict[str, float] = {}
    for sector_id, risk in risks.items():
        if not 0.0 <= risk <= 1.0:
            raise ValueError(f'Risk for {sector_id} outside [0, 1]')
        field[sector_id] = max(PHEROMONE_FLOOR, risk)
    return field


def evaporate(field: Mapping[str, float], rho: float = 0.15) -> dict[str, float]:
    """Decay every trail; yesterday's problem should not dominate forever."""

    if not 0.0 < rho < 1.0:
        raise ValueError('rho must be in (0, 1)')
    return {
        key: max(PHEROMONE_FLOOR, value * (1.0 - rho))
        for key, value in field.items()
    }


def reinforce(
    field: Mapping[str, float],
    gains: Mapping[str, float],
    rho: float = 0.15,
) -> dict[str, float]:
    """Evaporate, then add a deposit for the sectors a good plan has chosen."""

    updated = evaporate(field, rho)
    for sector_id, gain in gains.items():
        if gain < 0:
            raise ValueError('Negative pheromone gain')
        updated[sector_id] = min(1.0, updated.get(sector_id, PHEROMONE_FLOOR) + gain)
    return updated


def weights(
    sector_ids: Sequence[str],
    field: Mapping[str, float],
    eta: Mapping[str, float],
    alpha: float = 1.0,
    beta: float = 1.0,
) -> list[float]:
    """Selection probabilities for one ant step."""

    raw: list[float] = []
    for sector_id in sector_ids:
        trail = max(PHEROMONE_FLOOR, field.get(sector_id, PHEROMONE_FLOOR))
        cost = max(1e-9, eta.get(sector_id, 1.0))
        raw.append(trail**alpha * cost**beta)
    total = sum(raw)
    if total <= 0:
        return [1.0 / len(raw)] * len(raw)
    return [value / total for value in raw]


def scout_targets(
    uncertainty: Mapping[str, float],
    *,
    limit: int = 12,
    low: float = 0.65,
    high: float = 1.0,
) -> list[str]:
    """Sectors where extra imagery buys the most information.

    Entropy near 0.5 means the model is torn; those are the useful scouts.
    """

    if limit < 0:
        raise ValueError('Negative limit')
    candidates = [
        (sector_id, value)
        for sector_id, value in uncertainty.items()
        if low <= value <= high
    ]
    candidates.sort(key=lambda pair: (-pair[1], pair[0]))
    return [sector_id for sector_id, _ in candidates[:limit]]
