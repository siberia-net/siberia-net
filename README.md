# Сеть Сибирь — гражданский офлайн-анализ изображений

Локальный прототип для гражданского анализа экологических и сельскохозяйственных
изображений: вероятность wildfire, индексная оценка растительности, PDF-отчёт.
Плюс постоянная память проекта (SQLite + FTS5 + sqlite-vec + Ollama) и
MCP-сервер для OpenCode.

> **Границы.** Только офлайн-анализ кадров. Нет управления БПЛА, роевой логики,
> телеметрии и трекинга людей/транспорта. Исходная концепция диспетчера дронов
> зафиксирована в `docs/CONCEPT.md` как бриф и **не реализована**.

## Статус

| Блок | Состояние |
|---|---|
| Документация (13 файлов + AGENTS/README/CHANGELOG) | готово |
| Память SQLite + FTS5 + векторы + Ollama | работает, проверено |
| Гибридный поиск (BM25 + KNN + путь/символ, RRF) | работает |
| MCP-сервер в OpenCode | `✓ siberia connected` |
| Инкрементальная индексация, дедупликация, checkpoints | работает |
| Прототип: загрузка → анализ → PDF | работает, проверено в браузере |
| UI SIBERIA / NET: Обзор, Анализ, Объекты, Архив | работает, 1920/1366 |
| DEMO-карта: 5 маркеров, статусы, выбор области | работает |
| ML-модель wildfire (PyroVision, Apache-2.0) | работает; классификация кадра |
| Детектор огня/дыма (RetinaNet, D-Fire) | **работает**: реальные bbox; AP50 fire 0.68 / smoke 0.80 held-out |
| Семантика растительности (DPT-Large, ADE20K) | опционально; маска + доля кадра |
| GPU-режим (CUDA 13) | проверен: ViT 9.4x, детектор 7.4x, DPT 10.4x быстрее CPU |
| Переносимость | проверена на Windows; Linux/macOS-скрипты не тестировались |
| Model Registry: 8 ONNX-моделей | работает, SHA-256 проверка |
| 4-class fire/smoke (ViT ONNX) | работает: none/fire/smoke/both, `uncertain` |
| Калибровка ViT | temperature scaling T=1.7; ECE 0.395→0.224 |
| Benchmark OpenFire + аэро + D-Fire + multi-label | 73 + 60 + 80 + 80 |
| Detection Lab (COCO, отдельно) | YOLOS-tiny/small, реальные bbox |
| Раздел «Объекты» | в главном меню, изолирован от БД/карты |
| Скачивание PDF/JSON/CSV/аннотации | проверено в браузере |
| Uncertainty / Quality / Components | работает, эвристика |
| Детектор fire/smoke из брифа | **отклонён** (непригоден, AGPL) |
| Grounding DINO и старые детекторы | отклонены (итерации 04-05) |
| Git-репозиторий | локальный, feature-ветка |

## Быстрый старт

Windows (PowerShell), из корня проекта:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.\start.ps1
```

Linux/macOS:

```bash
./setup.sh --objects
./start.sh
```

`setup.ps1` создаёт `.venv`, ставит зависимости, скачивает PyroVision-веса,
экспортирует ViT и YOLOS в ONNX, готовит демо-кадры. Ollama, MCP и память
**не обязательны** для работы интерфейса — они ставятся флагами `-WithMemory`.

GPU-режим (NVIDIA, отдельное окружение, CUDA 13 + cuDNN 9 из pip):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu
.\start.ps1 -Gpu
```

Ручная установка:

```powershell
uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
uv pip install --python .venv\Scripts\python.exe -r requirements-objects.txt
.venv\Scripts\python.exe scripts\fetch_model.py --all
.venv\Scripts\python.exe scripts\export_fire_smoke.py
.venv\Scripts\python.exe scripts\export_yolos_onnx.py
.venv\Scripts\streamlit.exe run ui\app.py
```

Опционально:

