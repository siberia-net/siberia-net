"""Data shared by the offline experiment. Fractions use the interval [0, 1]."""

from dataclasses import dataclass
from math import inf, isfinite
from typing import Literal

Status = Literal["OK", "WARN", "CRITICAL"]


def _range(value: float, lower: float = 0, upper: float = inf) -> None:
    if not isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{value} outside [{lower}, {upper}]")


def _require(*values: str) -> None:
    if any(not value.strip() for value in values):
        raise ValueError("Empty identifier or description")


@dataclass(frozen=True)
class CVFinding:
    sector_id: str
    lat: float
    lon: float
    issue_type: str
    confidence: float
    severity: float

    def __post_init__(self) -> None:
        _require(self.sector_id, self.issue_type)
        _range(self.lat, -90, 90)
        _range(self.lon, -180, 180)
        _range(self.confidence, 0, 1)
        _range(self.severity, 0, 1)


@dataclass(frozen=True)
class TreatmentRule:
    issue_type: str
    treatment_name: str
    dosage_l_per_ha: float
    max_wind_ms: float
    source_doc: str

    def __post_init__(self) -> None:
        _require(self.issue_type, self.treatment_name, self.source_doc)
        _range(self.dosage_l_per_ha)
        if self.dosage_l_per_ha == 0:
            raise ValueError("Expected a positive synthetic volume")
        _range(self.max_wind_ms)


@dataclass(frozen=True)
class SectorRiskScore:
    sector_id: str
    risk_score: float
    priority: int
    recommended_treatment: TreatmentRule | None

    def __post_init__(self) -> None:
        _require(self.sector_id)
        _range(self.risk_score, 0, 1)
        if self.priority not in (1, 2, 3):
            raise ValueError("Priority must be 1, 2 or 3")


@dataclass(frozen=True)
class DroneTelemetryCheck:
    drone_id: str
    status: Status
    is_anomaly: bool
    anomaly_score: float

    def __post_init__(self) -> None:
        _require(self.drone_id)
        if self.status not in ("OK", "WARN", "CRITICAL") or not isfinite(
            self.anomaly_score
        ):
            raise ValueError("Invalid status or anomaly score")


@dataclass(frozen=True)
class Sector:
    sector_id: str
    lat: float
    lon: float
    crop: str
    area_ha: float
    wind_ms: float
    moisture: float
    rainfall_mm: float
    history: float

    def __post_init__(self) -> None:
        _require(self.sector_id, self.crop)
        _range(self.lat, -90, 90)
        _range(self.lon, -180, 180)
        _range(self.wind_ms)
        _range(self.rainfall_mm)
        _range(self.moisture, 0, 1)
        _range(self.history, 0, 1)
        _range(self.area_ha)
        if self.area_ha == 0:
            raise ValueError("Empty sector")


@dataclass(frozen=True)
class Sample:
    drone_id: str
    status: Status
    tank_l: float
    temperature: float
    vibration: float
    current: float

    def __post_init__(self) -> None:
        _require(self.drone_id)
        _range(self.tank_l)
        _range(self.temperature, -inf)
        _range(self.vibration)
        _range(self.current)
        if self.status not in ("OK", "WARN", "CRITICAL"):
            raise ValueError("Invalid status")

    def features(self) -> list[float]:
        return [self.temperature, self.vibration, self.current]
