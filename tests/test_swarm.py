from kardon.core.schemas import DroneState
from research.swarm.drone import Drone
from research.swarm.engine import SwarmEngine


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


def test_smart_rth_keeps_flying_when_close_to_base():
    drone = Drone('UNIT-01', 0.0, 0.0, speed=0.01)
    drone.x = 0.04
    drone.battery = 20.0
    drone.route = [(0.05, 0.0)]

    state = drone.move(1)
    assert state.battery == 18.5
    assert state.status == 'active'


def test_smart_rth_returns_to_base_and_recharges():
    drone = Drone('UNIT-01', 0.0, 0.0, speed=0.01)
    drone.x = 0.06
    drone.battery = 15.0
    drone.route = [(0.07, 0.0)]

    state = drone.move(1)
    assert state.battery == 13.5
    assert state.status == 'charging'

    min_battery = state.battery
    for tick in range(2, 20):
        state = drone.move(tick)
        min_battery = min(min_battery, state.battery)

    assert min_battery > 0.0
    assert state.x == 0.0 and state.y == 0.0
    assert state.battery == 100.0
    assert state.status == 'active'

def test_rebalance_transfers_route_on_drone_failure():
    zone = [(0.00, 0.00), (0.04, 0.00), (0.04, 0.06), (0.00, 0.06)]
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=4)
    total = engine.start_mission(zone, step=0.01)

    engine.set_status('UNIT-01', 'failed')

    assert engine.drones[0].status == 'failed'
    assert engine.drones[0].route == []
    active = [d for d in engine.drones if d.status == 'active']
    assert len(active) == 3
    assert sum(len(d.route) for d in active) == total


def test_pending_waypoints_saved_and_reassigned_after_recharge():
    engine = SwarmEngine(base_x=0.0, base_y=0.0, n_drones=1, speed=0.01)
    drone = engine.drones[0]
    drone.x = 0.04
    drone.battery = 10.5
    drone.route = [(0.05, 0.0), (0.06, 0.0), (0.07, 0.0)]

    state = engine.step()[0]
    assert state.status == 'charging'
    assert drone.route == []
    assert len(engine.pending_waypoints) == 2

    for _ in range(15):
        state = engine.step()[0]
        if state.status == 'active':
            break

    assert state.status == 'active'
    assert engine.pending_waypoints == []
    assert len(drone.route) == 2