```powershell
# семантическая сегментация растительности (DPT-Large, Apache-2.0, ~1.3 ГБ)
.venv\Scripts\python.exe scripts\fetch_segmentation_model.py

# детектор огня/дыма: данные + обучение на GPU (D-Fire, CC0)
.venv\Scripts\python.exe scripts\prepare_dfire_det.py --download
.venv-ml\Scripts\python.exe scripts\train_dfire_detector.py --epochs 20
```

Команды ML-экспериментов и метрики: `docs/ML_EXPERIMENTS.md`.

## Что умеет прототип

1. **Обзор:** демонстрационная карта Сибири (Esri/OSM), 5 синтетических
   маркеров со статусами, последние результаты, компактная сводка.
2. **Анализ:** загрузка фотографии, заключение человеческим языком, признаки
   огня/дыма, оригинал и результат, PDF/JSON, сохранение в архив.
3. **Объекты:** независимый анализ наземной фотографии (person/car/truck/bus/
   motorcycle/bicycle), реальные рамки, категории, скачивание результата.
4. **Архив:** поиск, фильтр по заключению, просмотр, PDF/JSON/CSV.

Отчёты встроены в результат и архив — отдельной страницы нет.

Локализация очага есть, но это **учебный детектор**: AP50 fire 0.68 на небольшом
held-out PublicDataset (39 fire-боксов), FPR@0.5 6.5%; рамки не являются
подтверждением пожара. Нет видео, управления техникой и реальной телеметрии.
Состояния на карте — только DEMO.

## Скриншоты

| 1920×1080 | 1366×768 |
|---|---|
| ![Обзор](docs/screenshots/15-overview-1920.png) | ![Обзор 1366](docs/screenshots/19-overview-1366.png) |
| ![Анализ](docs/screenshots/16-analysis-1920.png) | ![Объекты 1366](docs/screenshots/20-objects-1366.png) |
| ![Объекты](docs/screenshots/17-objects-1920.png) | |
| ![Архив](docs/screenshots/18-archive-1920.png) | |

Детектор и семантика (итерация 07):
[анализ с рамками 1920](docs/screenshots/21-analysis-fire-1920.png) ·
[области 1920](docs/screenshots/22-analysis-detections-1920.png) ·
[маска растительности](docs/screenshots/23-vegetation-semantic-1920.png) ·
[анализ 1366](docs/screenshots/24-analysis-fire-1366.png) ·
[архив](docs/screenshots/26-archive-detections-1920.png) ·
[объекты ONNX](docs/screenshots/27-objects-onnx-1920.png).

PDF: [страница 1](docs/screenshots/08-report-page1.png) ·
[страница 2](docs/screenshots/09-report-page2.png) ·
[PDF fire/smoke](docs/screenshots/12-pdf-fire-smoke.png).

## Память проекта

Markdown и Git — источник истины. SQLite — поисковый индекс и рабочая память.

```powershell
.venv\Scripts\python.exe -m memory.cli status
.venv\Scripts\python.exe -m memory.cli search "гибридный поиск RRF"
.venv\Scripts\python.exe -m memory.cli save --kind decision --title "..." --body "..." --status APPROVED
.venv\Scripts\python.exe -m memory.cli checkpoint --goal "..." --work-done "..." --next "..."
```

База: `.memory/siberia.db` (вне Git). Модель эмбеддингов: `qwen3-embedding:0.6b`,
1024 измерения. При недоступной Ollama поиск деградирует до FTS5 и помечает
ответ `degraded=true`.

### MCP

MCP — вспомогательный инструмент разработки, не требование продукта.
Шаблон: `opencode.example.json` (замените `<PROJECT>` на путь к репозиторию и
сохраните как `opencode.json`; локальный `opencode.json` не коммитится).

```jsonc
{
  "mcp": {
    "servers": {
      "siberia": {
        "type": "local",
        "command": ["<PROJECT>/.venv/Scripts/python.exe", "-m", "memory.server"],
        "cwd": "<PROJECT>",
        "environment": { "SIBERIA_MEMORY_DB": "<PROJECT>/.memory/siberia.db" }
      }
    }
  }
}
```

