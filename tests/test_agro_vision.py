from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kardon.agro.risk import ModelUnavailable
from kardon.agro.store import (
    ensure_demo_field,
    equipment_anomalies,
    get_equipment,
    get_field,
    get_plan,
    list_fields,
    list_observations,
    list_service,
    save_equipment,
    save_field,
    save_measurement,
    save_observation,
    save_plan,
    save_service,
    search_observations,
)
from kardon.agro.vision import AgroVisionModel, preprocess, split_label
from kardon.api.server import app

client = TestClient(app)


def test_split_label() -> None:
    assert split_label('Apple___Apple_scab') == ('Apple', 'Apple scab')
    assert split_label('Tomato___healthy') == ('Tomato', 'healthy')
    assert split_label('Corn rust leaf') == ('Corn', 'rust leaf')
    assert split_label('Bell pepper leaf') == ('Bell pepper', 'leaf')
    assert split_label('Unknown thing') == ('', 'Unknown thing')
    assert split_label('Corn___Northern_Leaf_Blight') == (
        'Corn',
        'Northern Leaf Blight',
    )


def test_preprocess_shape_and_scale() -> None:
    image = Image.new('RGB', (300, 200), (128, 128, 128))
    tensor = preprocess(image, 224)
    assert tensor.shape == (1, 3, 224, 224)
    assert tensor.dtype.name == 'float32'
    assert abs(float(tensor.mean())) < 1.0


def test_missing_model_is_reported(tmp_path: Path) -> None:
    model = AgroVisionModel(tmp_path / 'missing.onnx')
    with pytest.raises(ModelUnavailable):
        model.predict(Image.new('RGB', (224, 224)))


def test_model_endpoint_is_honest() -> None:
    response = client.get('/api/agro/model')
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data['available'], bool)
    if data['available']:
        assert data['metrics']['test_macro_f1'] is not None
    else:
        assert data['metrics'] is None


def test_diagnose_rejects_non_image() -> None:
    response = client.post(
        '/api/agro/diagnose',
        files={'file': ('note.txt', b'hello', 'text/plain')},
    )
    assert response.status_code == 415


def test_observation_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    observation_id = save_observation(
        sector_id='F001',
        field_id='field-1',
        crop='Apple',
        disease='Apple scab',
        confidence=0.91,
        needs_review=False,
        model='test-model',
        source='upload',
        image_sha256='a' * 64,
        payload={'crop': 'Apple'},
        db_path=db,
    )
    rows = list_observations(5, field_id='field-1', db_path=db)
    assert rows[0]['id'] == observation_id
    assert rows[0]['crop'] == 'Apple'
    assert rows[0]['sector_id'] == 'F001'
    assert rows[0]['field_id'] == 'field-1'
    assert rows[0]['needs_review'] is False
    assert list_observations(5, field_id='other', db_path=db) == []


def test_field_store_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    field_id = save_field(
        name='Поле 1',
        crop='пшеница',
        season='2026',
        area_ha=120.5,
        soil='чернозём',
        db_path=db,
    )
    field = get_field(field_id, db_path=db)
    assert field is not None
    assert field['name'] == 'Поле 1'
    assert field['area_ha'] == 120.5
    assert [item['field_id'] for item in list_fields(db_path=db)] == [field_id]
    demo = ensure_demo_field(db_path=db)
    assert demo['field_id'] == field_id


def test_search_observations(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    save_observation(
        sector_id='F001', crop='Apple', disease='Apple scab', confidence=0.9,
        needs_review=False, model='m', source='upload', image_sha256='b' * 64,
        payload={}, db_path=db,
    )
    save_observation(
        sector_id='F002', crop='Tomato', disease='healthy', confidence=0.8,
        needs_review=False, model='m', source='upload', image_sha256='c' * 64,
        payload={}, db_path=db,
    )
    assert [row['crop'] for row in search_observations('Apple', db_path=db)] == ['Apple']
    assert [row['crop'] for row in search_observations('scab', db_path=db)] == ['Apple']
    assert search_observations('unknown', db_path=db) == []


def test_equipment_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    equipment_id = save_equipment(
        name='Насос', kind='насос', serial='P-1', year=2021, hours=120, db_path=db
    )
    item = get_equipment(equipment_id, db_path=db)
    assert item is not None
    assert item['name'] == 'Насос'
    assert item['hours'] == 120


def test_equipment_anomaly(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    save_equipment(equipment_id='eq-x', name='X', kind='насос', db_path=db)
    series = [10.0, 10.5, 9.5, 10.2, 9.8, 30.0]
    for index, value in enumerate(series):
        save_measurement(
            equipment_id='eq-x',
            metric='temperature',
            value=value,
            recorded_at=f'2026-01-{index + 1:02d}',
            db_path=db,
        )
    findings = equipment_anomalies(db_path=db)
    assert any(item['equipment_id'] == 'eq-x' and item['is_anomaly'] for item in findings)


def test_service_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    save_equipment(equipment_id='eq-s', name='S', kind='насос', db_path=db)
    service_id = save_service(
        equipment_id='eq-s',
        kind='maintenance',
        description='Замена фильтра',
        hours=2,
        cost=1500,
        performed_at='2026-12-14',
        db_path=db,
    )
    items = list_service('eq-s', db_path=db)
    assert items[0]['id'] == service_id
    assert items[0]['description'] == 'Замена фильтра'


def test_plan_store_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / 'kardon.db'
    payload = {
        'plan_id': 'plan-0001',
        'state': 'APPROVED',
        'approved_by': 'агроном',
        'seed': 7,
        'tasks': [],
        'skipped': {},
        'drained_l': {},
        'pheromone': {},
    }
    save_plan('plan-0001', 'APPROVED', 'агроном', payload, db_path=db)
    stored = get_plan('plan-0001', db_path=db)
    assert stored is not None
    assert stored['state'] == 'APPROVED'
    assert stored['approved_by'] == 'агроном'
    save_plan('plan-0001', 'REJECTED', 'агроном', payload, db_path=db)
    assert get_plan('plan-0001', db_path=db)['state'] == 'REJECTED'
    assert get_plan('missing', db_path=db) is None
