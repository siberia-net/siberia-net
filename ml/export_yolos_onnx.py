"""Экспорт YOLOS-tiny (COCO, Apache-2.0) в ONNX для раздела «Объекты».

Продукт использует единый runtime onnxruntime (CPU/GPU) без torch.
Постобработка повторяет transformers: softmax по классам, отбрасывание
последнего N/A-класса, масштабирование относительных cxcywh в пиксели, NMS.

Запуск (нужны torch + transformers, один раз):
    .venv\\Scripts\\python.exe scripts\\export_yolos_onnx.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
OUT = ROOT / "models" / "yolos_tiny.onnx"
META = ROOT / "models" / "yolos_tiny.json"
MODEL_ID = "hustvl/yolos-tiny"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if OUT.exists() and META.exists() and not args.force:
        print("already exported:", OUT)
        return

    import torch
    from transformers import AutoModelForObjectDetection

    model = AutoModelForObjectDetection.from_pretrained(MODEL_ID).eval()

    class Wrapper(torch.nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner

        def forward(self, pixel_values):
            out = self.inner(pixel_values=pixel_values)
            return out.logits, out.pred_boxes

    wrapper = Wrapper(model).eval()
    dummy = torch.zeros(1, 3, 800, 1008)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with torch.no_grad():
        torch.onnx.export(
            wrapper,
            (dummy,),
            str(OUT),
            opset_version=17,
            input_names=["pixel_values"],
            output_names=["logits", "pred_boxes"],
            dynamic_axes={
                "pixel_values": {2: "height", 3: "width"},
                "logits": {1: "queries"},
                "pred_boxes": {1: "queries"},
            },
            do_constant_folding=True,
        )
    digest = sha256(OUT)
    # Веса могут уйти в .onnx.data; для раздачи удобнее один файл (<2 ГБ).
    try:
        import onnx

        model_proto = onnx.load(str(OUT))
        OUT.unlink()
        (OUT.parent / (OUT.name + ".data")).unlink(missing_ok=True)
        onnx.save_model(model_proto, str(OUT))
        digest = sha256(OUT)
    except Exception as exc:  # не критично: ORT читает и external data
        print("warn: could not embed external data:", exc)
    META.write_text(
        json.dumps(
            {
                "model_id": MODEL_ID,
                "license": "Apache-2.0",
                "onnx": OUT.name,
                "sha256": digest,
                "bytes": OUT.stat().st_size,
                "input": "pixel_values NCHW, ImageNet normalization, H/W multiple of 16",
                "outputs": ["logits", "pred_boxes"],
                "postprocess": "softmax, drop last class, cxcywh->xyxy, NMS",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("saved:", OUT, OUT.stat().st_size, "sha256:", digest)


if __name__ == "__main__":
    main()
