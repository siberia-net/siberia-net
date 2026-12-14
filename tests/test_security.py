import numpy as np
from kardon.core.schemas import Command, DroneState
from research.security.anomaly import AnomalyDetector
from research.security.audit import AuditLog
from research.security.auth import CommandAuthenticator
from research.swarm.drone import Drone
from research.swarm.engine import SwarmEngine


def test_per_drone_keys_block_replay_and_cross_drone_use():
    auth = CommandAuthenticator({'UNIT-01': 'key-1', 'UNIT-02': 'key-2'})
    cmd1 = auth.sign('UNIT-01', 1, 10.0, 20.0)
    cmd2 = auth.sign('UNIT-01', 2, 10.01, 20.01)

    assert auth.verify(cmd1) is True
    assert auth.verify(cmd1) is False
    assert auth.verify(cmd2) is True

    stolen_key_attacker = CommandAuthenticator({'UNIT-02': 'key-1'})
    cross_cmd = stolen_key_attacker.sign('UNIT-02', 1, 10.0, 20.0)
    assert auth.verify(cross_cmd) is False


def test_tampered_command_is_rejected():
    auth = CommandAuthenticator({'UNIT-01': 'key-1'})
    real_cmd = auth.sign('UNIT-01', 1, 10.0, 20.0)
    tampered = Command(
        drone_id=real_cmd.drone_id,
        tick=real_cmd.tick,
        target_x=99.0,
        target_y=real_cmd.target_y,
        signature=real_cmd.signature,
    )
    assert auth.verify(tampered) is False


def test_onboard_geofence_blocks_hijacked_server_command():
    zone = [(0.0, 0.0), (0.05, 0.0), (0.05, 0.05), (0.0, 0.05)]
    auth = CommandAuthenticator({'UNIT-01': 'key-1'})
    drone = Drone('UNIT-01', 0.01, 0.01, geofence=zone)

    valid_cmd = auth.sign('UNIT-01', 1, 0.02, 0.02)
    assert drone.apply_command(valid_cmd, auth) is True
    assert drone.route == [(0.02, 0.02)]

    hijacked_cmd = auth.sign('UNIT-01', 2, 5.0, 5.0)
    assert drone.apply_command(hijacked_cmd, auth) is False
    assert drone.route == []
    assert drone.status == 'charging'


def test_physics_and_isolation_forest_isolate_compromised_drone():
    rng = np.random.default_rng(42)
    normal_data = [
        (float(rng.normal(0.005, 0.0002)), float(rng.normal(-1.5, 0.05)))
        for _ in range(100)
    ]
    detector = AnomalyDetector(max_speed=0.005, max_drain=1.5)
    detector.fit(normal_data)

    zone = [(0.00, 0.00), (0.04, 0.00), (0.04, 0.06), (0.00, 0.06)]
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=3, speed=0.005)
    total = engine.start_mission(zone, step=0.01)

    s1 = DroneState('UNIT-01', 1, 0.0, 0.0, 90.0, 'active')
    s2 = DroneState('UNIT-01', 2, 0.005, 0.0, 88.5, 'active')
    teleport = DroneState('UNIT-01', 3, 1.5, 1.5, 87.0, 'active')
    subtle_spoof = DroneState('UNIT-01', 3, 0.0122, 0.0, 88.4, 'active')

    assert detector.check(s1) is False
    assert detector.check(s2) is False
    assert detector.check(teleport) is True
    assert detector.check(subtle_spoof) is True

    engine.set_status('UNIT-01', 'compromised')
    assert engine.drones[0].status == 'compromised'
    assert engine.drones[0].route == []
    active = [d for d in engine.drones if d.status == 'active']
    assert sum(len(d.route) for d in active) == total


def test_audit_log_detects_history_tampering():
    log = AuditLog()
    log.record(1, 'telemetry', {'drone_id': 'UNIT-01', 'x': 0.01, 'y': 0.01})
    log.record(2, 'telemetry', {'drone_id': 'UNIT-01', 'x': 0.015, 'y': 0.01})
    assert log.verify_chain() is True

    log.entries[0]['data']['x'] = 99.0
    assert log.verify_chain() is False

def test_engine_auto_isolates_spoofed_drone_and_logs_audit():
    zone = [(0.00, 0.00), (0.04, 0.00), (0.04, 0.06), (0.00, 0.06)]
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=3, speed=0.005)
    engine.start_mission(zone, step=0.01)

    engine.step()
    remaining_before = sum(len(d.route) for d in engine.drones)
    engine.drones[0].x += 2.0

    states = engine.step()
    assert states[0].status == 'compromised'
    assert engine.drones[0].route == []
    active = [d for d in engine.drones if d.status == 'active']
    assert len(active) == 2
    assert sum(len(d.route) for d in active) >= remaining_before - 2
    assert engine.audit.verify_chain() is True
    assert any(e['event'] == 'anomaly_detected' for e in engine.audit.entries)


def test_engine_blocks_hijacked_command_via_geofence_and_rebalances():
    zone = [(0.00, 0.00), (0.04, 0.00), (0.04, 0.06), (0.00, 0.06)]
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=2, speed=0.005)
    total = engine.start_mission(zone, step=0.01)

    hijacked = engine.auth.sign('UNIT-01', 1, 5.0, 5.0)
    assert engine.send_command(hijacked) is False
    assert engine.drones[0].status == 'charging'
    assert engine.drones[0].route == []
    assert len(engine.drones[1].route) == total
    assert engine.audit.verify_chain() is True
    assert any(e['event'] == 'command_rejected' for e in engine.audit.entries)