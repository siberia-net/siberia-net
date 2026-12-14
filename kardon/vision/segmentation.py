"""Семантическая сегментация растительности (DPT-Large, ADE20K, Apache-2.0).

Отличие от RGB-индексов (ExG/VARI/GLI): модель попиксельно относит кадр к 150
классам ADE20K и даёт отдельные классы tree/grass/plant/flower/palm. Это
по-прежнему не NDVI и не агрономический диагноз: модель обучена на ADE20K
(сцены), а не на полевых культурах, и не определяет болезни или урожайность.

Модель опциональна: если ONNX-файла нет, продукт использует только индексы.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "models" / "dpt_large_ade20k.onnx"
INPUT_SIZE = 480

# ADE20K id -> имя (только растительность; field/earth — не растительность)
VEGETATION_CLASSES = {
    4: "tree",
    9: "grass",
    17: "plant",
    66: "flower",
    72: "palm",
}
GROUND_CLASSES = {13: "earth", 29: "field"}


class SegmentationUnavailable(RuntimeError):
    """Модель сегментации не скачана или onnxruntime недоступен."""


def default_model_path() -> Path:
    env = os.environ.get("KARDON_SEGMENTATION_MODEL") or os.environ.get("SIBERIA_SEGMENTATION_MODEL")
    return Path(env) if env else DEFAULT_PATH


def _save_mask(img: Image.Image, mask: np.ndarray, path: Path) -> None:
    base = img.convert("RGB")
    if base.size != (mask.shape[1], mask.shape[0]):
        base = base.resize((mask.shape[1], mask.shape[0]), Image.Resampling.BILINEAR)
    overlay = Image.new("RGBA", base.size, (111, 143, 92, 0))
    alpha = Image.fromarray((mask.astype(np.uint8) * 130), mode="L")
    overlay.putalpha(alpha)
    out = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, quality=90)


def _sidecar_meta(path: Path) -> dict:
    sidecar = path.with_suffix(".json")
    if not sidecar.exists():
        return {}
    try:
        value = json.loads(sidecar.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


class VegetationSegmenter:
    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path or default_model_path())
        if not self.model_path.exists():
            raise SegmentationUnavailable(
                f"segmentation model not found: {self.model_path}. "
                "Run: python ml/fire_smoke/fetch_segmentation_model.py"
            )
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise SegmentationUnavailable(f"onnxruntime is not installed: {exc}") from exc
        from kardon.vision.runtime import onnx_providers

        self.session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self.providers = self.session.get_providers()
        self.input_name = self.session.get_inputs()[0].name
        shape = self.session.get_inputs()[0].shape
        self.size = int(shape[2]) if isinstance(shape[2], int) else INPUT_SIZE
        out_shape = self.session.get_outputs()[0].shape
        self.out_channels = int(out_shape[1]) if len(out_shape) > 1 and isinstance(out_shape[1], int) else 150
        self.output_name = self.session.get_outputs()[0].name
        meta = _sidecar_meta(self.model_path)
        self.model_id = str(meta.get("model_id") or "Intel/dpt-large-ade")
        self.license = str(meta.get("license") or "Apache-2.0")
        self.method = str(meta.get("method") or "dpt-large-ade20k-semantic")
        self.threshold = float(meta.get("threshold", 0.5))
        declared = meta.get("out_channels")
        if isinstance(declared, int) and declared > 0:
            self.out_channels = declared
        self.note = str(meta.get("note") or "")

    def info(self) -> dict:
        size_mb = self.model_path.stat().st_size / 1_048_576
        return {
            "model_id": self.model_id,
            "license": self.license,
            "method": self.method,
            "input_size": self.size,
            "size_mb": round(size_mb, 1),
            "providers": self.providers,
            "classes": ["vegetation"] if self.out_channels == 1 else list(VEGETATION_CLASSES.values()),
            "threshold": self.threshold if self.out_channels == 1 else None,
        }

    def predict(self, img: Image.Image, mask_path: str | Path | None = None) -> dict:
        import time

        started = time.perf_counter()
        rgb = img.convert("RGB").resize((self.size, self.size), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        arr = (arr - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array(
            [0.229, 0.224, 0.225], dtype=np.float32
        )
        tensor = np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])
        logits = self.session.run([self.output_name], {self.input_name: tensor})[0]
        if logits.ndim == 4:
            logits = logits[0]
        if self.out_channels == 1:
            probability = 1.0 / (1.0 + np.exp(-logits[0]))
            mask = probability >= self.threshold
            full = np.asarray(
                Image.fromarray(mask.astype(np.uint8) * 255).resize(
                    img.size, Image.Resampling.NEAREST
                )
            ) > 127
            fraction = float(full.mean())
            class_fractions = {"vegetation": round(fraction, 4)}
            ground: dict = {}
            labels = mask.astype(np.uint8)
        else:
            labels = logits.argmax(axis=0).astype(np.uint8)
            mask = np.isin(labels, list(VEGETATION_CLASSES))
            # маска в исходном разрешении (nearest, чтобы не размывать границы)
            full = np.asarray(
                Image.fromarray(mask.astype(np.uint8) * 255).resize(
                    img.size, Image.Resampling.NEAREST
                )
            ) > 127
            fraction = float(full.mean())
            counts = np.bincount(labels.reshape(-1), minlength=150)
            total = float(labels.size)
            class_fractions = {
                VEGETATION_CLASSES[cid]: round(float(counts[cid] / total), 4)
                for cid in VEGETATION_CLASSES
                if counts[cid]
            }
            ground = {
                GROUND_CLASSES[cid]: round(float(counts[cid] / total), 4)
                for cid in GROUND_CLASSES
                if counts[cid]
            }
        if mask_path is not None:
            try:
                _save_mask(img, full, Path(mask_path))
            except OSError:
                mask_path = None
        result = {
            "method": self.method,
            "model_id": self.model_id,
            "license": self.license,
            "vegetation_fraction": round(fraction, 4),
            "vegetation_classes": class_fractions,
            "ground_classes": ground,
            "mask_path": str(mask_path) if mask_path is not None else None,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "providers": self.providers,
            "note": self.note or (
                "Семантическая сегментация ADE20K: tree/grass/plant/flower/palm. "
                "Не NDVI, не диагноз болезней и не оценка урожайности."
            ),
        }
        if self.out_channels == 1:
            result["threshold"] = self.threshold
        return result


def load_segmenter(model_path: str | Path | None = None) -> tuple[VegetationSegmenter | None, str | None]:
    try:
        return VegetationSegmenter(model_path), None
    except SegmentationUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # повреждённый файл, ORT
        return None, f"{exc.__class__.__name__}: {exc}"


if __name__ == "__main__":
    seg, err = load_segmenter()
    print(json.dumps(seg.info() if seg else {"error": err}, ensure_ascii=False, indent=2))
