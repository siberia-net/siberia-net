"""Registry of agro vision models available on this machine."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS_ROOT = ROOT / 'models' / 'agro'
STATE_FILE = ROOT / 'data' / 'agro' / 'active_model.json'
DEFAULT_MODEL = 'plantvillage-mobilenetv3'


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
    return {
        'id': directory.name,
        'path': str(directory),
        'size_mb': round(model.stat().st_size / 1048576, 2),
        'classes': len(json.loads(classes.read_text(encoding='utf-8'))),
        'metrics': metrics or None,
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
        state = json.loads(STATE_FILE.read_text(encoding='utf-8'))
        selected = str(state.get('model', ''))
    except (OSError, json.JSONDecodeError):
        selected = ''
    if selected in ids:
        return selected
    return DEFAULT_MODEL if DEFAULT_MODEL in ids else ids[0]


def model_dir(model_id: str | None = None) -> Path:
    return MODELS_ROOT / (model_id or active_model_id())


def select_model(model_id: str) -> str:
    ids = {str(item['id']) for item in available_models()}
    if model_id not in ids:
        raise ValueError(f'модель недоступна: {model_id}')
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps({'model': model_id}, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    return model_id
