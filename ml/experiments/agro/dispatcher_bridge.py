"""Offline queue for comparison only. No routes, device I/O or mission commands."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from .contracts import DroneTelemetryCheck, Sample, SectorRiskScore
from .cv_module import detect
from .docs_embeddings import lookup
from .ml_risk_and_anomaly import MOCK, Models, Observation, risk_features


@dataclass(frozen=True)
class Task:
    score: SectorRiskScore
    drone_id: str
    volume_l: Decimal


@dataclass(frozen=True)
class Plan:
    tasks: list[Task]
    skipped: dict[str, str]
    checks: dict[str, DroneTelemetryCheck]
    remaining_l: dict[str, Decimal]


def build_tasks(
    observations: Iterable[Observation],
    fleet: Iterable[Sample],
    models: Models = MOCK,
    *,
    prioritize: bool = True,
) -> Plan:
    checks: dict[str, DroneTelemetryCheck] = {}
    remaining: dict[str, Decimal] = {}
    for sample in fleet:
        if sample.drone_id in checks:
            raise ValueError(f"Duplicate device: {sample.drone_id}")
        check = models.check(sample)
        checks[sample.drone_id] = check
        if check.status != "CRITICAL" and not check.is_anomaly:
            remaining[sample.drone_id] = Decimal(str(sample.tank_l))

    candidates: list[tuple[SectorRiskScore, Decimal]] = []
    skipped: dict[str, str] = {}
    seen: set[str] = set()
    for sector, frame in observations:
        key = sector.sector_id
        if key in seen:
            raise ValueError(f"Duplicate sector: {key}")
        seen.add(key)
        findings = detect(frame, sector)
        if not findings:
            skipped[key] = "no_finding"
            continue
        if len(findings) > 1:
            skipped[key] = "review_multiple_findings"
            continue
        finding = findings[0]
        rule = lookup(finding.issue_type, sector)
        if rule is None:
            skipped[key] = "no_rule"
            continue
        if sector.wind_ms > rule.max_wind_ms:
            skipped[key] = "wind"
            continue
        risk = models.risk(risk_features(sector, finding))
        score = SectorRiskScore(
            key, risk, 1 if risk >= 0.7 else 2 if risk >= 0.4 else 3, rule
        )
        volume = Decimal(str(sector.area_ha)) * Decimal(str(rule.dosage_l_per_ha))
        candidates.append((score, volume))

    if prioritize:
        candidates.sort(key=lambda pair: -pair[0].risk_score)
    tasks: list[Task] = []
    for score, volume in candidates:
        device = next((key for key, tank in remaining.items() if tank >= volume), None)
        if device is None:
            skipped[score.sector_id] = "tank" if remaining else "no_eligible_device"
            continue
        remaining[device] -= volume
        tasks.append(Task(score, device, volume))
    return Plan(tasks, skipped, checks, remaining)
