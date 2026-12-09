# Архитектура Kardon

## 1. Структура

```text
app/
  app/ui/            Streamlit-интерфейс и карта
  app/vision/        ML-пайплайн, ONNX-инференс, аннотация
  app/reports/       PDF
  schemas.py     контракт результата
  storage.py     SQLite анализов
  workspace.py   проекты, серии, проверки, разметка и версии
  annotation_studio.py  валидация, отрисовка и экспорт пометок
  organization.py       профиль организации и логотип
  plugins.py            декларативные расширения и безопасный CSV-экспорт
  diagnostics.py        снимок состояния, бэкап, support bundle
  culling.py            дубли, резкость, экспозиция
  search.py             локальный естественный поиск
  product_api.py        продуктовые HTTP-маршруты
  documents.py          приём сканов, OCR, реквизиты и страницы
  hybrid_search.py      FTS5 + sqlite-vec + эмбеддинги, RRF
  annotation_io.py      COCO, YOLO, CVAT, Label Studio
  report_templates.py   шаблоны отчётов, Typst и встроенный PDF
  model_registry.py     каталог моделей, SHA-256 и VRAM
  intelligence_api.py   HTTP-маршруты новых возможностей

frontend/         React + TypeScript + Vite, VirtualGrid, разметка, PWA
desktop/          Tauri 2 + Rust: окно, sidecar, супервизор, SHA-256

ml/              обучение, оценка, экспорт ONNX
tools/           установка, загрузка весов, сборка ZIP
models/          веса и registry.json (вне Git)
data/            результаты, загрузки, маски (вне Git)
docs/            пользовательская и техническая документация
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

Рабочее пространство:

```text
Проект → Серия → кадры → очередь → FrameAnalysis
  → проверка находок (finding_reviews, review_history)
  → разметка (annotations, annotation_versions) → PNG/PDF/JSON
  → отчёт (data/reports/RPT-*) → PDF/CSV/JSON/ZIP + Ed25519
  → история отчётов и сравнение состава
```

Разметка хранит нормализованные координаты (0..1) и не изменяет исходный кадр.
Плагины — только декларативные манифесты с явными разрешениями; сервер
выполняет лишь встроенные обработчики. PWA кэширует оболочку и сохранённые PDF,
но не анализирует новые изображения без локального backend.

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


## KARDON 1.3 — оболочка, обновления и расширения

- `app/version.py` — единый источник версии; `tools/sync_version.py` обновляет
  frontend, Cargo, Tauri, lock-файлы и pyproject.
- `frontend/src/styles-app.css` — дизайн-токены и оболочка приложения.
- `frontend/src/lib/i18n.ts` — русская и английская локализация оболочки.
- `frontend/src/lib/updater.ts` — Tauri Updater, backup, прогресс, перезапуск.
- `desktop/src-tauri/capabilities/default.json` — IPC только для localhost.
- `desktop/src-tauri/windows/hooks.nsh` — остановка desktop и sidecar до замены.
- `app/pdf_diff.py` — PDFium + pypdf, без AGPL PyMuPDF.
- `app/wasm_plugins.py` — Wasmtime, fuel, память, запрет импортов.
- `app/delta.py` — content-addressed резервные копии.
- `app/fts.py` — SQLite FTS5 по отчётам и разметке.
- `desktop/build_portable.ps1` — переносимая сборка.
- `.github/workflows/release.yml` — сборка, подпись, latest.json, draft release.

Поток обновления: проверка latest.json → проверка версии → резервная копия →
остановка backend → скачивание → проверка minisign → NSIS → перезапуск.
