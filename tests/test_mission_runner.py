import json

from research.swarm.mission_runner import MissionRunner


def test_runner_patrol_and_failure_rebalance():
    runner = MissionRunner(n_drones=4, seed=1)
    runner.step(3)
    target = runner.engine.drones[0].drone_id
    runner.trigger_failure(target)

    assert runner.engine.drones[0].status == 'failed'
    assert runner.engine.drones[0].route == []
    active = [d for d in runner.engine.drones if d.status == 'active']
    assert len(active) == 3
    assert sum(len(d.route) for d in active) > 0
    assert runner.get_metrics()['audit_valid'] is True


def test_runner_cyber_attacks_and_audit_tamper():
    runner = MissionRunner(n_drones=3, seed=2)
    runner.step(1)
    first_id = runner.engine.drones[0].drone_id
    second_id = runner.engine.drones[1].drone_id

    runner.trigger_gps_spoof(first_id)
    assert runner.engine.drones[0].status == 'compromised'

    assert runner.trigger_geofence_attack(second_id) is False
    assert runner.engine.drones[1].status == 'charging'

    metrics = runner.get_metrics()
    assert metrics['incidents'] >= 2
    assert metrics['audit_valid'] is True

    assert runner.tamper_audit_log() is True
    assert runner.get_metrics()['audit_valid'] is False


def test_runner_presets_custom_inspector_and_export():
    runner = MissionRunner(
        n_drones=4,
        seed=3,
        inspector=lambda drone_id, _pt: ('Очаг пожара', 0.95),
    )
    runner.step(4)
    assert len(runner.findings) > 0
    assert runner.findings[0]['source'] == 'custom'

    attack_metrics = runner.run_preset('attack')
    assert attack_metrics['incidents'] >= 2
    assert attack_metrics['audit_valid'] is True

    report = json.loads(runner.export_report())
    assert 'metrics' in report
    assert 'drones' in report
    assert 'audit_log' in report