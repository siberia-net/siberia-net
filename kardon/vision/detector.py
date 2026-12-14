"""ONNX YOLOv8n detector for offline civilian frames.

Model: sanjeevafk/vanrakshak-forest-yolov8n (Apache-2.0), ONNX export.
Only fire and smoke classes are exposed; person/vehicle/timber_truck/elephant
are filtered out by project scope (docs/DECISIONS.md D-004).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

from kardon.core.schemas import Detection, EXCLUDED_MODEL_CLASSES, MODEL_CLASSES
from kardon.vision.runtime import onnx_providers, runtime_label

CLASS_NAMES = list(MODEL_CLASSES)
ALLOWED_CLASSES = {"fire", "smoke"}
INPUT_SIZE = 640
DEFAULT_CONF = 0.25
NMS_IOU = 0.45


class ModelUnavailable(RuntimeError):
    """Weights or onnxruntime are missing; the pipeline degrades to indices."""


def default_model_path() -> Path:
    env = os.environ.get("KARDON_MODEL_PATH") or os.environ.get("SIBERIA_MODEL_PATH")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "models" / "best.onnx"


def _letterbox(img: Image.Image) -> tuple[np.ndarray, float, int, int]:
    w, h = img.size
    ratio = min(INPUT_SIZE / w, INPUT_SIZE / h)
    nw, nh = max(1, int(round(w * ratio))), max(1, int(round(h * ratio)))
    resized = img.resize((nw, nh), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (INPUT_SIZE, INPUT_SIZE), (114, 114, 114))
    dx, dy = (INPUT_SIZE - nw) // 2, (INPUT_SIZE - nh) // 2
    canvas.paste(resized, (dx, dy))
    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    tensor = np.transpose(arr, (2, 0, 1))[None, ...]
    return np.ascontiguousarray(tensor), ratio, dx, dy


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


class OnnxDetector:
    def __init__(
        self,
        model_path: str | Path | None = None,
        conf: float = DEFAULT_CONF,
        iou: float = NMS_IOU,
    ) -> None:
        self.model_path = Path(model_path or default_model_path())
        self.conf = conf
        self.iou = iou
        if not self.model_path.exists():
            raise ModelUnavailable(
                f"model not found: {self.model_path}. Run: python scripts/fetch_model.py"
            )
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise ModelUnavailable(f"onnxruntime is not installed: {exc}") from exc
        self._ort = ort
        self.session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]

    def info(self) -> dict:
        size = self.model_path.stat().st_size
        return {
            "path": str(self.model_path),
            "size_mb": round(size / 1_048_576, 2),
            "classes": CLASS_NAMES,
            "allowed_classes": sorted(ALLOWED_CLASSES),
            "excluded_classes": list(EXCLUDED_MODEL_CLASSES),
            "provider": self.session.get_providers()[0],
            "runtime": runtime_label(self.session),
            "input_size": INPUT_SIZE,
            "conf_threshold": self.conf,
        }

    def detect(self, img: Image.Image, allowed: set[str] | None = None) -> list[Detection]:
        allowed = allowed or ALLOWED_CLASSES
        tensor, ratio, dx, dy = _letterbox(img.convert("RGB"))
        outputs = self.session.run(self.output_names, {self.input_name: tensor})
        pred = np.asarray(outputs[0])
        if pred.ndim == 3:
            pred = pred[0]
        if pred.shape[0] < pred.shape[1]:
            pred = pred.T  # (8400, 4 + nc)
        if pred.shape[1] < 5:
            return []

        scores_all = pred[:, 4:]
        class_ids = scores_all.argmax(axis=1)
        scores = scores_all.max(axis=1)
        mask = scores >= self.conf
        if not mask.any():
            return []
        pred, class_ids, scores = pred[mask], class_ids[mask], scores[mask]

        cx, cy, bw, bh = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
        boxes = np.stack(
            [cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], axis=1
        )

        detections: list[Detection] = []
        for cid in np.unique(class_ids):
            name = CLASS_NAMES[int(cid)] if int(cid) < len(CLASS_NAMES) else str(cid)
            if name not in allowed:
                continue  # scope filter
            sel = np.where(class_ids == cid)[0]
            keep = _nms(boxes[sel], scores[sel], self.iou)
            for idx in keep:
                b = boxes[sel][idx]
                detections.append(
                    Detection(
                        class_name=name,
                        confidence=round(float(scores[sel][idx]), 4),
                        x1=round(float(max(0.0, (b[0] - dx) / ratio)), 1),
                        y1=round(float(max(0.0, (b[1] - dy) / ratio)), 1),
                        x2=round(float(max(0.0, (b[2] - dx) / ratio)), 1),
                        y2=round(float(max(0.0, (b[3] - dy) / ratio)), 1),
                    )
                )
        detections.sort(key=lambda d: d.confidence, reverse=True)
        return detections


def load_detector() -> tuple[OnnxDetector | None, str | None]:
    try:
        return OnnxDetector(), None
    except ModelUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # corrupted weights, ORT failure
        return None, f"{exc.__class__.__name__}: {exc}"


if __name__ == "__main__":  # tiny manual check
    det, err = load_detector()
    print(json.dumps(det.info() if det else {"error": err}, ensure_ascii=False, indent=2))
