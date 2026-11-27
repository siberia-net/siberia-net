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


class VegetationSegmenter:
    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path or default_model_path())
        if not self.model_path.exists():
            raise SegmentationUnavailable(
                f"segmentation model not found: {self.model_path}. "
                "Run: python scripts/fetch_segmentation_model.py"
            )
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover
            raise SegmentationUnavailable(f"onnxruntime is not installed: {exc}") from exc
        from vision.runtime import onnx_providers

        self.session = ort.InferenceSession(
            str(self.model_path), providers=onnx_providers()
        )
        self.providers = self.session.get_providers()
        self.input_name = self.session.get_inputs()[0].name
        shape = self.session.get_inputs()[0].shape
        self.size = int(shape[2]) if isinstance(shape[2], int) else INPUT_SIZE
        self.output_name = self.session.get_outputs()[0].name

    def info(self) -> dict:
        size_mb = self.model_path.stat().st_size / 1_048_576
        return {
            "model_id": "Intel/dpt-large-ade",
            "license": "Apache-2.0",
            "input_size": self.size,
            "size_mb": round(size_mb, 1),
            "providers": self.providers,
            "classes": list(VEGETATION_CLASSES.values()),
        }

    def predict(self, img: Image.Image, mask_path: str | Path | None = None) -> dict:
        import time

        started = time.perf_counter()
        rgb = img.convert("RGB").resize((self.size, self.size), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        arr = (arr - 0.5) / 0.5
        tensor = np.ascontiguousarray(np.transpose(arr, (2, 0, 1))[None, ...])
        logits = self.session.run([self.output_name], {self.input_name: tensor})[0]
        if logits.ndim == 4:
            logits = logits[0]
        labels = logits.argmax(axis=0).astype(np.uint8)
        mask = np.isin(labels, list(VEGETATION_CLASSES))
        # маска в исходном разрешении (nearest, чтобы не размывать границы)
        full = np.asarray(
            Image.fromarray(mask.astype(np.uint8) * 255).resize(
                img.size, Image.Resampling.NEAREST
            )
        ) > 127
        fraction = float(full.mean())
        names = np.asarray(list(VEGETATION_CLASSES), dtype=np.uint8)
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
        return {
            "method": "dpt-large-ade20k-semantic",
            "model_id": "Intel/dpt-large-ade",
            "license": "Apache-2.0",
            "vegetation_fraction": round(fraction, 4),
            "vegetation_classes": class_fractions,
            "ground_classes": ground,
            "mask_path": str(mask_path) if mask_path is not None else None,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "providers": self.providers,
            "note": (
                "Семантическая сегментация ADE20K: tree/grass/plant/flower/palm. "
                "Не NDVI, не диагноз болезней и не оценка урожайности."
            ),
        }


def load_segmenter() -> tuple[VegetationSegmenter | None, str | None]:
    try:
        return VegetationSegmenter(), None
    except SegmentationUnavailable as exc:
        return None, str(exc)
    except Exception as exc:  # повреждённый файл, ORT
        return None, f"{exc.__class__.__name__}: {exc}"


if __name__ == "__main__":
    seg, err = load_segmenter()
    print(json.dumps(seg.info() if seg else {"error": err}, ensure_ascii=False, indent=2))
