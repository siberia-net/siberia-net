from __future__ import annotations

from kardon.vision.evaluation import binary_metrics, expected_calibration_error


def test_binary_metrics_known_values() -> None:
    y = [1, 1, 0, 0]
    p = [0.9, 0.2, 0.8, 0.1]
    m = binary_metrics(y, p, 0.5)
    assert m["confusion"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert m["accuracy"] == 0.5
    assert m["precision"] == 0.5
    assert m["recall"] == 0.5
    assert m["f1"] == 0.5
    assert m["false_positive_rate"] == 0.5
    assert m["brier"] == 0.325
    assert m["accuracy_ci95"][0] < 0.5 < m["accuracy_ci95"][1]


def test_ece_non_negative() -> None:
    y = [1, 0, 1, 0]
    p = [0.9, 0.1, 0.6, 0.4]
    ece = expected_calibration_error(y, p)
    assert 0.0 <= ece <= 1.0


def test_perfect_predictions() -> None:
    m = binary_metrics([1, 0, 1, 0], [0.99, 0.01, 0.8, 0.2], 0.5)
    assert m["accuracy"] == 1.0
    assert m["f1"] == 1.0
    assert m["false_positive_rate"] == 0.0
