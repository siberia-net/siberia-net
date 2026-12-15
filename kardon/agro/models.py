"""Registry of agro vision models available on this machine."""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS_ROOT = ROOT / 'models' / 'agro'
DEFAULT_MODEL = 'plantvillage-mobilenetv3'
FIELD_MODEL = 'plantdoc-efficientnet-b0-clean'
LEGACY_FIELD_MODELS = {'plantdoc-mobilenetv3', 'plantdoc-mobilenetv3-v2', 'plantdoc-mobilenetv3-clean'}
STATE_SCHEMA = 3


def state_file() -> Path:
    data_dir = Path(os.environ.get('KARDON_DATA_DIR') or ROOT / 'data')
    return data_dir / 'agro' / 'active_model.json'


def _summary(directory: Path) -> dict[str, object] | None:
    model = directory / 'model.onnx'
    classes = directory / 'classes.json'
    if not model.exists() or not classes.exists():
        return None
    metrics: dict[str, object] = {}
    metrics_path = directory / 'metrics.json'
    if metrics_path.exists():
        raw = json.loads(metrics_path.read_text(encoding='utf-8'))
        metrics = {
            'dataset': raw.get('dataset'),
            'license': raw.get('license'),
            'architecture': raw.get('architecture'),
            'classes': len(raw.get('classes', [])),
            'test_accuracy': raw.get('test_accuracy'),
            'test_macro_f1': raw.get('test_macro_f1'),
            'train_images': raw.get('train_images'),
            'test_images': raw.get('test_images'),
        }
    calibration: dict[str, object] | None = None
    calibration_path = directory / 'calibration.json'
    if calibration_path.exists():
        try:
            raw_cal = json.loads(calibration_path.read_text(encoding='utf-8'))
            calibration = {
                'method': raw_cal.get('method'),
                'temperature': raw_cal.get('temperature'),
                'test': raw_cal.get('test'),
            }
        except (OSError, ValueError):
            calibration = None
    return {
        'id': directory.name,
        'path': str(directory),
        'size_mb': round(model.stat().st_size / 1048576, 2),
        'classes': len(json.loads(classes.read_text(encoding='utf-8'))),
        'metrics': metrics or None,
        'calibration': calibration,
    }


def available_models() -> list[dict[str, object]]:
    if not MODELS_ROOT.exists():
        return []
    items: list[dict[str, object]] = []
    for directory in sorted(MODELS_ROOT.iterdir()):
        if not directory.is_dir():
            continue
        summary = _summary(directory)
        if summary is not None:
            items.append(summary)
    return items


def active_model_id() -> str:
    ids = [str(item['id']) for item in available_models()]
    if not ids:
        return DEFAULT_MODEL
    try:
        state = json.loads(state_file().read_text(encoding='utf-8'))
        selected = str(state.get('model', ''))
        schema = int(state.get('schema') or 1)
    except (OSError, ValueError, TypeError):
        selected = ''
        schema = 1
    if selected in LEGACY_FIELD_MODELS and schema < STATE_SCHEMA and FIELD_MODEL in ids:
        # rc.2 profiles stored the legacy model without a state schema; after
        # upgrading to the clean-protocol model, migrate once to the new default.
        return FIELD_MODEL
    if selected in ids:
        return selected
    for preferred in (FIELD_MODEL, DEFAULT_MODEL):
        if preferred in ids:
            return preferred
    return ids[0]


def model_dir(model_id: str | None = None) -> Path:
    return MODELS_ROOT / (model_id or active_model_id())


def select_model(model_id: str) -> str:
    ids = {str(item['id']) for item in available_models()}
    if model_id not in ids:
        raise ValueError(f'модель недоступна: {model_id}')
    state = state_file()
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(
        json.dumps({'model': model_id, 'schema': STATE_SCHEMA}, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    return model_id
