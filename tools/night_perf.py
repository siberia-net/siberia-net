"""Night queue: cheap performance probes for planner and ONNX inference."""

from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.agro.demo import make_demo_field
from kardon.agro.planner import plan_field


def _vision_probe() -> dict[str, object] | None:
    model_path = ROOT / 'models' / 'agro' / 'plantvillage-mobilenetv3' / 'model.onnx'
    sample_dir = ROOT / 'data' / 'agro' / 'plantvillage' / 'raw' / 'color'
    if not model_path.exists() or not sample_dir.exists():
        return None
    samples = list(sample_dir.rglob('*.JPG'))[:10]
    if not samples:
        return None
    from PIL import Image

    from kardon.agro.vision import AgroVisionModel

    model = AgroVisionModel(model_path)
    with Image.open(samples[0]) as image:
        model.predict(image)  # warm up session before timing
    timings: list[float] = []
    for path in samples:
        with Image.open(path) as image:
            started = time.perf_counter()
            model.predict(image)
            timings.append((time.perf_counter() - started) * 1000)
    timings.sort()
    return {
        'images': len(timings),
        'median_ms': round(statistics.median(timings), 1),
        'p95_ms': round(timings[min(len(timings) - 1, int(len(timings) * 0.95))], 1),
        'model': model_path.name,
    }


def main() -> int:
    field = make_demo_field(seed=7)
    plan_ms: list[float] = []
    for offset in range(5):
        started = time.perf_counter()
        plan_field(
            field.sectors, field.findings, field.rules, field.fleet, seed=7 + offset
        )
        plan_ms.append((time.perf_counter() - started) * 1000)
    plan_ms.sort()
    payload = {
        'planner': {
            'runs': len(plan_ms),
            'median_ms': round(statistics.median(plan_ms), 1),
            'p95_ms': round(plan_ms[-1], 1),
            'sectors': len(field.sectors),
        },
        'vision': _vision_probe(),
    }
    target = ROOT / 'logs' / 'night'
    target.mkdir(parents=True, exist_ok=True)
    path = target / f'perf-{date.today().isoformat()}.json'
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
