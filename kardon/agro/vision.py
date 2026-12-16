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

from kardon.core.calibration import guidance as confidence_guidance
from kardon.core.calibration import softmax

from .labels_ru import localize_label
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
    raw_confidence: float | None = None
    calibration: dict[str, Any] | None = None
    guidance: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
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
        if self.raw_confidence is not None:
            payload['raw_confidence'] = round(self.raw_confidence, 4)
        if self.calibration is not None:
            payload['calibration'] = self.calibration
        if self.guidance is not None:
            payload['guidance'] = self.guidance
        return payload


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
    # Match torchvision transforms used in training exactly:
    # Resize(size + 32) keeps the aspect ratio (shorter side), then CenterCrop(size).
    rgb = image.convert('RGB')
    width, height = rgb.size
    short = size + 32
    if width <= height:
        new_w, new_h = short, int(short * height / max(1, width))
    else:
        new_h, new_w = short, int(short * width / max(1, height))
    resized = rgb.resize((max(new_w, short), max(new_h, short)), Image.Resampling.BILINEAR)
    rw, rh = resized.size
    offset_x = int(round((rw - size) / 2.0))
    offset_y = int(round((rh - size) / 2.0))
    cropped = resized.crop((offset_x, offset_y, offset_x + size, offset_y + size))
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
        self._calibration: dict[str, Any] | None = None
        self._calibration_file = self.model_path.with_name('calibration.json')
        self._gpu_model: Any = None
        self._gpu_device: Any = None
        self._gpu_checked = False
        self.last_batch_runtime = 'onnx-cpu'

    @property
    def model_name(self) -> str:
        return self.model_path.parent.name or self.model_path.stem

    @property
    def classes(self) -> list[str]:
        _session, classes = self._load()
        return classes

    def _load_calibration(self) -> dict[str, Any] | None:
        if self._calibration is not None:
            return self._calibration
        if not self._calibration_file.exists():
            return None
        try:
            raw = json.loads(self._calibration_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        temperature = raw.get('temperature')
        if not isinstance(temperature, (int, float)) or not 0.2 <= float(temperature) <= 5.0:
            return None
        self._calibration = {**raw, 'temperature': float(temperature)}
        return self._calibration

    @property
    def temperature(self) -> float:
        calibration = self._load_calibration() or {}
        return float(calibration.get('temperature', 1.0))

    @property
    def calibration(self) -> dict[str, Any] | None:
        return self._load_calibration()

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
        from kardon.vision.runtime import onnx_providers

        self._session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self._classes = json.loads(self.classes_path.read_text(encoding='utf-8'))
        return self._session, self._classes

    def probabilities(self, image: Image.Image, *, calibrated: bool = True) -> np.ndarray:
        session, _classes = self._load()
        tensor = preprocess(image)
        logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
        temperature = self.temperature if calibrated else 1.0
        return softmax(np.asarray([logits], dtype=np.float64), temperature)[0]

    def _diagnosis(self, classes: list[str], raw_probabilities: np.ndarray, top_k: int = 3) -> AgroDiagnosis:
        calibration = self._load_calibration()
        probabilities = (
            softmax(np.log(np.clip(raw_probabilities, 1e-12, 1.0))[None, :], self.temperature)[0]
            if calibration
            else raw_probabilities
        )
        order = np.argsort(probabilities)[::-1][:top_k]
        ranked = [(classes[index], float(probabilities[index])) for index in order]
        crop, disease = localize_label(ranked[0][0], split_label)
        confidence = ranked[0][1]
        raw_confidence = float(raw_probabilities.max())
        alternatives: list[tuple[str, float]] = []
        for label, value in ranked[1:]:
            alt_crop, alt_disease = localize_label(label, split_label)
            alternatives.append(
                (f'{alt_crop} · {alt_disease}' if alt_crop else alt_disease, value)
            )
        summary = None
        if calibration:
            summary = {
                key: calibration[key]
                for key in ('method', 'temperature', 'fitted_on', 'test')
                if key in calibration
            }
        return AgroDiagnosis(
            crop=crop,
            disease=disease,
            confidence=confidence,
            alternatives=tuple(alternatives),
            needs_review=confidence < LOW_CONFIDENCE,
            model=self.model_name,
            raw_confidence=raw_confidence,
            calibration=summary,
            guidance=confidence_guidance(
                confidence, calibrated=calibration is not None, calibration=calibration
            ),
        )

    def predict(self, image: Image.Image, top_k: int = 3) -> AgroDiagnosis:
        _session, classes = self._load()
        return self._diagnosis(classes, self.probabilities(image, calibrated=False), top_k)

    def _load_gpu(self) -> Any:
        """Optional PyTorch CUDA batch path; None means ONNX CPU fallback."""
        if self._gpu_checked:
            return self._gpu_model
        self._gpu_checked = True
        import os

        if (os.environ.get('KARDON_DEVICE') or os.environ.get('SIBERIA_DEVICE') or '').lower() == 'cpu':
            return None
        checkpoint_path = self.model_path.with_name('model.pt')
        if not checkpoint_path.exists():
            return None
        try:
            import torch
            from torchvision.models import efficientnet_b0, mobilenet_v3_small

            if not torch.cuda.is_available():
                return None
            checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
            architecture = str(checkpoint.get('architecture') or '')
            classes_path = self.classes_path
            classes = json.loads(classes_path.read_text(encoding='utf-8')) if classes_path.exists() else []
            if architecture == 'efficientnet_b0':
                model = efficientnet_b0(weights=None)
                model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(classes))
            elif architecture == 'mobilenet_v3_small':
                model = mobilenet_v3_small(weights=None)
                model.classifier[3] = torch.nn.Linear(model.classifier[3].in_features, len(classes))
            else:
                return None
            if list(checkpoint.get('classes') or []) != list(classes):
                return None
            model.load_state_dict(checkpoint['state_dict'])
            model.eval()
            self._gpu_device = torch.device('cuda')
            self._gpu_model = model.to(self._gpu_device)
        except Exception:
            self._gpu_model = None
            self._gpu_device = None
        return self._gpu_model

    def predict_many(self, images: list[Image.Image], top_k: int = 3) -> list[AgroDiagnosis]:
        """Classify a batch; uses optional torch CUDA for 2+ images else ONNX CPU."""
        if not images:
            return []
        if len(images) >= 2:
            model = self._load_gpu()
            if model is not None:
                try:
                    import torch

                    _session, classes = self._load()
                    tensor = torch.from_numpy(
                        np.concatenate([preprocess(image) for image in images])
                    ).to(self._gpu_device)
                    with torch.inference_mode():
                        logits = model(tensor).float().cpu().numpy()
                    self.last_batch_runtime = 'torch-cuda-batch'
                    return [
                        self._diagnosis(classes, softmax(np.asarray([row], dtype=np.float64), 1.0)[0], top_k)
                        for row in logits
                    ]
                except Exception:
                    self._gpu_model = None
                    self._gpu_device = None
        self.last_batch_runtime = 'onnx-cpu'
        return [self.predict(image, top_k) for image in images]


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
