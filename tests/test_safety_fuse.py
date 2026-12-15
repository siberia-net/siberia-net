from __future__ import annotations
from kardon.core.schemas import DroneState
from research.security.anomaly import AnomalyDetector
from research.security.audit import AuditLog
from research.security.auth import CommandAuthenticator
from research.security.fuse import SafetyFuse
from research.security.trust import TrustManager
from research.swarm.engine import SwarmEngine
from dataclasses import dataclass

def test_valid_command_keeps_fuse_closed():
    eng = SwarmEngine(n_drones = 1, prefix = 'T')
    drone_id = eng.drones[0].drone_id
    eng.detector.check = lambda state: True
    eng.step()

    assert eng.drones[0].status == 'compromised'
    assert eng.fuse.is_tripped(drone_id)
    assert eng.trust.get_level(drone_id) == 'revoked'
    events = [e['event'] for e in eng.audit.entries]
    assert 'anomaly_detected' in events and 'fuse_tripped' in events

def test_deadman_timeout_trips_without_heartbeat():
    fuse = SafetyFuse(
        trust = TrustManager(),
        auth = CommandAuthenticator({'D-01': 'secret'}),
        anomaly = AnomalyDetector(max_speed = 1.0),
        consensus = None,
        audit = AuditLog(),
        ttl_ticks = 5,
    )
    s1 = DroneState('D-01', 1, 0.0, 0.0, 100.0, 'active')
    s2 = DroneState('D-01', 10, 0.0, 0.0, 99.0, 'active')
    assert fuse.check_state(s1) is True
    assert fuse.check_state(s2) is False
    assert fuse.is_tripped('D-01')
    assert fuse._status('D-01').reason == 'deadman_timeout'

def test_reset_restores_drone():
    eng = SwarmEngine(n_drones = 1, prefix = 'T')
    drone_id = eng.drones[0].drone_id
    eng.fuse.trip(drone_id, eng.tick, 'manual_test')
    assert eng.fuse.is_tripped(drone_id)
    eng.reset_drone_trust(drone_id)
    assert not eng.fuse.is_tripped(drone_id)
    assert eng.trust.get_level(drone_id) == 'full'