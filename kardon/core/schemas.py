"""Единый контракт данных проекта.

``Command``, ``DroneState`` и ``DefectReport`` — поля из брифа (docs/CONCEPT.md §2).
Они сохранены для будущей совместимости с модулем партнёра, но управление
техникой в этом репозитории не реализуется.

``FrameAnalysis`` — единственный структурированный результат офлайн-анализа.
Все слои (pipeline, storage, UI, PDF) используют его, а не произвольные словари.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

DRONE_STATUSES = ("active", "charging", "failed", "compromised")

# Классы, которые текущий гражданский контур имеет право выдавать.
ALLOWED_DEFECT_TYPES = ("fire", "smoke")
EXCLUDED_MODEL_CLASSES = ("person", "vehicle", "timber_truck", "elephant")
MODEL_CLASSES = ("person", "vehicle", "timber_truck", "fire", "smoke", "elephant")

# Статусы анализа и происхождение записи.
ANALYSIS_STATUSES = ("complete", "partial", "failed")
ANALYSIS_ORIGINS = ("inference", "demo")
ANALYSIS_CATEGORIES = (
    "wildfire",
    "fire",
    "smoke",
    "fire_and_smoke",
    "clear",
    "uncertain",
    "unavailable",
    "objects",
    "vegetation",
)
MODEL_TASKS = ("classification", "detection", "none")
LOCALIZATION_MODES = ("none", "bbox")


@dataclass
class Command:
    """Контракт брифа; не используется для управления техникой."""

    drone_id: str
    tick: int
    target_x: float
    target_y: float
    signature: str


@dataclass
class DroneState:
    """Контракт брифа; в UI допустимы только синтетические DEMO-состояния."""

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
    """Контракт брифа. Создаётся только при наличии реальных координат."""

    drone_id: str
    x: float
    y: float
    defect_found: bool
    defect_type: str
    confidence: float
    image_path: str


@dataclass
class Detection:
    """Реальный bounding box модели детекции. Не создаётся для классификатора."""

    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Detection":
        return cls(
            class_name=str(data["class_name"]),
            confidence=float(data["confidence"]),
            x1=float(data["x1"]),
            y1=float(data["y1"]),
            x2=float(data["x2"]),
            y2=float(data["y2"]),
        )

    @property
    def area_px(self) -> float:
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)


@dataclass
class ModelInfo:
    """Происхождение и режим ML-модели, которая дала результат."""

    model_id: str = "unavailable"
    version: str = ""
    fingerprint: str = ""
    architecture: str = ""
    license: str = "unknown"
    task: str = "none"
    localization: str = "none"
    threshold: float | None = None
    runtime: str = "onnxruntime-cpu"

    def __post_init__(self) -> None:
        if self.task not in MODEL_TASKS:
            raise ValueError(f"model task must be one of {MODEL_TASKS}")
        if self.localization not in LOCALIZATION_MODES:
            raise ValueError(f"localization must be one of {LOCALIZATION_MODES}")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "ModelInfo":
        data = data or {}
        return cls(
            model_id=str(data.get("model_id") or "unavailable"),
            version=str(data.get("version") or ""),
            fingerprint=str(data.get("fingerprint") or ""),
            architecture=str(data.get("architecture") or ""),
            license=str(data.get("license") or "unknown"),
            task=str(data.get("task") or "none"),
            localization=str(data.get("localization") or "none"),
            threshold=data.get("threshold"),
            runtime=str(data.get("runtime") or "onnxruntime-cpu"),
        )


@dataclass
class FrameAnalysis:
    """Результат анализа одного кадра.

    Инварианты:
    - ``category == "unavailable"`` означает, что ML-модель не запускалась;
    - ``detections`` непусто только при ``model.task == "detection"``;
    - ``confidence`` — вероятность классификатора или максимум по детекциям;
    - координаты ``lat``/``lon`` не выдумываются: по умолчанию ``None``.
    """

    analysis_id: str
    created_at: str
    source_id: str
    image_path: str
    image_sha256: str
    width: int
    height: int
    category: str
    confidence: float | None
    status: str
    model: ModelInfo
    detections: list[Detection] = field(default_factory=list)
    vegetation: dict = field(default_factory=dict)
    quality: dict = field(default_factory=dict)
    uncertainty: dict = field(default_factory=dict)
    components: dict = field(default_factory=dict)
    annotation_path: str | None = None
    lat: float | None = None
    lon: float | None = None
    limitations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    origin: str = "inference"
    meta: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.category not in ANALYSIS_CATEGORIES:
            raise ValueError(f"category must be one of {ANALYSIS_CATEGORIES}")
        if self.status not in ANALYSIS_STATUSES:
            raise ValueError(f"status must be one of {ANALYSIS_STATUSES}")
        if self.origin not in ANALYSIS_ORIGINS:
            raise ValueError(f"origin must be one of {ANALYSIS_ORIGINS}")
        if self.confidence is not None and not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("confidence must be in [0, 1] or None")
        # Детекции могут приходить от отдельного детектора, а `model` описывает
        # классификатор кадра. Поэтому task/localization классификатора не
        # навязываются; координаты проверяются на уровне Detection.
        for det in self.detections:
            if det.x2 < det.x1 or det.y2 < det.y1:
                raise ValueError("detection box must have x2>=x1 and y2>=y1")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["detections"] = [d.to_dict() for d in self.detections]
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "FrameAnalysis":
        detections = [
            d if isinstance(d, Detection) else Detection.from_dict(d)
            for d in (data.get("detections") or [])
        ]
        model = data.get("model")
        model_info = model if isinstance(model, ModelInfo) else ModelInfo.from_dict(model)
        return cls(
            analysis_id=str(data["analysis_id"]),
            created_at=str(data["created_at"]),
            source_id=str(data.get("source_id") or ""),
            image_path=str(data["image_path"]),
            image_sha256=str(data.get("image_sha256") or ""),
            width=int(data.get("width") or 0),
            height=int(data.get("height") or 0),
            category=str(data.get("category") or "unavailable"),
            confidence=data.get("confidence"),
            status=str(data.get("status") or "partial"),
            model=model_info,
            detections=detections,
            vegetation=dict(data.get("vegetation") or {}),
            quality=dict(data.get("quality") or {}),
            uncertainty=dict(data.get("uncertainty") or {}),
            components=dict(data.get("components") or {}),
            annotation_path=data.get("annotation_path"),
            lat=data.get("lat"),
            lon=data.get("lon"),
            limitations=list(data.get("limitations") or []),
            warnings=list(data.get("warnings") or []),
            origin=str(data.get("origin") or "inference"),
            meta=dict(data.get("meta") or {}),
        )

    @classmethod
    def from_json(cls, text: str) -> "FrameAnalysis":
        return cls.from_dict(json.loads(text))

    def to_defect_report(self) -> DefectReport | None:
        """Собрать контракт брифа, только если координаты действительно известны."""
        if self.lat is None or self.lon is None:
            return None
        return DefectReport(
            drone_id=self.source_id,
            x=float(self.lat),
            y=float(self.lon),
            defect_found=self.category == "wildfire",
            defect_type=self.category,
            confidence=float(self.confidence or 0.0),
            image_path=self.image_path,
        )
