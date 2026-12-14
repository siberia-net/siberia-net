"""ONNX-классификатор wildfire из реестра моделей.

Модель по умолчанию — PyroVision RexNet1.0x (Apache-2.0). Любая модель реестра
с задачей binary_image_classification может быть выбрана по `model_id`.
Это классификация всего кадра: bounding boxes не выдаются.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from kardon.vision import model_registry
from kardon.vision.runtime import onnx_providers, runtime_label

ROOT = Path(__file__).resolve().parents[2]
MODEL_ID = "pyronear/rexnet1_0x"
MODEL_LICENSE = "Apache-2.0"
DEFAULT_THRESHOLD = 0.5

_VERIFIED: set[tuple[str, int, str]] = set()


class ClassifierUnavailable(RuntimeError):
    """Веса/реестр/onnxruntime недоступны; пайплайн деградирует."""


def default_model_path() -> Path:
    entry = model_registry.get_model()
    return model_registry.model_path(entry)


class WildfireClassifier:
    def __init__(
        self,
        model_id: str | None = None,
        *,
        model_path: str | Path | None = None,
        threshold: float | None = None,
        verify: bool = True,
    ) -> None:
        try:
            self.entry = model_registry.get_model(model_id)
        except model_registry.RegistryError as exc:
            raise ClassifierUnavailable(str(exc)) from exc

        self.model_id = self.entry["model_id"]
        self.version = str(self.entry.get("version") or "")
        self.license = str(self.entry.get("weights_license") or "unknown")
        self.architecture = str(self.entry.get("architecture") or "")
        self.model_path = Path(model_path) if model_path else model_registry.model_path(self.entry)
        self.threshold = float(
            threshold
            if threshold is not None
            else (
                __import__("os").environ.get("KARDON_WILDFIRE_THRESHOLD")
                or __import__("os").environ.get("SIBERIA_WILDFIRE_THRESHOLD")
                or DEFAULT_THRESHOLD
            )
        )
        self.fingerprint = ""
        if not self.model_path.exists():
            raise ClassifierUnavailable(
                f"weights not found: {self.model_path}. Run: python scripts/fetch_model.py --all"
            )

        expected = str(self.entry.get("weights_sha256") or "")
        if verify and expected:
            key = (str(self.model_path), self.model_path.stat().st_mtime_ns, expected)
            if key not in _VERIFIED:
                actual = model_registry.sha256_file(self.model_path)
                if actual != expected:
                    raise ClassifierUnavailable(
                        f"weights hash mismatch for {self.model_id}: "
                        f"expected {expected[:12]}…, got {actual[:12]}…"
                    )
                _VERIFIED.add(key)
        self.fingerprint = expected or model_registry.sha256_file(self.model_path)

        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise ClassifierUnavailable(f"onnxruntime is not installed: {exc}") from exc
        self.session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self.input_name = self.session.get_inputs()[0].name
        shape = self.entry.get("input_shape") or self.session.get_inputs()[0].shape
        self.height = int(shape[2]) if isinstance(shape[2], int) else 256
        self.width = int(shape[3]) if isinstance(shape[3], int) else 384
        prep = self.entry.get("preprocessing") or {}
        self.mean = np.array(prep.get("mean") or [0.485, 0.456, 0.406], dtype=np.float32)
        self.std = np.array(prep.get("std") or [0.229, 0.224, 0.225], dtype=np.float32)
        self.resize = tuple(prep.get("resize") or [self.width, self.height])

    def info(self) -> dict:
        return {
            "model_id": self.model_id,
            "architecture": self.architecture,
            "version": self.version,
            "fingerprint": self.fingerprint,
            "license": self.license,
            "path": str(self.model_path),
            "size_mb": round(self.model_path.stat().st_size / 1_048_576, 2),
            "input": f"{self.width}x{self.height}",
            "task": "binary classification (wildfire / clear)",
            "threshold": self.threshold,
            "localization": False,
            "runtime": runtime_label(self.session),
        }

    def _prep(self, img: Image.Image) -> np.ndarray:
        img = ImageOps.exif_transpose(img).convert("RGB").resize(
            (self.width, self.height), Image.Resampling.BILINEAR
        )
        arr = np.asarray(img, dtype=np.float32) / 255.0
        arr = (arr - self.mean) / self.std
        return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])

    def predict(self, img: Image.Image, threshold: float | None = None) -> dict:
        thr = float(threshold if threshold is not None else self.threshold)
        started = time.perf_counter()
        logit = float(np.ravel(self.session.run(None, {self.input_name: self._prep(img)})[0])[0])
        latency_ms = (time.perf_counter() - started) * 1000.0
        probability = float(1.0 / (1.0 + np.exp(-logit)))
        return {
            "task": "binary_classification",
            "label": "wildfire" if probability >= thr else "clear",
            "probability": round(probability, 4),
            "logit": round(logit, 4),
            "threshold": thr,
            "model_id": self.model_id,
            "architecture": self.architecture,
            "version": self.version,
            "fingerprint": self.fingerprint,
            "license": self.license,
            "localization": False,
            "latency_ms": round(latency_ms, 2),
            "note": (
                "Вероятность wildfire по всему кадру. Модель не локализует очаг и не "
                "разделяет огонь и дым; порог можно изменить."
            ),
        }


def load_classifier(
    model_id: str | None = None,
    threshold: float | None = None,
    *,
    verify: bool = True,
) -> tuple[WildfireClassifier | None, str | None]:
    try:
        return WildfireClassifier(model_id, threshold=threshold, verify=verify), None
    except ClassifierUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # повреждённые веса / ORT failure
        return None, f"{exc.__class__.__name__}: {exc}"
