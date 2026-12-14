"""ONNX-детектор огня и дыма (учебные модели на D-Fire, CC0).

Поддерживаются два чекпоинта, обученных в этом репозитории:
- RetinaNet-ResNet50-FPN (основной: корректно экспортируется в ONNX);
- FasterRCNN-MobileNetV3-FPN (негативный эксперимент: экспорт в ONNX сломан,
  оставлен для воспроизводимости и torch-сравнений).

Архитектура и COCO-инициализация — torchvision (BSD-3-Clause). Метрики лежат в
`models/*.json` и `benchmarks/results/dfire-*.json`. Модуль изолирован: только
fire/smoke, без людей, транспорта, геолокации и управления БПЛА.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

from kardon.core.schemas import Detection

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RETINA = ROOT / "models" / "fire_smoke_retinanet.onnx"
DEFAULT_FRCNN = ROOT / "models" / "fire_smoke_fasterrcnn.onnx"
CLASSES = {1: "smoke", 2: "fire"}  # 0 — background


class DetectorUnavailable(RuntimeError):
    """Веса детектора не обучены/не экспортированы."""


def default_model_path() -> Path:
    env = os.environ.get("KARDON_FIRE_DETECTOR") or os.environ.get("SIBERIA_FIRE_DETECTOR")
    if env:
        return Path(env)
    return DEFAULT_RETINA if DEFAULT_RETINA.exists() else DEFAULT_FRCNN


def _letterbox(img: Image.Image, size: int) -> tuple[np.ndarray, float, int, int]:
    w, h = img.size
    ratio = min(size / w, size / h)
    nw, nh = max(1, int(round(w * ratio))), max(1, int(round(h * ratio)))
    resized = img.resize((nw, nh), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (size, size), (114, 114, 114))
    dx, dy = (size - nw) // 2, (size - nh) // 2
    canvas.paste(resized, (dx, dy))
    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...]), ratio, dx, dy


class FireSmokeDetector:
    def __init__(self, model_path: str | Path | None = None, conf: float = 0.40) -> None:
        self.model_path = Path(model_path or default_model_path())
        self.conf = float(conf)
        if not self.model_path.exists():
            raise DetectorUnavailable(
                f"detector not found: {self.model_path}. "
                "Train: python ml/fire_smoke/train_dfire_retinanet.py"
            )
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise DetectorUnavailable(f"onnxruntime is not installed: {exc}") from exc
        from kardon.vision.runtime import onnx_providers

        self.session = ort.InferenceSession(str(self.model_path), providers=onnx_providers())
        self.providers = self.session.get_providers()
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        self.size = int(inp.shape[2]) if isinstance(inp.shape[2], int) else 512
        self.output_index = {o.name: i for i, o in enumerate(self.session.get_outputs())}
        self.meta = {}
        meta_path = self.model_path.with_suffix(".json")
        if meta_path.exists():
            try:
                self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self.meta = {}

    def _output(self, outputs: list, name: str, fallback: int):
        index = self.output_index.get(name, fallback)
        return outputs[index] if index < len(outputs) else outputs[fallback]

    def info(self) -> dict:
        return {
            "model_id": self.meta.get("model_id", "siberia-net/dfire-detector"),
            "architecture": self.meta.get("architecture"),
            "license": "BSD-3-Clause (torchvision) / weights trained on CC0 D-Fire",
            "input_size": self.size,
            "conf_threshold": self.conf,
            "providers": self.providers,
            "metrics": self.meta.get("metrics"),
            "trained_at": self.meta.get("trained_at"),
        }

    def detect(self, img: Image.Image) -> list[Detection]:
        img = img.convert("RGB")
        tensor, ratio, dx, dy = _letterbox(img, self.size)
        outputs = self.session.run(None, {self.input_name: tensor})
        boxes = np.asarray(self._output(outputs, "boxes", 0), dtype=np.float32).reshape(-1, 4)
        scores = np.asarray(self._output(outputs, "scores", 1), dtype=np.float32).reshape(-1)
        labels = np.asarray(self._output(outputs, "labels", 2)).astype(int).reshape(-1)
        if scores.size != boxes.shape[0]:  # FRCNN-порядок не совпал — пробуем иначе
            scores = np.asarray(outputs[2], dtype=np.float32).reshape(-1)
            labels = np.asarray(outputs[1]).astype(int).reshape(-1)
        detections: list[Detection] = []
        for box, label, score in zip(boxes, labels, scores):
            name = CLASSES.get(int(label))
            if name is None or float(score) < self.conf:
                continue
            x1 = max(0.0, (float(box[0]) - dx) / ratio)
            y1 = max(0.0, (float(box[1]) - dy) / ratio)
            x2 = min(float(img.width), (float(box[2]) - dx) / ratio)
            y2 = min(float(img.height), (float(box[3]) - dy) / ratio)
            if x2 - x1 < 7 or y2 - y1 < 7:
                continue
            detections.append(
                Detection(
                    class_name=name,
                    confidence=round(float(score), 4),
                    x1=round(x1, 1),
                    y1=round(y1, 1),
                    x2=round(x2, 1),
                    y2=round(y2, 1),
                )
            )
        detections.sort(key=lambda d: d.confidence, reverse=True)
        # Не засоряем кадр и отчёт: максимум 20 самых уверенных областей.
        return detections[:20]


def load_fire_detector() -> tuple[FireSmokeDetector | None, str | None]:
    try:
        return FireSmokeDetector(), None
    except DetectorUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # повреждённый файл, ORT
        return None, f"{exc.__class__.__name__}: {exc}"


if __name__ == "__main__":
    det, err = load_fire_detector()
    print(json.dumps(det.info() if det else {"error": err}, ensure_ascii=False, indent=2))
