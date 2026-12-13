"""Reproducible synthetic observations, independent labels and optional estimators."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from math import exp
from random import Random

from .contracts import CVFinding, DroneTelemetryCheck, Sample, Sector
from .cv_module import MockFrame, detect

SEED = 42
Observation = tuple[Sector, MockFrame | None]
Predict = Callable[[list[float]], float]


@dataclass(frozen=True)
class Models:
    risk: Predict
    anomaly: Predict

    def check(self, sample: Sample) -> DroneTelemetryCheck:
        score = self.anomaly(sample.features())
        return DroneTelemetryCheck(sample.drone_id, sample.status, score > 0, score)


def risk_features(sector: Sector, finding: CVFinding) -> list[float]:
    return [
        finding.confidence,
        finding.severity,
        float(finding.issue_type == "spots"),
        sector.moisture,
        sector.rainfall_mm,
        sector.history,
    ]


def cv_baseline(x: list[float]) -> float:
    return x[0] * x[1]


def threshold(x: list[float]) -> float:
    return max(x[0] / 65, x[1] / 0.6, x[2] / 17) - 1


MOCK = Models(cv_baseline, threshold)


def fields(ids: range, seed: int = SEED) -> Iterator[tuple[Sector, MockFrame, int]]:
    """One noisy outcome per sector, with a shared effect within each field."""
    for field in ids:
        rng = Random(f"field/{seed}/{field}")
        effect = rng.gauss(0, 0.4)
        for i in range(24):
            sector = Sector(
                f"F{field}-{i}",
                field / 1000,
                i / 1000,
                "wheat",
                rng.choice([0.5, 1, 1.5]),
                rng.uniform(0, 6),
                rng.random(),
                rng.uniform(0, 30),
                rng.random(),
            )
            issue = rng.choice(["spots", "weeds"])
            latent = rng.random()
            frame = MockFrame(
                issue, rng.uniform(0.35, 1), min(1.0, max(0.0, rng.gauss(latent, 0.12)))
            )
            humidity = sector.moisture if issue == "spots" else 1 - sector.moisture
            logit = (
                4 * latent
                + 2.8 * humidity
                + 2.5 * sector.history
                + sector.rainfall_mm / 15
                + frame.confidence
                + effect
                - 7.5
            )
            yield sector, frame, int(rng.random() < 1 / (1 + exp(-logit)))


def samples(ids: range, faults: bool, seed: int = SEED) -> Iterator[tuple[Sample, int]]:
    """Inject occasional shifts only into the evaluation population."""
    for device in ids:
        rng = Random(f"device/{seed}/{device}")
        bias = rng.gauss(0, 1)
        for _ in range(20):
            fault = faults and rng.random() < 0.15
            shift = rng.choice([0.6, 1.0, 1.4]) if fault else 0
            yield (
                Sample(
                    f"D{device}",
                    "OK",
                    6,
                    rng.gauss(45 + bias + 14 * shift, 5),
                    abs(rng.gauss(0.25 + 0.27 * shift, 0.08)),
                    abs(rng.gauss(10 + 3 * shift, 2)),
                ),
                int(fault),
            )


def train(seed: int = SEED) -> Models:
    from catboost import CatBoostClassifier
    from sklearn.ensemble import IsolationForest

    rows = list(fields(range(80), seed))
    classifier = CatBoostClassifier(
        iterations=100,
        depth=5,
        learning_rate=0.08,
        random_seed=seed,
        thread_count=1,
        verbose=False,
        allow_writing_files=False,
    )
    classifier.fit(
        [risk_features(s, detect(f, s)[0]) for s, f, _ in rows], [y for _, _, y in rows]
    )
    forest = IsolationForest(random_state=seed, contamination=0.04, n_jobs=1)
    forest.fit([s.features() for s, _ in samples(range(60), False, seed)])

    def probability(x: list[float]) -> float:
        return float(classifier.predict_proba([x])[0, 1])

    def anomaly(x: list[float]) -> float:
        return -float(forest.decision_function([x])[0])

    return Models(probability, anomaly)


def evaluate(models: Models, seed: int = SEED) -> dict[str, dict[str, float]]:
    from sklearn.metrics import f1_score, roc_auc_score

    def metrics(
        rows: list[tuple[list[float], int]], predict: Predict, cutoff: float
    ) -> dict[str, float]:
        labels = [y for _, y in rows]
        scores = [predict(x) for x, _ in rows]
        predictions = [int(score > cutoff) for score in scores]
        return {
            "n": len(labels),
            "positive": sum(labels),
            "roc_auc": round(float(roc_auc_score(labels, scores)), 4),
            "f1": round(float(f1_score(labels, predictions, zero_division=0)), 4),
            "macro_f1": round(
                float(f1_score(labels, predictions, average="macro", zero_division=0)),
                4,
            ),
        }

    risk = [
        (risk_features(s, detect(f, s)[0]), y)
        for s, f, y in fields(range(80, 100), seed)
    ]
    telemetry = [
        (sample.features(), y) for sample, y in samples(range(60, 80), True, seed)
    ]
    return {
        "catboost": metrics(risk, models.risk, 0.5),
        "cv_baseline": metrics(risk, cv_baseline, 0.5),
        "isolation_forest": metrics(telemetry, models.anomaly, 0),
        "threshold": metrics(telemetry, threshold, 0),
    }
