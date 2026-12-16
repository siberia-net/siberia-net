from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kardon.api.server import app

client = TestClient(app)


def test_field_overview_is_synthetic_and_complete() -> None:
    response = client.get('/api/agro/field')
    assert response.status_code == 200
    data = response.json()
    field = data['field']
    assert field['synthetic'] is True
    assert len(field['sectors']) == 100
    assert field['candidates'] > 0
    assert len(field['fleet']) >= 5
    assert {row['name'] for row in data['comparison']} == {
        'input', 'cv', 'ml', 'aco'
    }


def test_plan_requires_approval_before_export() -> None:
    response = client.post('/api/agro/plan', json={'budget_l': 40, 'wind_ms': 5})
    assert response.status_code == 200
    plan = response.json()['plan']
    assert plan['state'] == 'DRAFT'
    assert plan['treat_count'] >= 0
    assert plan['liters'] <= 40 + 1e-6

    blocked = client.get(
        f"/api/agro/plans/{plan['plan_id']}/export?format=csv"
    )
    assert blocked.status_code == 409
    assert client.get(
        f"/api/agro/plans/{plan['plan_id']}/exchange?format=xml"
    ).status_code == 409

    approved = client.post(
        f"/api/agro/plans/{plan['plan_id']}/approve",
        json={'operator': 'агроном'},
    )
    assert approved.status_code == 200
    assert approved.json()['plan']['state'] == 'APPROVED'
    assert approved.json()['plan']['approved_by'] == 'агроном'

    exported = client.get(
        f"/api/agro/plans/{plan['plan_id']}/export?format=csv"
    )
    assert exported.status_code == 200
    assert plan['plan_id'] in exported.text

    stored = client.get('/api/agro/plans?limit=100').json()['items']
    assert any(item['plan_id'] == plan['plan_id'] for item in stored)

    report = client.get(f"/api/agro/plans/{plan['plan_id']}/report.pdf")
    assert report.status_code in (200, 503)
    if report.status_code == 200:
        assert report.content.startswith(b'%PDF')
        assert len(report.content) > 1000
        from io import BytesIO

        from pypdf import PdfReader

        text = ''.join(
            page.extract_text() or ''
            for page in PdfReader(BytesIO(report.content)).pages
        )
        assert 'Задание на обработку' in text
        assert plan['plan_id'] in text

    preview = client.get(f"/api/agro/plans/{plan['plan_id']}/exchange/preview")
    assert preview.status_code == 200
    payload = preview.json()
    assert payload['valid'] is True
    assert payload['rows'] == plan['treat_count']
    assert payload['schema_version'] == '1.0'

    first = client.get(f"/api/agro/plans/{plan['plan_id']}/exchange?format=xml")
    assert first.status_code == 200
    assert b'AgroExchange' in first.content
    assert first.headers['x-kardon-duplicate'] in {'0', '1'}
    exchange_id = first.headers['x-kardon-exchange-id']
    second = client.get(f"/api/agro/plans/{plan['plan_id']}/exchange?format=xml")
    assert second.headers['x-kardon-duplicate'] == '1'
    assert second.headers['x-kardon-exchange-id'] == exchange_id

    journal = client.get('/api/agro/exchanges?limit=50').json()['items']
    assert any(item['id'] == exchange_id for item in journal)

    one_c = client.get(f"/api/agro/plans/{plan['plan_id']}/1c/preview")
    assert one_c.status_code == 200
    assert one_c.json()['payload']['rows']
    dry = client.post(
        f"/api/agro/plans/{plan['plan_id']}/1c/send", json={'dry_run': True}
    )
    assert dry.status_code == 200
    assert dry.json()['dry_run'] is True
    assert client.post(
        f"/api/agro/plans/{plan['plan_id']}/1c/send",
        json={'dry_run': False, 'confirm': False},
    ).status_code == 422
    real = client.post(
        f"/api/agro/plans/{plan['plan_id']}/1c/send",
        json={'dry_run': False, 'confirm': True},
    )
    assert real.status_code in (409, 200)


