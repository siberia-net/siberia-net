import math
from kardon.core.schemas import DroneState
from research.security.consensus import SwarmConsensus


def _st(drone_id: str, x: float, y: float, tick: int = 1, status: str = 'active') -> DroneState:
    return DroneState(
        drone_id=drone_id,
        tick=tick,
        x=x,
        y=y,
        battery=90.0,
        status=status,
    )


def test_no_discrepancy_when_distances_match_gps():
    d1 = _st('U-01', 0.0, 0.0)
    d2 = _st('U-02', 0.01, 0.0)
    d3 = _st('U-03', 0.0, 0.01)

    dists = {
        ('U-01', 'U-02'): 0.01,
        ('U-01', 'U-03'): 0.01,
        ('U-02', 'U-03'): math.hypot(0.01, 0.01),
    }

    sc = SwarmConsensus(tolerance=0.002, min_peers=2)
    report = sc.evaluate([d1, d2, d3], dists)

    assert report.suspect_ids == []
    assert report.estimated_positions == {}


def test_detects_spoofed_drone_and_estimates_real_position():
    # Реальная позиция U-03 была (0.0, 0.01), но по GPS он «уехал» в (0.0, 0.05)
    real_x, real_y = 0.0, 0.01
    d1 = _st('U-01', 0.0, 0.0)
    d2 = _st('U-02', 0.01, 0.0)
    d3_spoofed = _st('U-03', 0.0, 0.05)

    dists = {
        ('U-01', 'U-02'): 0.01,
        ('U-01', 'U-03'): math.hypot(real_x - d1.x, real_y - d1.y),
        ('U-02', 'U-03'): math.hypot(real_x - d2.x, real_y - d2.y),
    }

    sc = SwarmConsensus(tolerance=0.002, min_peers=2)
    report = sc.evaluate([d1, d2, d3_spoofed], dists)

    assert 'U-03' in report.suspect_ids
    assert 'U-01' not in report.suspect_ids
    assert 'U-02' not in report.suspect_ids
    assert set(report.votes_against['U-03']) == {'U-01', 'U-02'}

    est_x, est_y = report.estimated_positions['U-03']
    assert math.hypot(est_x - real_x, est_y - real_y) < 0.002