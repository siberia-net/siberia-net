"""Compact runtime profiling for KARDON (no synthetic claims, real timings).

Run with a prepared KARDON_DATA_DIR/KARDON_RESULTS_DB:
    .venv\\Scripts\\python.exe tools\\profile_runtime.py
Prints a JSON report to stdout (and optional --out file).
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import psutil
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ms(seconds: float) -> float:
    return round(seconds * 1000.0, 2)


def _rss_mb() -> float:
    return round(psutil.Process().memory_info().rss / 1_048_576.0, 1)


def _subprocess_startup(label: str) -> dict:
    code = (
        "import time, json, psutil;"
        "t=time.perf_counter();"
        "from kardon.api.server import app;"
        "import_time=time.perf_counter()-t;"
        "print(json.dumps({'import_ms': round(import_time*1000,1),"
        "'rss_mb': round(psutil.Process().memory_info().rss/1048576,1),"
        "'routes': len(app.routes)}))"
    )
    started = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )
    wall = time.perf_counter() - started
    detail = json.loads(proc.stdout.strip().splitlines()[-1]) if proc.returncode == 0 else {}
    return {
        "label": label,
        "wall_ms": _ms(wall),
        **detail,
        "ok": proc.returncode == 0,
    }


def _leaf_latency(samples: int = 20) -> dict:
    from kardon.agro.vision import AgroVisionModel

    model_dir = ROOT / "models" / "agro" / "plantdoc-efficientnet-b0-clean"
    if not (model_dir / "model.onnx").exists():
        return {"available": False}
    test_root = ROOT / "data" / "agro" / "plantdoc" / "PlantDoc-Dataset-master" / "test"
    paths = sorted(
        path for path in test_root.rglob("*") if path.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    step = max(1, len(paths) // samples)
    chosen = paths[::step][:samples]
    images = []
    for path in chosen:
        with Image.open(path) as image:
            images.append(image.convert("RGB"))
    rss_before = _rss_mb()
    model = AgroVisionModel(model_dir / "model.onnx")
    timings = []
    started = time.perf_counter()
    for image in images:
        t0 = time.perf_counter()
        model.predict(image)
        timings.append((time.perf_counter() - t0) * 1000)
    total = time.perf_counter() - started
    rss_after = _rss_mb()
    ordered = sorted(timings)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    return {
        "available": True,
        "model": model.model_name,
        "temperature": model.temperature,
        "images": len(images),
        "warmup_included": False,
        "mean_ms": round(statistics.mean(timings), 2),
        "median_ms": round(statistics.median(timings), 2),
        "p95_ms": round(p95, 2),
        "total_ms": _ms(total),
        "rss_before_mb": rss_before,
        "rss_after_mb": rss_after,
        "rss_delta_mb": round(rss_after - rss_before, 1),
        "provider": "CPUExecutionProvider",
    }


def _frame_latency() -> dict:
    import numpy as np

    from kardon.vision.pipeline import analyze_image

    rng = np.random.default_rng(7)
    array = np.zeros((1080, 1920, 3), dtype=np.uint8)
    array[..., 1] = 120
    array[..., 0] = 70
    noise = rng.integers(-25, 25, size=(1080, 1920, 1), dtype=np.int16)
    array = np.clip(array.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    image = Image.fromarray(array)
    draw = ImageDraw.Draw(image)
    for i in range(0, 1920, 160):
        draw.rectangle((i, 0, i + 80, 1080), fill=(120, 96, 52))
    tmp = Path(os.environ.get("TEMP", ".")) / "kardon-profile-frame.jpg"
    image.save(tmp, quality=88)
    analyze_image(tmp, persist=False, vegetation_only=True, use_fire_smoke=False, use_fire_detector=False)
    timings = []
    for _ in range(3):
        t0 = time.perf_counter()
        analyze_image(tmp, persist=False, vegetation_only=True, use_fire_smoke=False, use_fire_detector=False)
        timings.append((time.perf_counter() - t0) * 1000)
    tmp.unlink(missing_ok=True)
    return {"size": "1920x1080 JPEG", "runs": len(timings), "median_ms": round(statistics.median(timings), 2), "runs_ms": [round(t, 2) for t in timings]}


def _api_latency() -> dict:
    from fastapi.testclient import TestClient

    from kardon.api.server import app

    client = TestClient(app)
    fields = client.get("/api/intelligence/fields").json()["items"]
    field_id = next((item["field_id"] for item in fields if item.get("kind") == "field" and not item.get("is_demo")), "")
    studies = client.get("/api/biolab/studies").json()["items"]
    study_id = studies[0]["id"] if studies else ""
    routes = [
        "/api/intelligence/overview",
        "/api/intelligence/queue",
        "/api/intelligence/fields",
        f"/api/intelligence/fields/{field_id}" if field_id else "/api/intelligence/fields",
        "/api/biolab/studies",
        f"/api/biolab/studies/{study_id}" if study_id else "/api/biolab/studies",
        f"/api/intelligence/reports/field/{field_id}.pdf" if field_id else "/api/health",
        f"/api/biolab/studies/{study_id}/report.pdf" if study_id else "/api/health",
    ]
    result = {}
    for route in routes:
        client.get(route)
        times = []
        status = 0
        for _ in range(3):
            t0 = time.perf_counter()
            response = client.get(route)
            times.append((time.perf_counter() - t0) * 1000)
            status = response.status_code
        result[route] = {"status": status, "median_ms": round(statistics.median(times), 2), "bytes": len(response.content)}
    return result


def _gpu() -> dict:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=15,
        )
        line = out.stdout.strip().splitlines()[0] if out.stdout.strip() else ""
        parts = [part.strip() for part in line.split(",")]
        return {"name": parts[0] if parts else "", "memory_used": parts[1] if len(parts) > 1 else "", "memory_total": parts[2] if len(parts) > 2 else "", "utilization": parts[3] if len(parts) > 3 else ""}
    except Exception as error:  # noqa: BLE001
        return {"error": error.__class__.__name__}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    report = {
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": sys.version.split()[0],
        "cpu": os.environ.get("PROCESSOR_IDENTIFIER", ""),
        "ram_total_gb": round(psutil.virtual_memory().total / 1_073_741_824, 1),
        "startup_cold": _subprocess_startup("first import in fresh process"),
        "startup_warm": _subprocess_startup("second fresh process (OS file cache warm)"),
        "leaf_inference": _leaf_latency(),
        "frame_vegetation": _frame_latency(),
        "api_and_reports": _api_latency(),
        "gpu_state_after": _gpu(),
        "notes": [
            "KARDON inference uses ONNX Runtime CPUExecutionProvider; VRAM is not allocated by leaf diagnosis.",
            "TestClient timings exclude browser rendering and network loopback.",
        ],
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
