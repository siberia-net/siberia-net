"""Reproducible GPU/CPU benchmark for KARDON leaf diagnosis and local embeddings.

Uses only installed models and local sample images. Measures latency, peak VRAM
and prediction agreement; prints a JSON report. Run:
  .venv\\Scripts\\python.exe tools\\bench_gpu.py
"""

from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
MODEL_DIR = ROOT / "models" / "agro" / "plantdoc-efficientnet-b0-clean"
SAMPLES = sorted((ROOT / "platform_demo" / "plants").glob("*.jpg"))[:16]


def _ms(values: list[float]) -> dict:
    ordered = sorted(values)
    return {
        "n": len(values),
        "mean_ms": round(statistics.mean(values), 2),
        "median_ms": round(statistics.median(values), 2),
        "p95_ms": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 2),
    }


def _samples() -> list[Image.Image]:
    images = []
    for path in SAMPLES:
        with Image.open(path) as image:
            images.append(image.convert("RGB").copy())
    return images


def _onnx_benchmark(images: list[Image.Image]) -> dict:
    from kardon.agro.vision import AgroVisionModel

    model = AgroVisionModel(MODEL_DIR / "model.onnx")
    model.predict(images[0])  # warm up
    timings, labels, probs = [], [], []
    for image in images:
        started = time.perf_counter()
        result = model.predict(image)
        timings.append((time.perf_counter() - started) * 1000)
        labels.append(result.crop + ":" + result.disease)
        probs.append(float(result.confidence))
    return {"runtime": "onnx-cpu", "latency": _ms(timings), "labels": labels, "confidence": probs}


def _torch_model() -> torch.nn.Module:
    from torchvision.models import efficientnet_b0

    checkpoint = torch.load(MODEL_DIR / "model.pt", map_location="cpu", weights_only=False)
    classes = checkpoint.get("classes") or json.loads((MODEL_DIR / "classes.json").read_text(encoding="utf-8"))
    model = efficientnet_b0(weights=None)
    model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(classes))
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model


def _torch_benchmark(images: list[Image.Image], device_name: str) -> dict:
    from kardon.agro.vision import preprocess, split_label
    from kardon.agro.labels_ru import localize_label
    from kardon.core.calibration import softmax

    device = torch.device(device_name)
    model = _torch_model().to(device)
    calibration = json.loads((MODEL_DIR / "calibration.json").read_text(encoding="utf-8"))
    temperature = float(calibration.get("temperature", 1.0))
    with torch.inference_mode():
        tensor = torch.from_numpy(np.concatenate([preprocess(image) for image in images])).to(device)
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats()
            torch.cuda.synchronize()
        started = time.perf_counter()
        logits = model(tensor).float().cpu().numpy()
        if device.type == "cuda":
            torch.cuda.synchronize()
        batch_ms = (time.perf_counter() - started) * 1000
        timings = []
        for image in images:
            single = torch.from_numpy(preprocess(image)).to(device)
            started = time.perf_counter()
            model(single)  # single-image latency measured below
            if device.type == "cuda":
                torch.cuda.synchronize()
            timings.append((time.perf_counter() - started) * 1000)
        labels, probs = [], []
        for row in logits:
            raw = softmax(np.asarray([row], dtype=np.float64), 1.0)[0]
            calibrated = softmax(np.log(np.clip(raw, 1e-12, 1.0))[None, :], temperature)[0]
            index = int(np.argmax(calibrated))
            crop, disease = localize_label(checkpoint_class(index), split_label)
            labels.append(f"{crop}:{disease}")
            probs.append(float(calibrated[index]))
    peak = torch.cuda.max_memory_allocated() / 1048576 if device.type == "cuda" else 0.0
    del model, tensor
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return {
        "runtime": f"torch-{device.type}",
        "latency": _ms(timings),
        "batch_latency_ms": round(batch_ms, 2),
        "batch_size": len(images),
        "peak_vram_mb": round(peak, 1),
        "labels": labels,
        "confidence": probs,
    }


_CHECKPOINT_CLASSES: list[str] = []


def checkpoint_class(index: int) -> str:
    return _CHECKPOINT_CLASSES[index]


def _ollama_embedding() -> dict:
    base = "http://127.0.0.1:11434"
    payload = json.dumps({
        "model": "qwen3-embedding:0.6b",
        "input": [
            "Поле №3, яровой пшенице требуется повторный осмотр после заморозков.",
            "Оборудование: трактор МТЗ-82, диагностика гидравлики и плановое ТО.",
        ],
        "truncate": True,
    }).encode("utf-8")
    request = urllib.request.Request(f"{base}/api/embed", data=payload, headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=120) as response:
        first = json.loads(response.read().decode("utf-8"))
    first_ms = (time.perf_counter() - started) * 1000
    timings = []
    for _ in range(3):
        request = urllib.request.Request(f"{base}/api/embed", data=payload, headers={"Content-Type": "application/json"})
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=120) as response:
            json.loads(response.read().decode("utf-8"))
        timings.append((time.perf_counter() - started) * 1000)
    try:
        with urllib.request.urlopen(f"{base}/api/ps", timeout=10) as response:
            ps = json.loads(response.read().decode("utf-8"))
    except Exception:
        ps = {}
    return {
        "runtime": "ollama",
        "model": "qwen3-embedding:0.6b",
        "dims": len(first.get("embeddings", [[]])[0]),
        "first_ms": round(first_ms, 2),
        "warm": _ms(timings),
        "loaded": [
            {"name": item.get("name"), "size_vram": item.get("size_vram", 0), "size": item.get("size", 0)}
            for item in ps.get("models", [])
        ],
    }


def main() -> int:
    global _CHECKPOINT_CLASSES
    checkpoint = torch.load(MODEL_DIR / "model.pt", map_location="cpu", weights_only=False)
    _CHECKPOINT_CLASSES = list(checkpoint.get("classes") or [])
    images = _samples()
    report: dict = {"samples": len(images), "model": str(MODEL_DIR.relative_to(ROOT))}
    report["onnx_cpu"] = _onnx_benchmark(images)
    report["torch_cpu"] = _torch_benchmark(images, "cpu")
    agreement = sum(a == b for a, b in zip(report["onnx_cpu"]["labels"], report["torch_cpu"]["labels"])) / len(images)
    report["torch_cpu"]["label_agreement_with_onnx"] = round(agreement, 3)
    if torch.cuda.is_available():
        report["torch_cuda"] = _torch_benchmark(images, "cuda")
        agreement = sum(a == b for a, b in zip(report["onnx_cpu"]["labels"], report["torch_cuda"]["labels"])) / len(images)
        report["torch_cuda"]["label_agreement_with_onnx"] = round(agreement, 3)
    report["ollama_embedding"] = _ollama_embedding()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
