"""Run the standard-library demo or train and evaluate both models."""

import argparse
import json
from collections import Counter
from typing import Any

from .contracts import Sample
from .dispatcher_bridge import build_tasks
from .ml_risk_and_anomaly import (
    MOCK,
    SEED,
    Models,
    Observation,
    evaluate,
    fields,
    train,
)


def compare(models: Models) -> dict[str, Any]:
    fleet = [
        Sample("D-demo", "OK", 6, 45, 0.25, 10),
        Sample("D-critical", "CRITICAL", 6, 45, 0.25, 10),
        Sample("D-outlier", "OK", 6, 95, 1.2, 30),
    ]
    result: dict[str, Any] = {}
    policies = [("input_order", False, MOCK.risk), ("cv_order", True, MOCK.risk)]
    if models is not MOCK:
        policies.append(("ml_order", True, models.risk))
    for name, prioritize, predictor in policies:
        policy = Models(predictor, models.anomaly)
        selected = hits = 0
        volume_l = 0.0
        skipped: Counter[str] = Counter()
        for idx in range(80, 100):
            rows = list(fields(range(idx, idx + 1)))
            observations: list[Observation] = [(s, f) for s, f, _ in rows]
            outcomes = {s.sector_id: y for s, _, y in rows}
            plan = build_tasks(observations, fleet, policy, prioritize=prioritize)
            volume_l += sum(float(t.volume_l) for t in plan.tasks)
            selected += len(plan.tasks)
            hits += sum(outcomes[t.score.sector_id] for t in plan.tasks)
            skipped.update(plan.skipped.values())
        result[name] = {
            "selected": selected,
            "positive_selected": hits,
            "volume_l": volume_l,
            "skipped": dict(skipped),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ml", action="store_true", help="Train CatBoost and Isolation Forest"
    )
    args = parser.parse_args()
    models = train() if args.ml else MOCK
    report: dict[str, Any] = {
        "synthetic": True,
        "seed": SEED,
        "mode": "ml" if args.ml else "mock",
    }
    if args.ml:
        report["metrics"] = evaluate(models)
    report["comparison_20_fields_6_l_each"] = compare(models)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
