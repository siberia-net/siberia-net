# Архитектура Kardon

## 1. Структура

```text
app/
  app/ui/            Streamlit-интерфейс и карта
  app/vision/        ML-пайплайн, ONNX-инференс, аннотация
  app/reports/       PDF
  schemas.py     контракт результата
  storage.py     SQLite анализов

ml/              обучение, оценка, экспорт ONNX
tools/           установка, загрузка весов, сборка ZIP
models/          веса и registry.json (вне Git)
data/            результаты, загрузки, маски (вне Git)
docs/            пользовательская и техническая документация
docs/internal/   история решений и исследований
progress/        статус, задачи, changelog, решения, логи
development_tools/
  memory/        SQLite + FTS5 + sqlite-vec, MCP
  instructions/  правила разработки
  local/         БД памяти и личные данные (вне Git)
tests/           pytest
```

## 2. Поток анализа

```text
Фото
  → app/vision/pipeline.py
      ├─ classifier.py       PyroVision wildfire
      ├─ fire_smoke.py       ViT 4-class (+ temperature scaling)
      ├─ fire_detector.py    RetinaNet bbox fire/smoke
      ├─ segmentation.py     DPT-Large маска растительности (опционально)
      ├─ vegetation.py       ExG / VARI / GLI
      └─ quality.py          резкость, контраст, экспозиция
  → aggregation.py           FrameAnalysis
  → app/storage.py           data/results.db
  → app/ui/                  карточка, PDF/JSON/CSV, архив
```

Классификатор оценивает кадр целиком. Рамки строит отдельный детектор; они не
меняют категорию классификатора. Неуверенный результат помечается `uncertain`.

## 3. Контракт результата

`app/schemas.py`:

- `FrameAnalysis` — единый результат: категория, уверенность, компоненты,
  детекции, растительность, качество, ограничения;
- `ModelInfo` — модель, версия, fingerprint, лицензия, runtime;
- `Detection` — реальные координаты bbox;
- `DefectReport` — совместимый контракт брифа, создаётся только при наличии
  координат.

`analysis_config_key` учитывает модели, SHA-256 весов, пороги, температуру и
препроцессинг, поэтому смена конфигурации не переиспользует старый результат.

## 4. Модели и runtime

| Компонент | Модель | Формат |
|---|---|---|
| wildfire | PyroVision RexNet1.0x | ONNX |
| fire/smoke классы | ViT-B/16, T=1.7 | ONNX |
| рамки fire/smoke | RetinaNet-R50-FPN | ONNX |
| растительность | DPT-Large ADE20K | ONNX |
| объекты | YOLOS-tiny | ONNX |

`app/vision/runtime.py` выбирает `CUDAExecutionProvider` при наличии
`onnxruntime-gpu`, иначе CPU; на Windows вызывает `ort.preload_dlls()`.
`KARDON_DEVICE=cpu (SIBERIA_DEVICE поддерживается)` принудительно включает CPU. Модели загружаются лениво.

## 5. Хранение

- `data/results.db` — анализы, payload JSON, индексы, detections.
- `data/uploads`, `data/annotated`, `data/masks`, `data/reports` — локальные
  файлы.
- SQLite-память разработки — `development_tools/local/siberia.db`; в Git не
  попадает.
- `progress/` — общий статус и решения; индексируется локальным RAG.

## 6. Интерфейс

Четыре раздела: Обзор, Анализ, Объекты, Архив. Отчёты встроены в результат и
архив. Технические поля скрыты в «Технических сведениях».

## 7. Границы

Только гражданский офлайн-анализ кадров. Нет управления БПЛА, роевой логики,
телеметрии и трекинга людей/транспорта. Карта использует интернет-подложку.