Инструменты: `project_memory_search`, `project_memory_read`,
`project_memory_save`, `project_memory_status`, `project_memory_checkpoint`,
`project_memory_reindex`, `project_code_search`,
`project_memory_update_status`.

Проверка: `opencode mcp list` и `python scripts\mcp_smoke.py`.

## Detection Lab

Доступен отдельным приложением `streamlit run lab/app.py` и как раздел
**«Обнаружение объектов»** в главном меню.

- YOLOS-tiny/small (Apache-2.0, COCO), категории person/car/truck/bus/
  motorcycle/bicycle.
- Реальные bbox, confidence, координаты, оригинал/аннотация, latency и RAM.
- Не связано с DefectReport, БД, картой, трекингом и управлением БПЛА.
- Зависимости: `requirements-lab.txt` (transformers/torch), не нужны продукту.

## Структура

```
AGENTS.md  README.md  CHANGELOG.md  opencode.json  schemas.py
docs/                 CONCEPT, VISION, REQUIREMENTS, ARCHITECTURE, ROADMAP,
                      DECISIONS, RESEARCH, COMPETITORS, BACKLOG, SESSION_LOG,
                      HANDOFF, TEAM, screenshots/
memory/               config, db, embeddings, chunking, indexer, search, api,
                      server (MCP), cli
vision/               classifier, fire_smoke, model_registry, quality,
                      uncertainty, aggregation, vegetation, evaluation,
                      annotate, detector (эксперим. YOLO, отключён), pipeline
models/               registry.json, README.md, model_cards/ (8 карточек)
benchmarks/           README, манифесты, results/ (JSON + Markdown)
lab/                  отдельное Detection Lab: detector.py, app.py, README
ui/                   app, theme, components, mapview, demo,
                      sections/{overview,analysis,archive},
                      static/fonts (IBM Plex, OFL), static/favicon.svg
storage.py            FrameAnalysis → data/results.db (payload_json + индексы)
reports/pdf.py        PDF SIBERIA / NET (fpdf2, Arial + Consolas)
scripts/              setup, fetch_model, audit_dfire, prepare_benchmark*,
                      benchmark_models, benchmark_fire_smoke, seed_memory,
                      e2e_memory, mcp_smoke
tests/                45 тестов
```

