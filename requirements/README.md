# requirements — что ставить

| Файл | Для чего |
|---|---|
| `requirements.txt` | базовое окружение приложения |
| `requirements-analyzer.txt` | backend: FastAPI, OCR, PDF, инференс |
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
