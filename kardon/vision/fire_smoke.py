"""Независимый 4-class анализ огня/дыма (ViT, ONNX, Apache-2.0).

Вход: RGB 224×224, mean/std 0.5.
Выход: softmax по классам none / fire / smoke / fire_and_smoke.
Это отдельный компонент: он не заменяет wildfire-классификатор и не даёт bbox.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from kardon.vision import model_registry
from kardon.vision.runtime import onnx_providers, runtime_label

ROOT = Path(__file__).resolve().parents[2]
MODEL_ID = "shawnmichael/vit-base-fire-smoke-detection-v6"
CLASSES = ("none", "fire", "smoke", "fire_and_smoke")
CLASS_LABELS_RU = {
    "none": "нет огня/дыма",
    "fire": "огонь",
    "smoke": "дым",
    "fire_and_smoke": "огонь и дым",
}

_VERIFIED: set[tuple[str, int, str]] = set()


class FireSmokeUnavailable(RuntimeError):
    pass


class FireSmokeClassifier:
    def __init__(self, model_id: str | None = None, *, verify: bool = True) -> None:
        entry = model_registry.get_model(
            model_id or model_registry.load_registry().get("default_fire_smoke_model_id")
        )
        if entry.get("task") != "fire_smoke_classification":
            raise FireSmokeUnavailable(f"not a fire/smoke model: {entry['model_id']}")
        self.entry = entry
        self.model_id = entry["model_id"]
        self.version = str(entry.get("version") or "")
        self.license = str(entry.get("weights_license") or "unknown")
        self.architecture = str(entry.get("architecture") or "")
        self.model_path = model_registry.model_path(entry)
        if not self.model_path.exists():
            raise FireSmokeUnavailable(
                f"weights not found: {self.model_path}. Run: python scripts/fetch_model.py --model {self.model_id}"
            )
        expected = str(entry.get("weights_sha256") or "")
        if verify and expected:
            key = (str(self.model_path), self.model_path.stat().st_mtime_ns, expected)
            if key not in _VERIFIED:
                actual = model_registry.sha256_file(self.model_path)
                if actual != expected:
                    raise FireSmokeUnavailable("weights hash mismatch")
                _VERIFIED.add(key)
        self.fingerprint = expected or model_registry.sha256_file(self.model_path)
        self.temperature = float((entry.get("calibration") or {}).get("temperature", 1.0))

        import onnxruntime as ort

        self.session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self.input_name = self.session.get_inputs()[0].name
        prep = entry.get("preprocessing") or {}
        self.size = tuple(prep.get("resize") or [224, 224])
        self.mean = np.array(prep.get("mean") or [0.5, 0.5, 0.5], dtype=np.float32)
        self.std = np.array(prep.get("std") or [0.5, 0.5, 0.5], dtype=np.float32)

    def info(self) -> dict:
        return {
            "model_id": self.model_id,
            "architecture": self.architecture,
            "version": self.version,
            "fingerprint": self.fingerprint,
            "license": self.license,
            "task": "fire_smoke_classification",
            "classes": list(CLASSES),
            "localization": False,
            "runtime": runtime_label(self.session),
            "size_mb": round(self.model_path.stat().st_size / 1_048_576, 2),
            "temperature": self.temperature,
        }

    def _prep(self, img: Image.Image) -> np.ndarray:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(
            img, (int(self.size[0]), int(self.size[1])), method=Image.Resampling.BILINEAR
        )
        arr = np.asarray(img, dtype=np.float32) / 255.0
        arr = (arr - self.mean) / self.std
        return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])

    def predict(self, img: Image.Image) -> dict:
        started = time.perf_counter()
        logits = np.ravel(self.session.run(None, {self.input_name: self._prep(img)})[0])
        latency_ms = (time.perf_counter() - started) * 1000
        exp = np.exp(logits / self.temperature - np.max(logits / self.temperature))
        probs = exp / exp.sum()
        order = np.argsort(probs)[::-1]
        top1, top2 = int(order[0]), int(order[1])
        class_name = CLASSES[top1]
        return {
            "task": "fire_smoke_classification",
            "class": class_name,
            "category": "clear" if class_name == "none" else class_name,
            "confidence": round(float(probs[top1]), 4),
            "margin": round(float(probs[top1] - probs[top2]), 4),
            "probabilities": {CLASSES[i]: round(float(probs[i]), 4) for i in range(len(CLASSES))},
            "logits": [round(float(v), 4) for v in logits],
            "model_id": self.model_id,
            "architecture": self.architecture,
            "version": self.version,
            "fingerprint": self.fingerprint,
            "license": self.license,
            "localization": False,
            "latency_ms": round(latency_ms, 2),
            "note": (
                "4-классовая классификация всего кадра: none/fire/smoke/fire_and_smoke. "
                "Вероятности temperature-scaled на D-Fire validation (T=1.7); "
                "не локализует очаг; возможна утечка train/test."
            ),
        }


def load_fire_smoke(model_id: str | None = None) -> tuple[FireSmokeClassifier | None, str | None]:
    try:
        return FireSmokeClassifier(model_id), None
    except FireSmokeUnavailable as exc:
        return None, str(exc)
    except Exception as exc:
        return None, f"{exc.__class__.__name__}: {exc}"
