# Карта проекта

```text
START.bat                  запуск приложения (Windows)
app/ui/                    Streamlit: обзор, анализ, объекты, архив
app/vision/                ML-пайплайн и ONNX-инференс
app/reports/               PDF
app/schemas.py             FrameAnalysis, Detection, ModelInfo
app/storage.py             SQLite анализов
ml/                        train_*, benchmark_*, export_*, prepare_*
tools/                     tools/setup.ps1, fetch_model.py, build_user_zip.py
models/                    веса и registry.json
docs/                      USER_GUIDE, ARCHITECTURE, ML_GUIDE, DEVELOPMENT_LOG
docs/internal/             CONCEPT, VISION, TEAM, REQUIREMENTS, RESEARCH
progress/                  STATUS, TASKS, CHANGELOG, DECISIONS, logs
development_tools/         memory, instructions, local (вне Git)
tests/                     pytest
```

Точки входа:

- приложение: `app/ui/app.py`, `START.bat`;
- анализ: `app/vision/pipeline.py::analyze_image`;
- детектор: `app/vision/fire_detector.py`;
- сегментация: `app/vision/segmentation.py`;
- объекты: `app/lab/detector.py`;
- отчёт: `app/reports/pdf.py`;
- память: `development_tools/memory/server.py` (MCP).
