from app.schemas import DroneState
from swarm.engine import SwarmEngine


def test_engine_uses_universal_defaults():
    engine = SwarmEngine(n_drones=3)

    assert [d.drone_id for d in engine.drones] == ['UNIT-01', 'UNIT-02', 'UNIT-03']
    assert engine.drones[0].x == 0.0
    assert engine.drones[0].y == 0.0


def test_mission_assigns_routes_for_any_region():
    zone = [(10.00, 20.00), (10.04, 20.00), (10.04, 20.06), (10.00, 20.06)]
    engine = SwarmEngine(base_x=10.00, base_y=20.00, n_drones=5, prefix='FLEET')
    total = engine.start_mission(zone, step=0.01)

    assert total > 0
    assert [d.drone_id for d in engine.drones] == ['FLEET-01', 'FLEET-02', 'FLEET-03', 'FLEET-04', 'FLEET-05']
    assert all(len(d.route) > 0 for d in engine.drones)


def test_step_moves_drones_and_drains_battery():
    zone = [(0.00, 0.00), (0.04, 0.00), (0.04, 0.06), (0.00, 0.06)]
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=5)
    engine.start_mission(zone, step=0.01)

    states = engine.step()
    assert len(states) == 5
    assert all(isinstance(s, DroneState) for s in states)
    assert all(s.tick == 1 and s.battery < 100.0 for s in states)


def test_drone_switches_to_charging_on_low_battery():
    engine = SwarmEngine(n_drones=1)
    engine.drones[0].battery = 21.0
    engine.drones[0].route = [(0.10, 0.10)]

    state = engine.step()[0]
    assert state.battery == 19.5
    assert state.status == 'charging'