"""Export the LR-ASPP candidate to ONNX, verify parity and measure ORT latency.

Research-only. Writes only under the requested temp export directory; it never
touches models/candidates used by the web runtime.

Example:
  .venv-gpu\\Scripts\\python.exe ml/experiments/vegann/export_onnx_lraspp.py
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import Frames  # noqa: E402
from train import ROOT  # noqa: E402
from train_lraspp import build_model  # noqa: E402

DEFAULT_RUN = r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run"
DEFAULT_OUT = r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-export"


def percentile_latency(session: ort.InferenceSession, tensor: np.ndarray, frames: int = 30) -> dict:
    for _ in range(5):
        session.run(None, {"pixels": tensor})
    samples_ms: list[float] = []
    for _ in range(frames):
        started = time.perf_counter()
        session.run(None, {"pixels": tensor})
        samples_ms.append((time.perf_counter() - started) * 1000)
    values = np.asarray(samples_ms)
    return {
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "mean_ms": float(values.mean()),
        "frames": frames,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=DEFAULT_RUN)
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()
    run = Path(args.run)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "vegetation_lraspp.onnx"

    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    test_rows = [row for row in rows if row["split"] == "test"]
    samples = [Frames([row])[0][0] for row in test_rows[:3]]
    batch = torch.stack(samples)

    checkpoint = torch.load(run / "best.pt", map_location="cpu", weights_only=False)
    model = build_model(pretrained=False)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    dummy = torch.randn(1, 3, 512, 512)
    torch.onnx.export(
        model,
        dummy,
        target,
        opset_version=17,
        input_names=["pixels"],
        output_names=["logits"],
        dynamic_axes={"pixels": {0: "batch"}, "logits": {0: "batch"}},
        dynamo=False,
    )
    onnx.checker.check_model(onnx.load(target))

    with torch.no_grad():
        reference = model(batch)["out"].numpy()
    cpu = ort.InferenceSession(str(target), providers=["CPUExecutionProvider"])
    exported = cpu.run(None, {"pixels": batch.numpy()})[0]
    max_diff = float(np.abs(reference - exported).max())
    mean_diff = float(np.abs(reference - exported).mean())

    providers = ort.get_available_providers()
    one = dummy.numpy()
    report = {
        "file": str(target),
        "bytes": target.stat().st_size,
        "sha256": None,
        "opset": 17,
        "input": "1x3x512x512",
        "checkpoint_epoch": checkpoint.get("epoch"),
        "parity_samples": len(samples),
        "max_abs_diff_torch_onnx": max_diff,
        "mean_abs_diff_torch_onnx": mean_diff,
        "providers_available": providers,
        "cpu": percentile_latency(cpu, one),
    }

    import hashlib
    report["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()

    if "CUDAExecutionProvider" in providers:
        try:
            gpu = ort.InferenceSession(
                str(target), providers=["CUDAExecutionProvider", "CPUExecutionProvider"]
            )
            if gpu.get_providers()[0] == "CUDAExecutionProvider":
                report["gpu_provider"] = "CUDAExecutionProvider"
                report["gpu"] = percentile_latency(gpu, one)
            else:
                report["gpu_provider"] = f"fallback:{gpu.get_providers()[0]}"
        except Exception as error:  # pragma: no cover - environment dependent
            report["gpu_provider"] = f"unavailable: {error}"

    (out / "export-report-lraspp.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
