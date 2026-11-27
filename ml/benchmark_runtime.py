"""Сравнение CPU/GPU latency и памяти для ONNX-моделей продукта.

Скрипт запускается в том окружении, чей runtime нужно измерить:
  .venv\\Scripts\\python.exe      scripts\\benchmark_runtime.py --label cpu
  .venv-gpu\\Scripts\\python.exe  scripts\\benchmark_runtime.py --label gpu

Ничего не «заявляет»: пишет фактический провайдер сессии, медиану/среднее
latency, RSS процесса и занятую память GPU (nvidia-smi), если она доступна.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

RESULTS = ROOT / "benchmarks" / "results"
IMAGE = ROOT / "data" / "benchmark" / "openfire" / "val_0001.jpg"
IMAGE2 = ROOT / "data" / "benchmark" / "dfire_4class" / "1_WEB10435.jpg"


def gpu_memory_mb() -> int | None:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True,
            timeout=10,
        )
        return int(out.strip().splitlines()[0])
    except Exception:
        return None


def measure(fn, image, repeats: int) -> dict:
    import psutil

    process = psutil.Process()
    fn(image)  # прогрев
    rss_before = process.memory_info().rss
    gpu_before = gpu_memory_mb()
    timings = []
    for _ in range(repeats):
        started = time.perf_counter()
        fn(image)
        timings.append((time.perf_counter() - started) * 1000)
    rss_after = process.memory_info().rss
    gpu_after = gpu_memory_mb()
    return {
        "repeats": repeats,
        "mean_ms": round(statistics.mean(timings), 1),
        "median_ms": round(statistics.median(timings), 1),
        "min_ms": round(min(timings), 1),
        "max_ms": round(max(timings), 1),
        "rss_delta_mb": round((rss_after - rss_before) / 1_048_576, 1),
        "gpu_used_mb": gpu_after,
        "gpu_delta_mb": (
            gpu_after - gpu_before if gpu_after is not None and gpu_before is not None else None
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="cpu")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--components", default="baseline,vit,detector,seg,yolos")
    parser.add_argument("--image", default=str(IMAGE))
    args = parser.parse_args()
    wanted = {c.strip() for c in args.components.split(",") if c.strip()}

    from PIL import Image

    path = Path(args.image).resolve()
    if not path.exists():
        path = IMAGE2.resolve()
    image = Image.open(path).convert("RGB")
    results: dict[str, dict] = {}

    if "baseline" in wanted:
        try:
            from vision.classifier import load_classifier

            clf, err = load_classifier(None)
            if clf is not None:
                results["baseline"] = {
                    "model_id": clf.info()["model_id"],
                    "providers": clf.session.get_providers(),
                    **measure(lambda im: clf.predict(im), image, args.repeats),
                }
            else:
                results["baseline"] = {"error": err}
        except Exception as exc:
            results["baseline"] = {"error": f"{exc.__class__.__name__}: {exc}"}

    if "vit" in wanted:
        try:
            from vision.fire_smoke import load_fire_smoke

            clf, err = load_fire_smoke()
            if clf is not None:
                results["vit_fire_smoke"] = {
                    "model_id": clf.info()["model_id"],
                    "providers": clf.session.get_providers(),
                    **measure(lambda im: clf.predict(im), image, args.repeats),
                }
            else:
                results["vit_fire_smoke"] = {"error": err}
        except Exception as exc:
            results["vit_fire_smoke"] = {"error": f"{exc.__class__.__name__}: {exc}"}

    if "detector" in wanted:
        try:
            from vision.fire_detector import load_fire_detector

            det, err = load_fire_detector()
            if det is not None:
                results["dfire_detector"] = {
                    "model_id": det.info()["model_id"],
                    "providers": det.session.get_providers(),
                    **measure(lambda im: det.detect(im), image, args.repeats),
                }
            else:
                results["dfire_detector"] = {"error": err}
        except Exception as exc:
            results["dfire_detector"] = {"error": f"{exc.__class__.__name__}: {exc}"}

    if "seg" in wanted:
        try:
            from vision.segmentation import load_segmenter

            seg, err = load_segmenter()
            if seg is not None:
                results["vegetation_segmentation"] = {
                    "model_id": seg.info()["model_id"],
                    "providers": seg.session.get_providers(),
                    **measure(lambda im: seg.predict(im), image, max(2, args.repeats // 2)),
                }
            else:
                results["vegetation_segmentation"] = {"error": err}
        except Exception as exc:
            results["vegetation_segmentation"] = {"error": f"{exc.__class__.__name__}: {exc}"}

    if "yolos" in wanted:
        try:
            from lab.detector import load_detector

            lab = load_detector("yolos-tiny", 0.5)
            info = lab.info()
            results["yolos_objects"] = {
                "model_id": info.get("model_id", "hustvl/yolos-tiny"),
                "runtime": info.get("runtime", "unknown"),
                "providers": info.get("providers", []),
                **measure(lambda im: lab.predict(im), image, max(2, args.repeats // 2)),
            }
        except Exception as exc:
            results["yolos_objects"] = {"error": f"{exc.__class__.__name__}: {exc}"}

    try:
        import onnxruntime as ort

        ort_version = ort.__version__
        ort_providers = ort.get_available_providers()
    except Exception:
        ort_version, ort_providers = None, []
    try:
        import torch

        torch_version = torch.__version__
        torch_cuda = bool(torch.cuda.is_available())
        gpu_name = torch.cuda.get_device_name(0) if torch_cuda else None
    except Exception:
        torch_version, torch_cuda, gpu_name = None, False, None
    if not gpu_name:
        try:
            gpu_name = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                text=True,
                timeout=10,
            ).strip().splitlines()[0]
        except Exception:
            gpu_name = None
    cuda_available = bool(torch_cuda or "CUDAExecutionProvider" in ort_providers)

    payload = {
        "label": args.label,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "image": str(path.relative_to(ROOT)).replace("\\", "/") if path.is_relative_to(ROOT) else str(path),
        "image_size": list(image.size),
        "system": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu": platform.processor(),
            "ort": ort_version,
            "ort_providers": ort_providers,
            "torch": torch_version,
            "cuda_available": cuda_available,
            "gpu": gpu_name,
        },
        "components": results,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"runtime-{args.label}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print("saved:", out)


if __name__ == "__main__":
    main()
