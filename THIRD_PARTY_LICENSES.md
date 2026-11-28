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
Folium, streamlit-folium, FastAPI, Uvicorn, python-multipart. Each package
keeps its own license; see installed metadata (`pip show <package>`).

Torch/torchvision are used only for model training/export and are not required
by the user distribution.

## Web frontend

| Component | License |
|---|---|
| React / React DOM | MIT |
| Three.js | MIT |
| @react-three/fiber | MIT |
| GSAP + ScrollTrigger | GreenSock Standard License (free for this use; not MIT) |
| Lenis | MIT |
| Vite / TypeScript | MIT / Apache-2.0 |

The built frontend is in `web/static`; npm sources and the lockfile are in
`frontend/`.

## Fonts

| Font | License |
|---|---|
| IBM Plex Sans / IBM Plex Mono | SIL Open Font License 1.1 |
| Golos Text | SIL Open Font License 1.1 |

Subset WOFF2 files and the OFL text are in `web/static/fonts/`.