## Проверки

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
.venv\Scripts\python.exe scripts\benchmark_models.py
```

Фактические результаты:

- `pytest`: **45 passed**;
- сквозной тест памяти: сохранение → новый процесс → семантический поиск →
  факт найден;
- MCP: initialize, 8 инструментов, save → search, code search, checkpoint;
- реальный fire-кадр baseline: вероятность **0.9555**, uncertainty **0.209 (low)**;
- benchmark: OpenFire 73, аэро 60, D-Fire 4-class 80; результаты в `benchmarks/results/`;
- 4-class ViT: D-Fire binary F1 0.931, macro F1 0.673; реальный fire — `uncertain`;
- калибровка ViT: ECE 0.395→0.224, accuracy 0.475 без изменений;
- multi-label MobileNetV3: fire F1 0.842, но smoke FPR 0.775 → отклонён;
- Grounding DINO: fire AP50 0.159, smoke 0.673, FP 5/5 → bbox BLOCKED;
- Detection Lab: реальные COCO bbox, YOLOS-tiny ~260 мс;
- повторный анализ того же кадра/модели/порога переиспользует результат;
- PDF: 2 страницы, версия/fingerprint, неопределённость, ограничения;
- UI: 4 раздела, 1920×1080 и 1366×768, скриншоты 15–20;
- скачивание PDF/JSON/CSV/аннотированного изображения проверено в браузере;
- аудит D-Fire: 0 exact duplicates, 13k within-shard и 1.2k cross-shard near-duplicates → шарды не независимы;
- ONNX Runtime: CUDA-провайдер запрашивается при наличии, иначе CPU fallback.

## Модели и лицензии

- **PyroVision RexNet1.0x** (baseline, `pyronear/rexnet1_0x`), Apache-2.0, ONNX,
  CPU. Бинарная классификация wildfire, без локализации.
- **ViT 4-class fire/smoke** (`shawnmichael/vit-base-fire-smoke-detection-v6`),
  Apache-2.0, ONNX: none/fire/smoke/fire_and_smoke. D-Fire binary F1 0.931,
  macro F1 0.673; temperature scaling T=1.7 (ECE 0.395→0.224).
- **6 альтернатив в реестре**: RexNet1.3x/1.5x, MobileNetV3-Small/Large,
  ResNet-18/34. Все Apache-2.0, SHA-256 проверяется.
- **Benchmark**: OpenFire 73, аэро 60, D-Fire 4-class 80. Baseline сохранён;
  ни одна модель не `VALIDATED` для промышленного применения.
- **Bbox fire/smoke** — разрешительного детектора нет; **BLOCKED**, рамки не
  имитируются. D-Fire разметка доступна для будущего обучения.
- **Detection Lab** — отдельные YOLOS COCO-модели, не детектируют огонь.
- `ultralytics` установлен только для research и не входит в `requirements.txt`.
- Веса (`models/*.onnx`) и данные (`data/`) в Git не попадают.

## Приватность

- Никаких облачных API; единственный сетевой вызов — локальная Ollama.
- Секреты, `.env`, ключи не индексируются и исключены из Git.
- Память не читает другие проекты.

## Архитектура

```text
Фото → vision/pipeline.py
  ├─ PyroVision (wildfire, кадр)
  ├─ ViT 4-class (none/fire/smoke/both, T=1.7)
  ├─ RetinaNet (bbox fire/smoke, D-Fire)
  ├─ DPT-Large (маска растительности, опционально)
  └─ ExG/VARI/GLI + quality
        ↓
  FrameAnalysis → SQLite / UI / PDF / JSON / архив
```

Подробно: `docs/ARCHITECTURE.md`.

## Технологии

| Слой | Технологии |
|---|---|
| Runtime | Python 3.14, ONNX Runtime (CPU/CUDA), Streamlit |
| ML | PyTorch/torchvision (обучение), ONNX (inference) |
| Данные | SQLite, FTS5, sqlite-vec, pandas |
| Отчёты | fpdf2, JSON, CSV |
| Карта | Folium / streamlit-folium |
| Память разработки | MCP, Ollama embeddings (опционально) |

## Обучение моделей

```powershell
python scripts\prepare_dfire_det.py --download --download-train
.venv-ml\Scripts\python.exe scripts\train_dfire_retinanet.py --epochs 10 --batch-size 4 --size 512
.venv-ml\Scripts\python.exe scripts\train_dfire_detector.py --eval-only --skip-export
```

Метрики, сплиты и воспроизводимость: `docs/ML_EXPERIMENTS.md`,
`docs/MODEL_INVENTORY.md`.

## Ограничения

- Детектор fire/smoke учебный: AP50 fire 0.676 на 39 боксах held-out набора;
  ночные блики дают ложные срабатывания.
- DPT-сегментация не является NDVI и не определяет болезни/урожайность.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- Нет видео, управления БПЛА, роевой логики и трекинга людей/транспорта.

## Документация

- `docs/CONCEPT.md` — что было в брифе;
- `docs/VISION.md` — границы и этика;
- `docs/REQUIREMENTS.md` — требования и статусы;
- `docs/ARCHITECTURE.md` — как устроено;
- `docs/DECISIONS.md` — ADR;
- `docs/RESEARCH.md` — проверки, лицензии, отклонённая модель;
- `docs/ROADMAP.md`, `docs/BACKLOG.md` — планы;
- `docs/HANDOFF.md` — текущее состояние и следующий шаг;
- `docs/DEVELOPMENT_LOG.md` — технический журнал итераций и решений.

## Следующий шаг

Независимый 4-class набор с легальным происхождением (fire-only/smoke-only/both/
none) и калибровка ECE на test; отдельно — fire-only recall. Bbox fire/smoke
остаётся BLOCKED до появления permissive-детектора.
