"""Учебный COCO-детектор для наземных фотографий (YOLOS, Apache-2.0).

Только шесть бытовых/транспортных категорий. Это отдельный лабораторный модуль:
без распознавания лиц, трекинга, геолокации и интеграции с БПЛА.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForObjectDetection

TARGET_CLASSES = ("person", "car", "truck", "bus", "motorcycle", "bicycle")
MODELS = {
    "yolos-tiny": "hustvl/yolos-tiny",
    "yolos-small": "hustvl/yolos-small",
}
LICENSE = "Apache-2.0"


@dataclass
class LabDetection:
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


class CocoDetector:
    def __init__(self, model_key: str = "yolos-tiny", threshold: float = 0.5) -> None:
        if model_key not in MODELS:
            raise ValueError(f"unknown lab model: {model_key}")
        self.model_key = model_key
        self.model_id = MODELS[model_key]
        self.threshold = float(threshold)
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
        try:
            font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 14)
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


def load_detector(model_key: str = "yolos-tiny", threshold: float = 0.5) -> CocoDetector:
    return CocoDetector(model_key=model_key, threshold=threshold)
