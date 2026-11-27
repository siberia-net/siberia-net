"""Скачивание и экспорт семантической сегментации растительности в ONNX.

Модель: Intel/dpt-large-ade (ADE20K, 150 классов, лицензия Apache-2.0).
Экспорт выполняется один раз в ML-окружении (нужны torch + transformers):

    .venv-ml\\Scripts\\python.exe scripts\\fetch_segmentation_model.py

Продукт затем использует только onnxruntime + файл models/dpt_large_ade20k.onnx.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "models" / "dpt_large_ade20k.onnx"
META = ROOT / "models" / "dpt_large_ade20k.json"
LOCAL_DIR = ROOT / "models" / "dpt_src"
MODEL_ID = "Intel/dpt-large-ade"
SIZE = 480


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def export() -> None:
    import torch
    from transformers import DPTForSemanticSegmentation

    source = str(LOCAL_DIR) if (LOCAL_DIR / "config.json").exists() else MODEL_ID
    model = DPTForSemanticSegmentation.from_pretrained(source).eval()
    dummy = torch.zeros(1, 3, SIZE, SIZE)

    class Wrapper(torch.nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner

        def forward(self, pixel_values):
            return self.inner(pixel_values=pixel_values).logits

    wrapper = Wrapper(model).eval()
    with torch.no_grad():
        OUT.parent.mkdir(parents=True, exist_ok=True)
        torch.onnx.export(
            wrapper,
            (dummy,),
            str(OUT),
            opset_version=17,
            input_names=["pixel_values"],
            output_names=["logits"],
            do_constant_folding=True,
        )
    # Веса могут уйти в .onnx.data; для раздачи удобнее один файл (<2 ГБ).
    try:
        import onnx

        proto = onnx.load(str(OUT))
        OUT.unlink()
        (OUT.parent / (OUT.name + ".data")).unlink(missing_ok=True)
        onnx.save_model(proto, str(OUT))
    except Exception as exc:
        print("warn: external data not embedded:", exc)
    digest = sha256(OUT)
    META.write_text(
        json.dumps(
            {
                "model_id": MODEL_ID,
                "license": "Apache-2.0",
                "input_size": SIZE,
                "classes": 150,
                "onnx": OUT.name,
                "sha256": digest,
                "bytes": OUT.stat().st_size,
                "vegetation_ids": {
                    "4": "tree",
                    "9": "grass",
                    "17": "plant",
                    "66": "flower",
                    "72": "palm",
                },
                "note": "ADE20K semantic segmentation; не NDVI и не агродиагноз",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("saved:", OUT, OUT.stat().st_size, "sha256:", digest)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="только проверить файл")
    args = parser.parse_args()
    if args.check:
        print(json.dumps({"exists": OUT.exists(), "sha256": sha256(OUT) if OUT.exists() else None}))
        return
    export()


if __name__ == "__main__":
    main()
