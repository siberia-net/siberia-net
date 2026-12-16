# requirements — что ставить

| Файл | Для чего |
|---|---|
| `requirements.txt` | базовое окружение legacy/приложения |
| `requirements-analyzer.txt` | backend: FastAPI, OCR, PDF, инференс |
| `requirements-runtime.txt` | компактный runtime продукта KARDON 3.0 для `.venv-prod` (без torch/pandas/streamlit/OpenCV; ≈0,34 ГБ) |
| `requirements-dev.txt` | тесты (`pytest`, `psutil`) |
| `requirements-gpu.txt` | CUDA-исполнение ONNX (необязательно) |
| `requirements-memory.txt` | локальная память и MCP |
| `requirements-lab.txt` | Detection Lab (torch, Streamlit) |
| `requirements-benchmark.txt` | бенчмарки моделей (torch, transformers) |
| `requirements-objects.txt` | объектный детектор (torch, transformers) |
| `requirements-swarm.txt` | только симуляция `research/swarm` |

Минимальный запуск продукта:

```powershell
python -m pip install -r requirements\requirements.txt -r requirements\requirements-analyzer.txt
```

Всё остальное — для обучения, экспериментов и исследований; в установщик
не входит.

## Окружения KARDON 3.0

- `.venv` — разработка/ML/исследования (torch+torchvision CUDA, pytest, playwright,
  scipy и др.; ≈5,8 ГБ на рабочем SSD `E:`). Используется для сборки, тестов и
  опционального GPU-батча.
- `.venv-prod` — компактный runtime продукта (≈0,34 ГБ):
  `uv venv --python 3.14 .venv-prod` и
  `uv pip install --python .venv-prod\Scripts\python.exe -r requirements\requirements-runtime.txt`.
  Проверен CPU-fallback диагностики, OCR и API без torch.
- Общий uv-кэш и TEMP — на `E:` (`E:\CACHE\uv`, `E:\KARDON_WORK\temp`);
  подробности — `docs/STORAGE_ARCHITECTURE.md`.
