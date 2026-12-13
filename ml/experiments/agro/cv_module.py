"""Replace detect() when labelled frames become available."""

from dataclasses import dataclass

from .contracts import CVFinding, Sector


@dataclass(frozen=True)
class MockFrame:
    issue_type: str
    confidence: float
    severity: float


def detect(frame: MockFrame | None, sector: Sector) -> list[CVFinding]:
    if frame is None:
        return []
    return [
        CVFinding(
            sector.sector_id,
            sector.lat,
            sector.lon,
            frame.issue_type,
            frame.confidence,
            frame.severity,
        )
    ]
