# Архитектура KARDON

## 1. Слои

```text
kardon/
  api/            HTTP: server.py + маршруты agro / product / intelligence / studio / swarm
  agro/           агропрофиль: контракты, план, риск, зрение, модели, БД, 1С, отчёты
  core/           общие сервисы: SQLite, проекты, поиск, OCR, отчёты, плагины, диагностика
  vision/         CV-пайплайн: классификаторы, детектор, растительность, качество
  lab/            детектор объектов (YOLOS-tiny)
  reports/        PDF-сборка и комплекты отчётов
frontend/         React 19 + TypeScript + Vite
desktop/          Tauri 2 + Rust: окно, sidecar, супервизор, установщик
static/           собранный интерфейс, который отдаёт backend
ml/               обучение, оценка, экспорт ONNX
research/         swarm, security, benchmarks, deploy, старый Streamlit UI
tools/            установка, ночная очередь, сбор данных, обслуживание
```

Backend — один процесс FastAPI. Интерфейс — статическая сборка, которую он же и
отдаёт; отдельного сервера для UI нет. Все данные лежат в SQLite и файлах рядом
с приложением, сеть не требуется.

## 2. Поток запроса

```text
GET /                     → static/index.html
GET /api/agro/fields      → kardon/api/agro_api.py
                             └─ kardon/agro/store.py → data/agro/kardon.db

POST /api/agro/diagnose   → kardon/agro/vision.py
                             ├─ активная модель из data/agro/active_model.json
                             ├─ ONNX Runtime (CPU)
                             └─ результат → SQLite + изображение по SHA-256

POST /api/agro/plan       → kardon/agro/planner.py
                             ├─ kardon/agro/risk.py (риск по истории)
                             └─ kardon/agro/pheromone.py (муравьиный планировщик)
```

`kardon/api/server.py` собирает приложение, подключает маршруты и раздаёт
`static/`. Маршруты не содержат бизнес-логики: они валидируют вход, вызывают
доменный модуль и превращают ошибки в HTTP-коды.

## 3. Доменная модель

```text
Поле ─┬─ Наблюдения (фото + прогноз + проверка специалистом)
      ├─ Измерения и аномалии
      ├─ Планы обработки ── утверждение оператора ── выгрузка (PDF/CSV/JSON/XML/1С)
      ├─ История севооборота и урожайности
      └─ Паспорт поля

Оборудование ─┬─ Паспорт (производитель, серийный номер, гарантия)
              ├─ Журнал ТО / ремонтов / осмотров
              └─ Измерения и статистические аномалии
```

Схема создаётся в `kardon/agro/store.py` при первом запуске. Таблицы:
`agro_fields`, `agro_observations`, `agro_plans`, `agro_exchanges`,
`agro_equipment`, `agro_measurements`, `agro_service`, `agro_settings`.
Изображения хранятся файлами, в БД — SHA-256 и метаданные.

## 4. Модели

| Задача | Модель | Формат | Где |
|---|---|---|---|
| болезни растений | MobileNetV3-Small (PlantVillage / PlantDoc v2) | ONNX | `models/agro/` |
| огонь и дым | RexNet, ViT, RetinaNet | ONNX | `models/` |
| растительность | RGB-индексы ExG / VARI / GLI | NumPy | `kardon/vision/vegetation.py` |
| объекты | YOLOS-tiny | ONNX | `models/yolos_tiny.onnx` |
| OCR документов | PP-OCRv5 Cyrillic | ONNX | `models/ocr/` |

Инференс — `onnxruntime` на CPU: клиенту не нужна видеокарта. Реестр моделей
хранит версию, лицензию, SHA-256 и метрики; активная модель выбирается явно,
автоматической подмены нет.

## 5. Отчёты и обмен

- PDF — fpdf2, шрифты с кириллицей, рубли, гектары, тонны.
- CSV / JSON / XML — выгрузка плана и паспорта поля.
- 1С: файловый обмен (`kardon/agro/exchange.py`) и OData
  (`kardon/agro/one_c.py`). OData по умолчанию dry-run; отправка требует
  `confirm=true` и настроенного `base_url` в `data/agro/one_c.json`.
- Подтверждённая разметка экспортируется в JSONL/CSV для дообучения.

## 6. Ночная очередь

`tools/night_queue.ps1` запускается планировщиком Windows (`KARDON-NightQueue`,
01:00) и выполняет детерминированные шаги: обучение/оценка, индексация,
сборка интерфейса и установщика, проверки. Окно закрывается в 09:00, число
повторов ограничено, логи — в `logs/night/`. LLM в очередь не входит.

## 7. Границы

Гражданский офлайн-анализ изображений и документов. Нет управления БПЛА,
роевой логики, телеметрии и трекинга людей. `research/` содержит абстрактную
симуляцию и не подключён к аналитическому контуру.
