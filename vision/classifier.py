"""Apache-2.0 wildfire classifier (PyroVision RexNet1.0x, ONNX).

Whole-frame binary estimate: `wildfire` probability. It does not localize the
source, so it is reported as a model probability, not as bounding boxes.

Model card: huggingface.co/pyronear/rexnet1_0x (Apache-2.0),
dataset: pyronear/openfire. Input 3×256×384, ImageNet normalization, sigmoid.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "models" / "pyro_rexnet1_0x.onnx"
MODEL_ID = "pyronear/rexnet1_0x"
MODEL_LICENSE = "Apache-2.0"
DEFAULT_THRESHOLD = 0.5
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


class ClassifierUnavailable(RuntimeError):
    """Model file or onnxruntime missing; indices still work."""


def default_model_path() -> Path:
    return Path(os.environ.get("SIBERIA_CLASSIFIER_PATH", DEFAULT_PATH))


class WildfireClassifier:
    def __init__(self, model_path: str | Path | None = None, threshold: float | None = None):
        self.model_path = Path(model_path or default_model_path())
        self.threshold = float(
            threshold if threshold is not None else os.environ.get("SIBERIA_WILDFIRE_THRESHOLD", DEFAULT_THRESHOLD)
        )
        if not self.model_path.exists():
            raise ClassifierUnavailable(
                f"classifier not found: {self.model_path}. Run: python scripts/fetch_model.py"
            )
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise ClassifierUnavailable(f"onnxruntime is not installed: {exc}") from exc
        self.session = ort.InferenceSession(
            str(self.model_path), providers=["CPUExecutionProvider"]
        )
        shape = self.session.get_inputs()[0].shape
        self.height = int(shape[2]) if isinstance(shape[2], int) else 256
        self.width = int(shape[3]) if isinstance(shape[3], int) else 384
        self.input_name = self.session.get_inputs()[0].name

    def info(self) -> dict:
        return {
            "model_id": MODEL_ID,
            "license": MODEL_LICENSE,
            "path": str(self.model_path),
            "size_mb": round(self.model_path.stat().st_size / 1_048_576, 2),
            "input": f"{self.width}x{self.height}",
            "task": "binary classification (wildfire / clear)",
            "threshold": self.threshold,
            "localization": False,
        }

    def _prep(self, img: Image.Image) -> np.ndarray:
        img = ImageOps.exif_transpose(img).convert("RGB").resize(
            (self.width, self.height), Image.Resampling.BILINEAR
        )
        arr = np.asarray(img, dtype=np.float32) / 255.0
        arr = (arr - MEAN) / STD
        return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])

    def predict(self, img: Image.Image) -> dict:
        logit = float(np.ravel(self.session.run(None, {self.input_name: self._prep(img)})[0])[0])
        probability = float(1.0 / (1.0 + np.exp(-logit)))
        return {
            "task": "binary_classification",
            "label": "wildfire" if probability >= self.threshold else "clear",
            "probability": round(probability, 4),
            "threshold": self.threshold,
            "model_id": MODEL_ID,
            "license": MODEL_LICENSE,
            "localization": False,
            "note": (
                "Вероятность wildfire по всему кадру. Модель не локализует очаг и не "
                "разделяет огонь и дым; порог можно изменить."
            ),
        }


def load_classifier(threshold: float | None = None) -> tuple[WildfireClassifier | None, str | None]:
    try:
        return WildfireClassifier(threshold=threshold), None
    except ClassifierUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # corrupted weights / ORT failure
        return None, f"{exc.__class__.__name__}: {exc}"