def test_wind_limit_changes_skips() -> None:
    calm = client.post('/api/agro/plan', json={'wind_ms': 0}).json()
    storm = client.post('/api/agro/plan', json={'wind_ms': 10}).json()
    calm_wind = sum(
        1 for reason in calm['plan']['skipped'].values() if reason == 'wind'
    )
    storm_wind = sum(
        1 for reason in storm['plan']['skipped'].values() if reason == 'wind'
    )
    assert storm_wind > calm_wind


def test_equipment_api() -> None:
    items = client.get('/api/agro/equipment').json()['items']
    assert items
    created = client.post(
        '/api/agro/equipment',
        json={'name': 'Тестовый насос', 'kind': 'насос', 'year': 2022, 'hours': 10},
    )
    assert created.status_code == 200
    assert created.json()['equipment']['name'] == 'Тестовый насос'

    measured = client.post(
        f"/api/agro/equipment/{items[0]['equipment_id']}/measurements",
        json={'metric': 'temperature', 'value': 70},
    )
    assert measured.status_code == 200
    history = client.get(
        f"/api/agro/equipment/{items[0]['equipment_id']}/measurements"
    ).json()['items']
    assert history
    payload = client.get('/api/agro/equipment').json()
    assert 'anomalies' in payload
    assert 'service_due' in payload
    assert 'service_days_left' in payload['items'][0]


def test_model_registry_api() -> None:
    data = client.get('/api/agro/models').json()
    assert 'active' in data
    assert isinstance(data['items'], list)
    if data['items']:
        target = data['items'][0]['id']
        selected = client.post('/api/agro/models/select', json={'model': target})
        assert selected.status_code == 200
        assert selected.json()['active'] == target
    assert client.post('/api/agro/models/select', json={'model': 'missing'}).status_code == 404


def test_plan_detail_and_404() -> None:
    created = client.post('/api/agro/plan', json={'budget_l': 40, 'wind_ms': 5}).json()['plan']
    fetched = client.get(f"/api/agro/plans/{created['plan_id']}")
    assert fetched.status_code == 200
    assert fetched.json()['plan']['plan_id'] == created['plan_id']
    assert client.get('/api/agro/plans/plan-missing').status_code == 404


def test_agro_economics() -> None:
    field = client.post('/api/agro/fields', json={'name': 'Тест затрат', 'area_ha': 10})
    assert field.status_code == 200
    equipment_id = client.get('/api/agro/equipment').json()['items'][0]['equipment_id']
    client.post(
        f'/api/agro/equipment/{equipment_id}/service',
        json={'kind': 'inspection', 'description': 'Осмотр', 'hours': 1, 'cost': 500},
    )
    payload = client.get('/api/agro/economics').json()
    assert payload['equipment_count'] >= 1
    assert payload['service_records'] >= 1
    assert payload['service_cost_total'] > 0
    assert payload['area_ha'] >= 10
    assert payload['service_cost_per_ha'] == round(payload['service_cost_total'] / payload['area_ha'], 2)


def test_agro_summary_pdf() -> None:
    response = client.get('/api/agro/summary.pdf')
    assert response.status_code == 200
    assert response.content.startswith(b'%PDF')
    assert len(response.content) > 2000


def test_service_api() -> None:
    equipment = client.get('/api/agro/equipment').json()['items']
    equipment_id = equipment[0]['equipment_id']
    created = client.post(
        f'/api/agro/equipment/{equipment_id}/service',
        json={'kind': 'maintenance', 'description': 'ТО', 'hours': 1, 'cost': 100},
    )
    assert created.status_code == 200
    assert created.json()['service_id']
    history = client.get(f'/api/agro/equipment/{equipment_id}/service').json()['items']
    assert history
    assert any(item['description'] == 'ТО' for item in history)
    report = client.get(f'/api/agro/equipment/{equipment_id}/service.pdf')
    assert report.status_code == 200
    assert report.content.startswith(b'%PDF')
    assert client.get('/api/agro/equipment/missing/service').status_code == 404
    assert client.get('/api/agro/equipment/missing/service.pdf').status_code == 404


