from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.agro.risk import ModelUnavailable
from app.agro.vision import AgroVisionModel, preprocess, split_label
from web.server import app

client = TestClient(app)


def test_split_label() -> None:
    assert split_label('Apple___Apple_scab') == ('Apple', 'Apple scab')
    assert split_label('Tomato___healthy') == ('Tomato', 'healthy')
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
