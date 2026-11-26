"""Data contract with the team.

``Command``, ``DroneState`` and ``DefectReport`` are the field-for-field contract
from the project brief (docs/CONCEPT.md §2). They exist so a future integration
with the swarm module stays compatible, but this repository deliberately does
NOT implement drone control, swarm behaviour or live telemetry.

``FrameAnalysis`` is the civilian offline-analysis result used by the prototype.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

DRONE_STATUSES = ("active", "charging", "failed", "compromised")

# Classes the current civilian scope may emit. Everything else is filtered out.
ALLOWED_DEFECT_TYPES = ("fire", "smoke")

# Explicitly excluded by the project scope: no people or transport tracking.
EXCLUDED_MODEL_CLASSES = ("person", "vehicle", "timber_truck", "elephant")

MODEL_CLASSES = (
    "person",
    "vehicle",
    "timber_truck",
    "fire",
    "smoke",
    "elephant",
)


@dataclass
class Command:
    drone_id: str
    tick: int
    target_x: float
    target_y: float
    signature: str


@dataclass
class DroneState:
    drone_id: str
    tick: int
    x: float
    y: float
    battery: float
    status: str = "active"

    def __post_init__(self) -> None:
        if self.status not in DRONE_STATUSES:
            raise ValueError(f"status must be one of {DRONE_STATUSES}")


@dataclass
class DefectReport:
    drone_id: str
    x: float
    y: float
    defect_found: bool
    defect_type: str
    confidence: float
    image_path: str


@dataclass
class Detection:
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class FrameAnalysis:
    analysis_id: str
    created_at: str
    image_path: str
    image_sha256: str
    width: int
    height: int
    classification: dict = field(default_factory=dict)
    detections: list[Detection] = field(default_factory=list)
    max_confidence: float | None = None
    model_available: bool = False
    model: str | None = None
    vegetation: dict = field(default_factory=dict)
    quality: dict = field(default_factory=dict)
    annotation_path: str | None = None
    limitations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
