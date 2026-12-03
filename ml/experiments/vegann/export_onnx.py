"""Export the trained vegetation segmenter to ONNX and verify parity.

Research-only. Produces the candidate files under models/candidates/ only when
the caller copies them there explicitly.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from torch import nn
from torchvision.models.segmentation import deeplabv3_mobilenet_v3_large


def build_model() -> nn.Module:
    model = deeplabv3_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=21, aux_loss=True)
    model.classifier[4] = nn.Conv2d(256, 1, kernel_size=1)
    model.aux_classifier[4] = nn.Conv2d(10, 1, kernel_size=1)
    return model


def latency(session: ort.InferenceSession, tensor: np.ndarray, frames: int = 20) -> float:
    for _ in range(3):
        session.run(None, {"pixels": tensor})
    started = time.perf_counter()
    for _ in range(frames):
        session.run(None, {"pixels": tensor})
    return (time.perf_counter() - started) / frames * 1000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-run")
    parser.add_argument("--out", default=r"C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-run")
    args = parser.parse_args()
    run = Path(args.run)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "vegetation_deeplabv3.onnx"

    checkpoint = torch.load(run / "best.pt", map_location="cpu", weights_only=False)
    model = build_model()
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
        reference = model(dummy)["out"].numpy()
    cpu = ort.InferenceSession(str(target), providers=["CPUExecutionProvider"])
    exported = cpu.run(None, {"pixels": dummy.numpy()})[0]
    max_diff = float(np.abs(reference - exported).max())

    providers = ort.get_available_providers()
    cpu_ms = latency(cpu, dummy.numpy())
    report = {
        "file": target.name,
        "bytes": target.stat().st_size,
        "opset": 17,
        "input": "1x3x512x512",
        "max_abs_diff_torch_onnx": max_diff,
        "providers_available": providers,
        "cpu_ms_per_frame": cpu_ms,
    }
    if "CUDAExecutionProvider" in providers:
        gpu = ort.InferenceSession(str(target), providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
        report["gpu_provider"] = gpu.get_providers()[0]
        report["gpu_ms_per_frame"] = latency(gpu, dummy.numpy())
    (out / "export-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
