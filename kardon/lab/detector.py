"""Учебный COCO-детектор для наземных фотографий (YOLOS, Apache-2.0).

Только шесть бытовых/транспортных категорий. Это отдельный лабораторный модуль:
без распознавания лиц, трекинга, геолокации и интеграции с БПЛА.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from kardon.vision.runtime import onnx_providers, runtime_label

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
ONNX_PATH = MODELS_DIR / "yolos_tiny.onnx"
ONNX_META = MODELS_DIR / "yolos_tiny.json"

TARGET_CLASSES = ("person", "car", "truck", "bus", "motorcycle", "bicycle")
MODELS = {
    "yolos-tiny": "hustvl/yolos-tiny",
    "yolos-small": "hustvl/yolos-small",
}
LICENSE = "Apache-2.0"
MIN_SIDE = 512
MAX_SIDE = 1333
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass
class LabDetection:
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


def _nms(boxes: np.ndarray, scores: np.ndarray, iou_thr: float) -> list[int]:
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size:
        i = int(order[0])
        keep.append(i)
        if order.size == 1:
            break
        rest = order[1:]
        xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
        yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
        yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        inter = np.clip(xx2 - xx1, 0, None) * np.clip(yy2 - yy1, 0, None)
        area_i = (boxes[i, 2] - boxes[i, 0]) * (boxes[i, 3] - boxes[i, 1])
        area_r = (boxes[rest, 2] - boxes[rest, 0]) * (boxes[rest, 3] - boxes[rest, 1])
        iou = inter / np.maximum(area_i + area_r - inter, 1e-9)
        order = rest[iou <= iou_thr]
    return keep


class OnnxCocoDetector:
    """YOLOS-tiny через onnxruntime: без torch/transformers у пользователя."""

    def __init__(self, model_key: str = "yolos-tiny", threshold: float = 0.5) -> None:
        self.model_key = model_key
        self.model_id = MODELS.get(model_key, MODELS["yolos-tiny"])
        self.threshold = float(threshold)
        if model_key != "yolos-tiny":
            raise ValueError("ONNX доступен только для yolos-tiny")
        self.labels = _coco_labels()
        import onnxruntime as ort

        self.session = ort.InferenceSession(str(ONNX_PATH), providers=onnx_providers())
        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]

    def info(self) -> dict:
        meta = {}
        if ONNX_META.exists():
            meta = json.loads(ONNX_META.read_text(encoding="utf-8"))
        return {
            "model_key": self.model_key,
            "model_id": self.model_id,
            "license": LICENSE,
            "classes": list(TARGET_CLASSES),
            "threshold": self.threshold,
            "runtime": runtime_label(self.session),
            "providers": self.session.get_providers(),
            "sha256": meta.get("sha256"),
        }

    def _prep(self, img: Image.Image) -> tuple[np.ndarray, int, int]:
        w, h = img.size
        scale = min(MIN_SIDE / min(w, h), MAX_SIDE / max(w, h))
        nw = max(16, int(round(w * scale)))
        nh = max(16, int(round(h * scale)))
        resized = img.resize((nw, nh), Image.Resampling.BILINEAR)
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        arr = (arr - MEAN) / STD
        return np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...]), nw, nh

    def predict(self, img: Image.Image) -> dict:
        img = img.convert("RGB")
        tensor, nw, nh = self._prep(img)
        started = time.perf_counter()
        outputs = self.session.run(self.output_names, {self.input_name: tensor})
        latency = (time.perf_counter() - started) * 1000
        logits = np.asarray(outputs[0])[0]  # (Q, C)
        boxes = np.asarray(outputs[1])[0]  # (Q, 4) cxcywh, 0..1
        prob = logits - logits.max(axis=1, keepdims=True)
        prob = np.exp(prob)
        prob /= prob.sum(axis=1, keepdims=True)
        prob = prob[:, :-1]  # последний класс — N/A, как в transformers
        labels = prob.argmax(axis=1)
        scores = prob.max(axis=1)
        cx, cy, bw, bh = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
        xyxy = np.stack(
            [(cx - bw / 2) * img.width, (cy - bh / 2) * img.height,
             (cx + bw / 2) * img.width, (cy + bh / 2) * img.height],
            axis=1,
        )
        detections: list[LabDetection] = []
        keep = scores >= self.threshold
        for cid in np.unique(labels[keep]):
            name = self.labels.get(int(cid), "N/A")
            if name not in TARGET_CLASSES:
                continue
            sel = np.where((labels == cid) & keep)[0]
            for idx in _nms(xyxy[sel], scores[sel], 0.6):
                x1, y1, x2, y2 = xyxy[sel][idx]
                detections.append(
                    LabDetection(
                        name,
                        round(float(scores[sel][idx]), 4),
                        round(float(max(0, x1)), 1),
                        round(float(max(0, y1)), 1),
                        round(float(min(img.width, x2)), 1),
                        round(float(min(img.height, y2)), 1),
                    )
                )
        detections.sort(key=lambda d: d.confidence, reverse=True)
        return {
            "detections": detections,
            "latency_ms": round(latency, 1),
            "counts": {
                name: sum(1 for d in detections if d.class_name == name)
                for name in TARGET_CLASSES
            },
            "width": img.width,
            "height": img.height,
        }

    def annotate(self, img: Image.Image, detections: list[LabDetection]) -> Image.Image:
        return _annotate(img, detections)


def _coco_labels() -> dict[int, str]:
    """Индексы COCO-91, используемые YOLOS; остальные классы не показываем."""
    return {
        1: "person",
        2: "bicycle",
        3: "car",
        4: "motorcycle",
        6: "bus",
        8: "truck",
    }


def _annotate(img: Image.Image, detections: list[LabDetection]) -> Image.Image:
    from PIL import ImageDraw, ImageFont

    colors = {
        "person": (145, 170, 131),
        "car": (201, 164, 91),
        "truck": (192, 106, 94),
        "bus": (125, 150, 180),
        "motorcycle": (190, 145, 70),
        "bicycle": (150, 130, 170),
    }
    canvas = img.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    font_path = Path(__import__("os").environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf"
    try:
        font = ImageFont.truetype(str(font_path), 14)
    except OSError:
        font = ImageFont.load_default()
    width = max(2, min(canvas.size) // 350)
    for det in detections:
        color = colors.get(det.class_name, (200, 200, 200))
        draw.rectangle([det.x1, det.y1, det.x2, det.y2], outline=color, width=width)
        label = f"{det.class_name} {det.confidence:.0%}"
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        ty = max(0, det.y1 - th - 6)
        draw.rectangle([det.x1, ty, det.x1 + tw + 8, ty + th + 6], fill=color)
        draw.text((det.x1 + 4, ty + 2), label, fill=(20, 24, 24), font=font)
    return canvas


class CocoDetector:
    """Резервный torch-путь для разработки (если ONNX ещё не экспортирован)."""

    def __init__(self, model_key: str = "yolos-tiny", threshold: float = 0.5) -> None:
        from transformers import AutoModelForObjectDetection

        if model_key not in MODELS:
            raise ValueError(f"unknown lab model: {model_key}")
        self.model_key = model_key
        self.model_id = MODELS[model_key]
        self.threshold = float(threshold)
        from transformers import AutoImageProcessor

        self.processor = AutoImageProcessor.from_pretrained(self.model_id)
        self.model = AutoModelForObjectDetection.from_pretrained(self.model_id).eval()
        self.id2label = {int(k): str(v) for k, v in self.model.config.id2label.items()}

    def info(self) -> dict:
        return {
            "model_key": self.model_key,
            "model_id": self.model_id,
            "license": LICENSE,
            "classes": list(TARGET_CLASSES),
            "threshold": self.threshold,
            "runtime": "torch-cpu",
        }

    def predict(self, img: Image.Image) -> dict:
        import torch

        img = img.convert("RGB")
        inputs = self.processor(images=img, return_tensors="pt")
        started = time.perf_counter()
        with torch.no_grad():
            outputs = self.model(**inputs)
        latency_ms = (time.perf_counter() - started) * 1000
        result = self.processor.post_process_object_detection(
            outputs,
            threshold=self.threshold,
            target_sizes=torch.tensor([img.size[::-1]]),
        )[0]
        detections: list[LabDetection] = []
        for score, label, box in zip(result["scores"], result["labels"], result["boxes"]):
            name = self.id2label.get(int(label), "N/A")
            if name not in TARGET_CLASSES:
                continue
            x1, y1, x2, y2 = [float(v) for v in box.tolist()]
            detections.append(
                LabDetection(name, round(float(score), 4), x1, y1, x2, y2)
            )
        detections.sort(key=lambda d: d.confidence, reverse=True)
        return {
            "detections": detections,
            "latency_ms": round(latency_ms, 1),
            "counts": {name: sum(1 for d in detections if d.class_name == name) for name in TARGET_CLASSES},
            "width": img.width,
            "height": img.height,
        }

    def annotate(self, img: Image.Image, detections: list[LabDetection]) -> Image.Image:
        return _annotate(img, detections)


def load_detector(model_key: str = "yolos-tiny", threshold: float = 0.5):
    if ONNX_PATH.exists() and model_key == "yolos-tiny":
        return OnnxCocoDetector(model_key=model_key, threshold=threshold)
    return CocoDetector(model_key=model_key, threshold=threshold)


__all__ = [
    "CocoDetector",
    "LabDetection",
    "OnnxCocoDetector",
    "TARGET_CLASSES",
    "load_detector",
]

