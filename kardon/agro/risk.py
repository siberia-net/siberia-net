"""Risk models used by the planner.

The planner depends on a small protocol, so a trained CatBoost artifact can be
plugged in later without touching the planning code. The default model is a
fixed-coefficient logistic score: honest placeholder, no training required.
"""

from __future__ import annotations

from math import exp
from typing import Any, Protocol

from .contracts import CVFinding, Sector


class RiskModel(Protocol):
    """Anything that maps a sector and a finding to a probability."""

    name: str

    def predict(self, sector: Sector, finding: CVFinding) -> float: ...


class BaselineRisk:
    """No training: confidence multiplied by severity."""

    name = 'baseline'

    def predict(self, sector: Sector, finding: CVFinding) -> float:
        return finding.confidence * finding.severity


class HeuristicRisk:
    """Fixed-coefficient logistic score over simple agronomic features.

    Coefficients are a placeholder until a CatBoost model is trained on real
    data. They are deterministic, which keeps the demo reproducible.
    """

    name = 'heuristic'

    def __init__(
        self,
        bias: float = -5.2,
        confidence: float = 3.15,
        severity: float = 3.15,
        dryness: float = 1.98,
        history: float = 0.9,
        rain: float = 0.027,
    ) -> None:
        self.bias = bias
        self.confidence = confidence
        self.severity = severity
        self.dryness = dryness
        self.history = history
        self.rain = rain

    def predict(self, sector: Sector, finding: CVFinding) -> float:
        z = (
            self.bias
            + self.confidence * finding.confidence
            + self.severity * finding.severity
            + self.dryness * (1.0 - sector.moisture)
            + self.history * sector.history
            + self.rain * sector.rainfall_mm
        )
        return 1.0 / (1.0 + exp(-z))


class ModelUnavailable(RuntimeError):
    """Raised when a requested model artifact is missing."""


class CatBoostRisk:
    """Adapter for a trained CatBoost classifier.

    The artifact is not trained in this repository yet. The class exists so the
    planner has a stable seam; it refuses to guess when the file is missing.
    """

    name = 'catboost'

    def __init__(self, model_path: str) -> None:
        self.model_path = model_path
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from catboost import CatBoostClassifier
        except ImportError as error:
            raise ModelUnavailable('catboost is not installed') from error
        try:
            model = CatBoostClassifier()
            model.load_model(self.model_path)
        except Exception as error:
            raise ModelUnavailable(f'cannot load {self.model_path}') from error
        self._model = model
        return model

    def predict(self, sector: Sector, finding: CVFinding) -> float:
        model = self._load()
        features = [
            finding.confidence,
            finding.severity,
            sector.moisture,
            sector.rainfall_mm,
            sector.history,
        ]
        value = float(model.predict_proba([features])[0][1])
        return min(1.0, max(0.0, value))


def priority_for(risk: float) -> int:
    """Map a risk score to the three-level priority used in reports."""

    if risk >= 0.7:
        return 1
    if risk >= 0.4:
        return 2
    return 3
