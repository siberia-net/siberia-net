"""ONNX inference for the plant-disease classifier.

The model artifact is produced by ``ml/training/plant_classifier.py``. This
module only reads it; it never trains and never touches flight systems.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .risk import ModelUnavailable

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
LOW_CONFIDENCE = 0.55


@dataclass(frozen=True)
class AgroDiagnosis:
    crop: str
    disease: str
    confidence: float
    alternatives: tuple[tuple[str, float], ...]
    needs_review: bool
    model: str

    def as_dict(self) -> dict[str, object]:
        return {
            'crop': self.crop,
            'disease': self.disease,
            'confidence': round(self.confidence, 4),
            'alternatives': [
                {'label': label, 'confidence': round(value, 4)}
                for label, value in self.alternatives
            ],
            'needs_review': self.needs_review,
            'model': self.model,
        }


CROP_PREFIXES = (
    'bell pepper', 'squash', 'strawberry', 'raspberry', 'blueberry', 'sugarcane',
    'apple', 'banana', 'cherry', 'corn', 'cucumber', 'grape', 'mango', 'melon',
    'orange', 'peach', 'pepper', 'potato', 'rice', 'soybean', 'tomato', 'wheat',
)


def split_label(label: str) -> tuple[str, str]:
    """Turn ``Apple___Apple_scab`` into crop and readable disease.

    PlantDoc labels have no ``___`` separator ("Corn rust leaf"), so the crop is
    taken from a known prefix and the rest becomes the disease.
    """

    crop, sep, disease = label.partition('___')
    if sep:
        crop = crop.replace('_', ' ').strip() or label
        disease = disease.replace('_', ' ').strip() or 'не указано'
        return crop, disease

    text = label.replace('_', ' ').strip()
    lowered = text.lower()
    for prefix in sorted(CROP_PREFIXES, key=len, reverse=True):
        if lowered.startswith(f'{prefix} '):
            return text[: len(prefix)], text[len(prefix) + 1:].strip() or 'не указано'
    return '', text


def preprocess(image: Image.Image, size: int = 224) -> np.ndarray:
    # Match training: Resize(size + 32) followed by CenterCrop(size).
    padded = image.convert('RGB').resize(
        (size + 32, size + 32), Image.Resampling.BILINEAR
    )
    offset = 16
    cropped = padded.crop((offset, offset, offset + size, offset + size))
    array = np.asarray(cropped, dtype=np.float32) / 255.0
    array = (array - MEAN) / STD
    return array.transpose(2, 0, 1)[None]


class AgroVisionModel:
    """Lazy ONNX session with a versioned class list."""

    def __init__(self, model_path: str | Path, classes_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path)
        self.classes_path = (
            Path(classes_path) if classes_path else self.model_path.with_name('classes.json')
        )
        self._session: Any = None
        self._classes: list[str] | None = None

    @property
    def model_name(self) -> str:
        return self.model_path.parent.name or self.model_path.stem

    @property
    def classes(self) -> list[str]:
        _session, classes = self._load()
        return classes

    def _load(self) -> tuple[Any, list[str]]:
        if self._session is not None and self._classes is not None:
            return self._session, self._classes
        if not self.model_path.exists():
            raise ModelUnavailable(f'нет ONNX-модели: {self.model_path}')
        if not self.classes_path.exists():
            raise ModelUnavailable(f'нет списка классов: {self.classes_path}')
        try:
            import onnxruntime as ort
        except ImportError as error:
            raise ModelUnavailable('onnxruntime не установлен') from error
        self._session = ort.InferenceSession(
            str(self.model_path), providers=['CPUExecutionProvider']
        )
        self._classes = json.loads(self.classes_path.read_text(encoding='utf-8'))
        return self._session, self._classes

    def probabilities(self, image: Image.Image) -> np.ndarray:
        session, _classes = self._load()
        tensor = preprocess(image)
        logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
        shifted = logits - logits.max()
        return np.exp(shifted) / np.exp(shifted).sum()

    def predict(self, image: Image.Image, top_k: int = 3) -> AgroDiagnosis:
        _session, classes = self._load()
        probabilities = self.probabilities(image)
        order = np.argsort(probabilities)[::-1][:top_k]
        ranked = [(classes[index], float(probabilities[index])) for index in order]
        crop, disease = split_label(ranked[0][0])
        confidence = ranked[0][1]
        alternatives: list[tuple[str, float]] = []
        for label, value in ranked[1:]:
            alt_crop, alt_disease = split_label(label)
            alternatives.append(
                (f'{alt_crop} · {alt_disease}' if alt_crop else alt_disease, value)
            )
        return AgroDiagnosis(
            crop=crop,
            disease=disease,
            confidence=confidence,
            alternatives=tuple(alternatives),
            needs_review=confidence < LOW_CONFIDENCE,
            model=self.model_name,
        )


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description='Classify a plant leaf image')
    parser.add_argument('image', type=Path)
    parser.add_argument(
        '--model',
        type=Path,
        default=Path('models/agro/plantvillage-mobilenetv3/model.onnx'),
    )
    args = parser.parse_args(argv)
    model = AgroVisionModel(args.model)
    with Image.open(args.image) as image:
        result = model.predict(image)
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
