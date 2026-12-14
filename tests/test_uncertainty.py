from __future__ import annotations

from kardon.vision.uncertainty import assess_uncertainty, binary_entropy


def test_entropy_bounds() -> None:
    assert binary_entropy(0.0) == 0.0
    assert binary_entropy(1.0) == 0.0
    assert abs(binary_entropy(0.5) - 1.0) < 1e-9
    assert binary_entropy(0.9) < binary_entropy(0.6)


def test_uncertainty_is_high_near_threshold_and_low_quality() -> None:
    near = assess_uncertainty(0.5, threshold=0.5, quality_score=1.0)
    far = assess_uncertainty(0.99, threshold=0.5, quality_score=1.0)
    blurry = assess_uncertainty(0.99, threshold=0.5, quality_score=0.0)
    assert near["level"] == "high"
    assert far["level"] == "low"
    assert blurry["score"] > far["score"]
    assert near["calibrated"] is False
    assert 0.0 <= far["score"] <= 1.0