def test_role_gate() -> None:
    assert client.get('/api/agro/role').json()['role'] in {'viewer', 'operator', 'expert'}
    client.post('/api/agro/role', json={'role': 'viewer'})
    plan = client.post('/api/agro/plan', json={}).json()['plan']
    blocked = client.post(
        f"/api/agro/plans/{plan['plan_id']}/approve", json={'operator': 'агроном'}
    )
    assert blocked.status_code == 403
    client.post('/api/agro/role', json={'role': 'operator'})
    allowed = client.post(
        f"/api/agro/plans/{plan['plan_id']}/approve", json={'operator': 'агроном'}
    )
    assert allowed.status_code == 200


def _jpeg(color: tuple[int, int, int] = (80, 120, 60)) -> bytes:
    buffer = BytesIO()
    Image.new('RGB', (224, 224), color).save(buffer, 'JPEG')
    return buffer.getvalue()


def test_batch_and_review_flow() -> None:
    if not client.get('/api/agro/model').json()['available']:
        pytest.skip('model artifact is not installed')
    files = [
        ('files', ('a.jpg', _jpeg(), 'image/jpeg')),
        ('files', ('b.jpg', _jpeg((120, 60, 40)), 'image/jpeg')),
    ]
    response = client.post(
        '/api/agro/diagnose/batch', files=files, data={'source': 'test'}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload['total'] == 2
    assert payload['errors'] == 0
    observation_id = payload['items'][0]['observation_id']

    reviewed = client.post(
        f'/api/agro/observations/{observation_id}/review',
        json={'decision': 'confirm', 'reviewer': 'tester'},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()['observation']['review_status'] == 'confirmed'

    exported = client.get('/api/agro/training/export?format=jsonl')
    assert exported.status_code == 200
    assert 'confirmed' in exported.text
    assert client.post(
        '/api/agro/observations/missing/review', json={'decision': 'confirm'}
    ).status_code == 404


def test_ask_api() -> None:
    response = client.get('/api/agro/ask?q=Apple&limit=5')
    assert response.status_code == 200
    payload = response.json()
    assert payload['answer']
    assert isinstance(payload['references'], list)
    empty = client.get('/api/agro/ask?q=zzzzz&limit=5').json()
    assert 'нет подходящих' in empty['answer']
    assert client.get('/api/agro/ask?q=A').status_code == 422


def test_search_api() -> None:
    response = client.get('/api/agro/search?q=Apple&limit=5')
    assert response.status_code == 200
    assert isinstance(response.json()['items'], list)
    assert client.get('/api/agro/search?q=A').status_code == 422


def test_field_api_creates_and_lists() -> None:
    created = client.post(
        '/api/agro/fields',
        json={'name': 'Тест поле', 'crop': 'пшеница', 'season': '2026', 'area_ha': 42.5},
    )
    assert created.status_code == 200
    field_id = created.json()['field']['field_id']
    items = client.get('/api/agro/fields').json()['items']
    assert any(item['field_id'] == field_id for item in items)
    card = client.get(f'/api/agro/fields/{field_id}')
    assert card.status_code == 200
    assert card.json()['field']['name'] == 'Тест поле'
    assert client.get('/api/agro/fields/missing').status_code == 404

    report = client.get(f'/api/agro/fields/{field_id}/report.pdf')
    assert report.status_code in (200, 503)
    if report.status_code == 200:
        assert report.content.startswith(b'%PDF')
        assert len(report.content) > 1000


def test_unknown_plan_and_bad_operator() -> None:
    assert client.post(
        '/api/agro/plans/plan-9999/approve', json={'operator': 'агроном'}
    ).status_code == 404
    plan = client.post('/api/agro/plan', json={}).json()['plan']
    assert client.post(
        f"/api/agro/plans/{plan['plan_id']}/approve", json={'operator': 'x'}
    ).status_code == 422
