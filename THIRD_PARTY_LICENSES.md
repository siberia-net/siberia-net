# Third-party components

## Models

| Model | License | Source |
|---|---|---|
| PyroVision RexNet1.0x / MobileNetV3 / ResNet | Apache-2.0 | huggingface.co/pyronear |
| ViT-B/16 fire/smoke | Apache-2.0 | huggingface.co/shawnmichael/vit-base-fire-smoke-detection-v6 |
| RetinaNet-R50-FPN (trained here) | BSD-3-Clause (torchvision) + CC0 D-Fire | this repository |
| YOLOS-tiny | Apache-2.0 | huggingface.co/hustvl/yolos-tiny |
| DPT-Large ADE20K (optional) | Apache-2.0 | huggingface.co/Intel/dpt-large-ade |

## Python packages

Runtime dependencies are listed in `requirements/requirements.txt`:
Streamlit, pandas, Pillow, NumPy, ONNX Runtime, fpdf2, requests, psutil,
Folium, streamlit-folium. Each package keeps its own license; see installed
metadata (`pip show <package>`).

Torch/torchvision are used only for model training/export and are not required
by the user distribution.
