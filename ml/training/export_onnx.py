"""Export a trained checkpoint to ONNX for CPU inference.

Kept separate from training so a failed export never loses the checkpoint.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from torchvision.models import mobilenet_v3_small


def main() -> int:
    parser = argparse.ArgumentParser(description='Export PlantVillage model to ONNX')
    parser.add_argument(
        '--checkpoint',
        type=Path,
        default=Path('models/agro/plantvillage-mobilenetv3/model.pt'),
    )
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()

    payload = torch.load(args.checkpoint, map_location='cpu')
    classes = payload['classes']
    image_size = payload.get('image_size', 224)
    model = mobilenet_v3_small(weights=None)
    model.classifier[3] = torch.nn.Linear(model.classifier[3].in_features, len(classes))
    model.load_state_dict(payload['state_dict'])
    model.eval()

    target = args.out or args.checkpoint.with_name('model.onnx')
    dummy = torch.randn(1, 3, image_size, image_size)
    torch.onnx.export(
        model,
        dummy,
        target,
        input_names=['image'],
        output_names=['logits'],
        dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
        opset_version=17,
        dynamo=False,
    )
    (target.with_name('classes.json')).write_text(
        json.dumps(classes, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    print(f'onnx: {target} ({target.stat().st_size / 1048576:.1f} MB)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
