from app.schemas import DroneState
from swarm.engine import SwarmEngine


def test_mission_assigns_routes_to_all_drones():
    zone = [(56.47, 84.94), (56.51, 84.94), (56.51, 85.00), (56.47, 85.00)]
    engine = SwarmEngine()
    total = engine.start_mission(zone, step=0.01)

    assert total > 0
    assert [d.drone_id for d in engine.drones] == ['SIB-01', 'SIB-02', 'SIB-03', 'SIB-04', 'SIB-05']
    assert all(len(d.route) > 0 for d in engine.drones)


def test_step_moves_drones_and_drains_battery():
    zone = [(56.47, 84.94), (56.51, 84.94), (56.51, 85.00), (56.47, 85.00)]
    engine = SwarmEngine()
    engine.start_mission(zone, step=0.01)

    states = engine.step()
    assert len(states) == 5
    assert all(isinstance(s, DroneState) for s in states)
    assert all(s.tick == 1 and s.battery < 100.0 for s in states)


def test_drone_switches_to_charging_on_low_battery():
    engine = SwarmEngine(n_drones=1)
    engine.drones[0].battery = 21.0
    engine.drones[0].route = [(56.60, 85.10)]

    state = engine.step()[0]
    assert state.battery == 19.5
    assert state.status == 'charging'