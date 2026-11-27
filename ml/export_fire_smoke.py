"""Экспорт ViT 4-class fire/smoke в ONNX и проверка SHA-256.

Требует optional benchmark зависимости:
  uv pip install --python .venv\\Scripts\\python.exe -r requirements-benchmark.txt

Usage:
  python scripts/export_fire_smoke.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

from vision import model_registry  # noqa: E402


def main() -> int:
    registry = model_registry.load_registry()
    entry = model_registry.get_model(registry["default_fire_smoke_model_id"])
    target = model_registry.model_path(entry)
    if target.exists():
        actual = model_registry.sha256_file(target)
        if actual == entry["weights_sha256"]:
            print(f"already present and verified: {target}")
            return 0
        print(f"hash mismatch, re-exporting: {target}")

    import torch
    from transformers import AutoModelForImageClassification

    model_id = entry["source_url"].rsplit("/", 1)[-1]
    print(f"loading {model_id}")
    model = AutoModelForImageClassification.from_pretrained(model_id).eval()

    class Wrapper(torch.nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner

        def forward(self, pixel_values):
            return self.inner(pixel_values=pixel_values).logits

    wrapper = Wrapper(model).eval()
    dummy = torch.randn(1, 3, 224, 224)
    target.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        wrapper,
        dummy,
        str(target),
        input_names=["pixel_values"],
        output_names=["logits"],
        opset_version=17,
        do_constant_folding=True,
        dynamo=False,
    )
    actual = model_registry.sha256_file(target)
    print(f"exported {target} ({target.stat().st_size} bytes), sha256={actual}")
    if actual != entry["weights_sha256"]:
        print(
            "WARNING: hash differs from registry. ONNX export depends on torch "
            "version; update models/registry.json if this export is intentional.",
            file=sys.stderr,
        )
        return 2
    print("hash matches registry")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
