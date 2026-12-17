from fastapi import FastAPI
from fastapi.testclient import TestClient

from kardon.api.server import app
from kardon.api.swarm_api import router

research_app = FastAPI()
research_app.include_router(router)
client = TestClient(research_app)


def test_product_excludes_research_routes():
    assert not any(path.startswith("/api/swarm") for path in app.openapi()["paths"])


def test_swarm_state_step_and_reset():
    reset = client.post('/api/swarm/reset', json={'n_drones': 4})
    assert reset.status_code == 200
    data = reset.json()
    assert data['metrics']['total_drones'] == 4
    assert data['metrics']['tick'] == 0
    assert len(data['drones']) == 4

    stepped = client.post('/api/swarm/step', json={'steps': 3})
    assert stepped.status_code == 200
    assert stepped.json()['metrics']['tick'] == 3

    state = client.get('/api/swarm/state')
    assert state.status_code == 200
    assert state.json()['metrics']['tick'] == 3

    bad_zone = client.post('/api/swarm/reset', json={'zone': [[57.1, 83.6], [57.2, 83.7]]})
    assert bad_zone.status_code == 400


def test_swarm_incidents_and_audit_tamper():
    data = client.post('/api/swarm/reset', json={'n_drones': 4}).json()
    drones = [d['drone_id'] for d in data['drones']]
    client.post('/api/swarm/step', json={'steps': 1})

    fail = client.post('/api/swarm/incidents/failure', json={'drone_id': drones[0]})
    assert fail.status_code == 200
    statuses = {d['drone_id']: d['status'] for d in fail.json()['drones']}
    assert statuses[drones[0]] == 'failed'

    spoof = client.post('/api/swarm/incidents/spoof', json={'drone_id': drones[1]})
    assert spoof.status_code == 200
    statuses = {d['drone_id']: d['status'] for d in spoof.json()['drones']}
    assert statuses[drones[1]] == 'compromised'

    geo = client.post('/api/swarm/incidents/geofence', json={'drone_id': drones[2]})
    assert geo.status_code == 200
    assert geo.json()['command_accepted'] is False
    assert geo.json()['metrics']['audit_valid'] is True

    tamper = client.post('/api/swarm/incidents/tamper')
    assert tamper.status_code == 200
    assert tamper.json()['tampered'] is True
    assert tamper.json()['metrics']['audit_valid'] is False

    missing = client.post('/api/swarm/incidents/failure', json={'drone_id': 'UNKNOWN-99'})
    assert missing.status_code == 404


def test_swarm_presets_mavlink_and_report():
    preset = client.post('/api/swarm/preset', json={'preset': 'attack'})
    assert preset.status_code == 200
    assert preset.json()['metrics']['incidents'] >= 2

    mav1 = client.get('/api/swarm/mavlink')
    mav2 = client.get('/api/swarm/mavlink')
    assert mav1.status_code == 200
    assert mav2.status_code == 200
    assert len(mav1.json()['packets']) > 0
    assert mav1.json()['packets'] == mav2.json()['packets']

    report = client.get('/api/swarm/report')
    assert report.status_code == 200
    assert 'application/json' in report.headers['content-type']
    payload = report.json()
    assert 'metrics' in payload
    assert 'drones' in payload
    assert 'audit_log' in payload