"""Synthetic field for the offline demo. Volumes and conditions are invented."""

from __future__ import annotations

import random
from dataclasses import dataclass
from math import cos, radians

from .contracts import CVFinding, DronePassport, Sector, TreatmentRule
from .planner import StrategyResult, compare_strategies


@dataclass(frozen=True)
class DemoField:
    sectors: tuple[Sector, ...]
    findings: dict[str, tuple[CVFinding, ...]]
    rules: dict[str, TreatmentRule]
    fleet: tuple[DronePassport, ...]
    truth: set[str]

    @property
    def area_ha(self) -> float:
        return round(sum(sector.area_ha for sector in self.sectors), 2)

    @property
    def candidates(self) -> int:
        return len(self.findings)


def _rules() -> dict[str, TreatmentRule]:
    return {
        'leaf_spot': TreatmentRule(
            'leaf_spot', 'Фунгицид A', 1.4, 6.0, 'mock://regulations/leaf-spot'
        ),
        'rust': TreatmentRule(
            'rust', 'Фунгицид B', 1.8, 7.0, 'mock://regulations/rust'
        ),
        'aphid': TreatmentRule(
            'aphid', 'Инсектицид C', 1.2, 5.0, 'mock://regulations/aphid'
        ),
        'nutrient_deficit': TreatmentRule(
            'nutrient_deficit', 'Подкормка D', 2.2, 9.0,
            'mock://regulations/nutrient',
        ),
    }


def _fleet(center_lat: float, center_lon: float) -> tuple[DronePassport, ...]:
    return (
        DronePassport(
            'S-01', 'OK', 'scout', 2.0, 2.0, 95.0, 9.0, center_lat, center_lon
        ),
        DronePassport(
            'W-01', 'OK', 'worker', 15.0, 15.0, 90.0, 8.0, center_lat, center_lon
        ),
        DronePassport(
            'W-02', 'WARN', 'worker', 12.0, 12.0, 85.0, 7.0, center_lat,
            center_lon, is_anomaly=True, anomaly_score=0.91,
        ),
        DronePassport(
            'W-03', 'OK', 'worker', 15.0, 15.0, 88.0, 9.0, center_lat, center_lon
        ),
        DronePassport(
            'W-04', 'WARN', 'worker', 8.0, 8.0, 24.0, 6.0, center_lat,
            center_lon,
        ),
        DronePassport(
            'U-01', 'OK', 'universal', 10.0, 10.0, 77.0, 10.0, center_lat,
            center_lon,
        ),
        DronePassport(
            'W-05', 'CRITICAL', 'worker', 15.0, 15.0, 50.0, 8.0, center_lat,
            center_lon,
        ),
    )


def make_demo_field(
    *,
    seed: int = 7,
    n_sectors: int = 100,
    lat0: float = 57.10,
    lon0: float = 83.60,
) -> DemoField:
    """Deterministic field: hidden severity drives both truth and findings."""

    rng = random.Random(seed)
    rules = _rules()
    issue_types = list(rules)
    crops = ['пшеница', 'ячмень', 'рапс', 'кукуруза']

    cols = 10
    dlat = 0.004
    dlon = 0.006 / max(0.2, cos(radians(lat0)))

    sectors: list[Sector] = []
    findings: dict[str, tuple[CVFinding, ...]] = {}
    truth: set[str] = set()

    for index in range(n_sectors):
        row, col = divmod(index, cols)
        sector_id = f'F{index + 1:03d}'
        lat = lat0 + row * dlat
        lon = lon0 + col * dlon
        hidden = rng.random()
        moisture = round(rng.uniform(0.15, 0.95), 2)
        rainfall = round(rng.uniform(0.0, 22.0), 1)
        history = round(rng.uniform(0.0, 1.0), 2)
        sector = Sector(
            sector_id=sector_id,
            lat=round(lat, 6),
            lon=round(lon, 6),
            crop=rng.choice(crops),
            area_ha=round(rng.uniform(0.5, 3.0), 2),
            wind_ms=round(rng.uniform(1.0, 8.0), 1),
            moisture=moisture,
            rainfall_mm=rainfall,
            history=history,
        )
        sectors.append(sector)
        pressure = (
            0.42 * hidden
            + 0.33 * (1.0 - moisture)
            + 0.15 * history
            + 0.1 * (rainfall / 22.0)
        )
        if pressure > 0.55:
            truth.add(sector_id)

        chance = min(0.95, 0.35 + 0.7 * pressure)
        if rng.random() > chance:
            continue
        issue = rng.choice(issue_types)
        confidence = 0.3 + 0.35 * hidden + rng.uniform(-0.25, 0.25)
        severity = 0.3 + 0.45 * hidden + rng.uniform(-0.3, 0.3)
        findings[sector_id] = (
            CVFinding(
                sector_id=sector_id,
                lat=sector.lat,
                lon=sector.lon,
                issue_type=issue,
                confidence=round(min(1.0, max(0.05, confidence)), 3),
                severity=round(min(1.0, max(0.05, severity)), 3),
            ),
        )

    rows_count = (n_sectors - 1) // cols + 1
    center_lat = lat0 + (rows_count - 1) * dlat / 2
    center_lon = lon0 + (cols - 1) * dlon / 2
    fleet = _fleet(round(center_lat, 6), round(center_lon, 6))
    return DemoField(tuple(sectors), findings, rules, fleet, truth)


@dataclass(frozen=True)
class AverageResult:
    """Averaged comparison over several synthetic fields."""

    name: str
    selected: float
    positive: float
    liters: float
    expected: float


def average_comparison(
    *, seed: int = 7, fields: int = 20
) -> list[AverageResult]:
    """Average the four strategies over independent fields.

    One field is noisy; the average is what a jury should compare.
    """

    if fields < 1:
        raise ValueError('Expected at least one field')
    totals: dict[str, list[float]] = {}
    for offset in range(fields):
        field = make_demo_field(seed=seed + offset)
        rows: list[StrategyResult] = compare_strategies(
            field.sectors,
            field.findings,
            field.rules,
            field.fleet,
            field.truth,
            seed=seed + offset,
        )
        for row in rows:
            acc = totals.setdefault(row.name, [0.0, 0.0, 0.0, 0.0])
            acc[0] += row.selected
            acc[1] += row.positive
            acc[2] += row.liters
            acc[3] += row.expected
    return [
        AverageResult(
            name=name,
            selected=round(values[0] / fields, 1),
            positive=round(values[1] / fields, 1),
            liters=round(values[2] / fields, 1),
            expected=round(values[3] / fields, 1),
        )
        for name, values in totals.items()
    ]
