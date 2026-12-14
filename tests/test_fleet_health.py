from research.swarm.fleet_health import DronePassport, FleetHealthMonitor

def test_passport_statuses_and_score():
    p = DronePassport(drone_id='d1')
    assert p.status == 'OK'
    assert p.ready_for_mission is True
    assert p.health_score() == 100.0
    p.battery = 30.0
    assert p.status == 'WARN'
    assert p.ready_for_mission is True
    p.battery = 10.0
    assert p.status == 'CRITICAL'
    assert p.ready_for_mission is False

def test_monitor_update_and_available_drones():
    monitor = FleetHealthMonitor()
    monitor.register_drone('d1', battery=90.0)
    monitor.register_drone('d2', battery=80.0)
    monitor.update_drone('d2', link_ok=False)
    assert monitor.available_drones() == ['d1']
    data = monitor.to_dict()
    assert data['d1']['status'] == 'OK'
    assert data['d2']['status'] == 'CRITICAL'

def test_passport_errors_and_clear():
    monitor = FleetHealthMonitor()
    p = monitor.update_drone('d3', error='motor_overheat')
    assert p.status == 'CRITICAL'
    assert 'motor_overheat' in p.errors
    monitor.update_drone('d3', clear_errors=True)
    assert p.errors == []
    assert p.status == 'OK'