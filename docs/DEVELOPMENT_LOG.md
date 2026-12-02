# Журнал разработки

## 2026-12-02 — оптическая пластина и единая палитра

- У пластины видимая глубина, титановая кромка и задняя плоскость стекла. При переходе оправа сходится к плоскому просмотру. На узком экране ракурс мягче, фотография видна целиком.
- Палитра и логотип согласованы на главной, в анализаторе и в «Пульте». Условная схема получила светлую картографическую графику, заметный выбор и читаемые метки. Детали выбранной записи открываются в светлой панели.
- В Chromium проверены 360/390/768/900/1280/1920 px, сравнение и переход, клавиатура схемы, масштаб, мобильная панель, живые OSM-тайлы, Landsat, WebGL-рельеф, восстановление при недоступности тайлов и PDF/JSON демо. Сборка прошла, веб-тесты 3/3, axe на двух ширинах без нарушений, Impeccable на трёх маршрутах с кодом 0.

## 2026-12-02 — реализация дизайн-аудита

- Первый экран показывает оптическую пластину с объёмными гранями, бликом и слоями реального кадра. GSAP передаёт тот же снимок просмотру и постепенно раскрывает сторону с рамками. На телефоне сравнение доступно по ссылке под кадром.
- Галерея сохраняет высоту снимка и положение панели при смене примера. В разделе о разметке пластина теперь показывает смысл слоёв; названия моделей в технических деталях.
- В анализаторе вывод и уверенность объединены. Под снимком находятся источник, PDF, JSON и новый кадр; подробности раскрываются отдельно. На 390 px снимок начинается на 242 px от верха документа.
- Публичные виды «Улицы» и «Landsat» отделены от демонстрационной схемы и рельефа. Источники и управление масштабом доступны в своих видах.
- TypeScript/Vite, три веб-теста, Chromium на 360/390/768/900/1280/1440 px, axe на двух ширинах и Impeccable на трёх маршрутах. Проверены обратный переход, клавиатура и архивные PDF/JSON. На 360 px проверен режим уменьшенного движения с отключённым WebGL.

## 2026-12-02 — вход и просмотр кадра в анализаторе

- Кнопка демо показывает исходный кадр; при наведении или фокусе проявляется реальная разметка. Загрузка фото остаётся главным действием.
- Просмотрщик использует пропорции исходника. Ручка сравнения показывает направление перетаскивания, клавиатурный фокус заметен, а уменьшенное движение отключает анимацию.
- Сборка прошла. В Chromium проверены 1440, 1280, 900, 390 и 360 px, сравнение мышью и клавиатурой, слои и форматы 350×900 и 1600×200. Скриншоты результата сняты на сохранённом публичном демо. Axe на двух ширинах без нарушений, Impeccable завершился с кодом 0, веб-тесты 3/3.

## 2026-12-02 — галерея, оценки моделей и минерал

- Галерея показывает крупный кадр рядом с лентой превью и выводом. Слои и приближение находятся под изображением. Смена примера или выход из слоя рамок сбрасывает приближение.
- Оценки из отдельного раздела перенесены к кадру сравнения. Свет минерала пересобран, облегчённое состояние показывает WebP, снятый с того же WebGL-рендера.
- Сборка прошла. В Chromium проверены 1440, 1280, 1050, 900, 390 и 360 px, три кадра, клавиатура, сброс увеличения, отсутствие рамок, пауза минерала, статичный режим и переход в анализатор. Axe на главной на 1280 и 390 px без нарушений, Impeccable завершился с кодом 0, веб-тесты 3/3.

## 2026-12-02 — постановка кадра на главной

- Первый экран показывает полный кадр D-Fire 4:3. Интерактивная плоскость меняет ракурс и освещение от мыши, управление слоями находится под снимком. На узком экране кадр и управление работают без наклона.
- При прокрутке тот же кадр с выбранным слоем выпрямляется в зоне сравнения. Проверены обратный ход, смена размера окна посреди перехода, клавиатура и режим уменьшенного движения без WebGL.
- Production-сборка прошла. В Chromium проверены 1920, 1280, 900, 768, 390 и 360 px. Axe не нашёл нарушений в четырёх проверенных состояниях, веб-тесты 3/3.

## 2026-12-02 — OpenStreetMap и отклик на действия

- Во вкладке OSM работает отдельная карта улиц на Leaflet. Тайлы подгружаются при открытии вида, при недоступности есть возврат к схеме.
- На главной открытие слоя сопровождается проявлением разметки. Анализатор показывает превью кадра во время обработки и отдельное состояние открытия архива.
- Сборка прошла, три теста web прошли. В Chromium на 1280, 390 и 360 px проверены настоящие тайлы, перетаскивание, масштаб, исходный вид, переключение режимов, отказ сети и открытие слоя на главной. Превью загрузки проверено с приостановленным запросом демо.

## 2026-12-02 — постановка рельефа и осмотр 3D-модели

- У условной модели новый гранёный корпус, освещение и осмотр трёх деталей с подсветкой. Управление находится над сценой. Статичные ракурсы используют тот же характер силуэта.
- Поверхность и русло расширены. По краям работает плавное затемнение. Контраст навигации главной усилен поверх снимка.
- Сборка прошла. В Chromium проверены 1280, 900 и 390 px, ракурсы и подсветка, возврат к карте, горизонтали, уменьшенное движение, режим без WebGL и открытие главной и анализатора.

## 2026-12-02 — интерактивная карта «Пульта»

- Режимы «Схема», «Спутник», «Рельеф». Panzoom управляет плоскими видами, а Three.js OrbitControls — камерой 3D-рельефа. Есть масштаб и возврат, схема сохраняет доступные метки.
- В Chromium проверены перетаскивание схемы и рельефа, колесо, щипок на 390 px, клавиатура и переключение к выбранной записи. На 360 px проверены кнопки 44×44 и резервный режим без WebGL.

## 2026-12-02 — спутниковый снимок и карточка аппарата

- В «Пульте» появился локальный архивный снимок Landsat 8 с приближением и атрибуцией NASA / USGS. 3D-рельеф остаётся отдельным видом демонстрационной местности.
- Карточка показывает статус и заряд выбранной записи. Кнопка у 3D-модели возвращает к выбранной метке. Из панели убраны имитация координат и число точек маршрута.
- Сборка прошла. В Chromium проверены ширины 1280, 900 и 390 px, раскрытие и приближение фото, карточка и возврат, уменьшенное движение, режим без WebGL и открытие главной и анализатора.

## 2026-12-02 — реакция кадра, управление минералом и вода

- Действия на первом экране видны сразу. При наведении лупа показывает настоящую разметку поверх исходника.
- Минерал можно остановить и повернуть. Мобильный WebGL использует ту же сцену. При уменьшенном движении остаётся статичный вариант.
- Углублено демонстрационное русло, добавлен краткий световой проход по воде. Данные и выбор аппаратов сохранены.
- Сборка прошла. В Chromium проверены лупа, перенос кадра, поворот минерала и мобильная ширина, режим рельефа и статичный вариант без WebGL.

## 2026-12-02 — галерея, вход в анализатор и рельеф

- Примеры перенесены сразу после сравнения. Выбор из контактного листа раскрывает кадр через `clip-path`; источник вынесен из фотографии.
- В загрузке выделено основное действие. Метод анализа сокращён и раскрывается по запросу.
- Горизонтали демонстрационной карты строятся `d3-contour`, рельеф детализирован `ImprovedNoise`. Полные лицензии добавлены в `docs/FRONTEND_NOTICES.md`.
- Сборка прошла. В Chromium проверены галерея, клавиатура, вход в анализатор и сохранённый результат, выбор записи на демонстрационной карте, мобильная ширина и резервный режим карты без WebGL.

## 2026-12-01 — фиолетовая главная и 3D-минерал

- Вернули полноэкранный снимок и перенесли 3D-минерал в раздел после разбора кадра.
- Снимок сохраняет выбранную разметку при прокрутке в обе стороны. Текст появляется после передачи кадра.
- Проверены сборка, Chromium 1280×800, эмуляция 390×844, уменьшенное движение и режим без WebGL.

Технический журнал итераций проекта: что реализовано, какие файлы изменены,
какие проверки выполнены, какие ограничения остаются. История итераций
сохраняется; сводные разделы обновляются.

Разработка ведётся с использованием AI-инструментов (OpenCode, DeepSeek):
AI-агент пишет код, документацию и тесты, инженерные решения и проверка
результатов выполняются человеком.

## Границы проекта

- `app/vision/` — офлайн-анализ изображений: wildfire-классификатор, детектор
  fire/smoke, растительность, пайплайн результата.
- `app/ui/` — интерфейс: обзор, анализ, объекты, архив.
- `app/reports/` — PDF-отчётность.
- `schemas.py`, `storage.py` — контракт результата и его хранение.
- `memory/` — локальная память разработки (SQLite + FTS5 + векторы), MCP-сервер.
- `ml/`, `tools/`, `development_tools/`, `docs/`, `tests/` — эксперименты, установка, память, документация.
- Только гражданский офлайн-анализ кадров: нет управления БПЛА, роевой логики,
  телеметрии и трекинга людей/транспорта.

## Текущее состояние

- Версия: **0.9.0** (Kardon).
- Ветка `main` (default), приватный репозиторий
  https://github.com/siberia-net/siberia-net; remote `origin` настроен.
- Теги: `v0.7.0`, `v0.8.0`; новый релиз: https://github.com/siberia-net/siberia-net/releases/tag/v0.9.0
- Тесты: **50 passed**.
- UI: 4 раздела — Обзор, Анализ, Объекты, Архив; отчёты встроены.
- ML: PyroVision baseline + ViT 4-class (T=1.7) + RetinaNet-детектор fire/smoke.
- Детектор: AP50 smoke 0.80 / fire 0.68 на held-out PublicDataset; FPR@0.5 6.5%.
- Сегментация растительности: DPT-Large ADE20K (опционально), CPU 2.8 с / GPU 0.27 с.
- GPU: CUDA 13 на RTX 3050, ускорение 1.8-10.4x в зависимости от модели.
- D-Fire audit: шарды не независимы (1258 cross-shard near-duplicates).
- Скачивание PDF/JSON/CSV/аннотации проверено в браузере.

## Что реализовано

| Компонент | Что сделано | Статус |
|---|---|---|
| Память разработки | SQLite WAL, FTS5 BM25, sqlite-vec, Ollama `qwen3-embedding:0.6b` (1024), RRF, инкрементальная индексация, фильтр секретов, дедупликация, checkpoint'ы, статусы | VERIFIED |
| MCP | 8 инструментов, stdio, проектный `opencode.json`, `✓ siberia connected` | VERIFIED |
| Контракт результата | `FrameAnalysis`, `ModelInfo`, `Detection`, сериализация, `to_defect_report()` только при реальных координатах | VERIFIED |
| Хранение анализов | `payload_json` + индексируемые колонки, безопасная миграция legacy-строк | VERIFIED |
| Wildfire-модель | PyroVision RexNet1.0x (Apache-2.0, ONNX CPU), вероятность по кадру | VERIFIED_RUNTIME, не VALIDATED |
| 4-class fire/smoke | ViT-B/16 ONNX (Apache-2.0): none/fire/smoke/both; `uncertain`; T=1.7 | VERIFIED |
| Калибровка вероятностей | temperature scaling ViT; ECE 0.395→0.224 на test | VERIFIED |
| Multi-label эксперимент | MobileNetV3 fire/smoke; fire F1 0.842, smoke FPR 0.775 | REJECTED |
| Open-vocabulary детекция | Grounding DINO; fire AP50 0.159, FP 5/5 | REJECTED |
| Model Registry | 8 ONNX-моделей, SHA-256 весов, лицензии, происхождение, статусы, карточки | VERIFIED |
| Качество / неопределённость | sharpness/contrast/exposure; энтропия + margin + качество, `calibrated=false` | VERIFIED |
| Агрегация компонентов | Quality/Classification/Vegetation/Uncertainty → `FrameAnalysis.components` | VERIFIED |
| Benchmark | OpenFire 73, аэро 60, D-Fire 4-class 80; P/R/F1/CM/FPR/Brier/ECE/latency/RAM | VERIFIED (smoke) |
| Растительность | ExG/VARI/GLI, сетка 3×3, доля низкого тонуса | VERIFIED |
| UI SIBERIA / NET | 4 раздела: Обзор, Анализ, Объекты, Архив; человеческие формулировки; техдетали скрыты | VERIFIED |
| Скачивание | PDF/JSON/CSV/аннотация проверены реальным download в браузере | VERIFIED |
| Кеш анализа | analysis_key: модели, веса, пороги, T, препроцессинг, версия логики | VERIFIED |
| Аудит данных | D-Fire: 1258 cross-shard near-dup, шарды не независимы | VERIFIED |
| GPU | CUDA-провайдер + CPU fallback; GPU runtime не установлен | PARTIAL |
| DEMO-карта | Esri + OSM, 5 маркеров, статусы, заряд, легенда | VERIFIED |
| Выбор области карты | прямоугольник Draw, парсер bounds | PARTIAL: drag не автоматизирован |
| Архив | поиск, фильтры, сортировка, детали, CSV | VERIFIED; скачивание проверено |
| Отчёты | PDF в карточке результата и архиве | VERIFIED |
| Дедупликация | image sha256 + baseline/fs модели + fingerprint весов + пороги (`analysis_key`) | VERIFIED |
| Detection Lab | отдельное приложение: YOLOS-tiny/small (Apache-2.0), реальные COCO bbox | VERIFIED |
| Bbox fire/smoke | RetinaNet на D-Fire: AP50 0.68/0.80, FPR@0.5 6.5% | VERIFIED (учебная модель) |
| GPU | `.venv-gpu`, CUDA 13 + cuDNN, `preload_dlls`, замер CPU/GPU | VERIFIED |
| Сегментация растительности | DPT-Large ADE20K: маска + доля кадра | VERIFIED |
| Установка и переносимость | `tools/setup.ps1`/`setup.sh`, `start.*`, относительные пути | VERIFIED (Windows) |
| GitHub remote / PR | нужен URL и доступ | BLOCKED |
| Автоматический checkpoint | compaction-hook отложен | PLANNED |

## Архитектура приложения

```text
Изображение
  │
  ▼
app/ui/sections/analysis.py  (загрузка, порог, запуск)
  │
  ▼
app/vision/pipeline.py
  ├─ app/vision/classifier.py   PyroVision ONNX → p(wildfire)
  ├─ app/vision/fire_smoke.py   ViT ONNX → none/fire/smoke/both
  ├─ app/vision/vegetation.py   ExG / VARI / GLI + quality
  ▼
schemas.FrameAnalysis       единый контракт результата
  │
  ├─ storage.py → data/results.db
  │     payload_json + analysis_key
  │
  ├─ app/reports/pdf.py → data/app/reports/<ID>.pdf
  │
  └─ app/ui/sections/{overview,analysis,archive}.py + app/lab/app.py
        карта DEMO, таблицы, фильтры, PDF

Параллельно:
memory/  ← MCP stdio ← OpenCode
  SQLite + FTS5 + sqlite-vec + Ollama, RRF, checkpoint'ы
```

Движение данных: UI не вызывает ONNX напрямую и не собирает PDF. Он передаёт
файл в `pipeline`, получает `FrameAnalysis`, сохраняет его через `storage`,
а отчёт строит `reports`. Это разделяет ML, хранение, бизнес-правила и
отображение.

Инварианты:

- классификация не выдаётся за детекцию: при `model.task="classification"`
  `localization="none"` и `detections=[]`;
- координаты не выдумываются: без `lat/lon` контракт `DefectReport` не
  создаётся;
- `payload_json` — источник истины для чтения, колонки — только для фильтров;
- повторный кадр с тем же порогом не создаёт новую запись.

Multi-model слой:

```text
models/registry.json (8 моделей, SHA-256, лицензии)
        │
        ▼
app/vision/model_registry.py ──► classifier.py + fire_smoke.py
        │                       │
        │                       ├─ quality.py      (качество кадра)
        │                       ├─ uncertainty.py  (энтропия + margin + качество)
        │                       └─ vegetation.py   (ExG/VARI/GLI)
        ▼
app/vision/aggregation.py ──► FrameAnalysis
        │                   components, uncertainty, model fingerprint
        ├─ storage.py       (payload_json, dedupe по модели/весам/порогу)
        ├─ app/reports/pdf.py
        └─ app/ui/sections/*
```

Компоненты не каскадируются: классификатор не отбрасывает кадр, а даёт
вероятность; качество и растительность считаются всегда. Benchmark живёт
отдельно: `app/vision/evaluation.py` + `ml/benchmark_models.py`, результаты —
`benchmarks/results/`.

## Используемые технологии

| Технология | Зачем используется |
|---|---|
| Python 3.14 + `uv` | среда и воспроизводимая установка зависимостей |
| SQLite + FTS5 | локальная память и полнотекстовый поиск с BM25 |
| sqlite-vec | векторный KNN без отдельного сервера |
| Ollama `qwen3-embedding:0.6b` | локальные эмбеддинги, 1024 измерения |
| MCP SDK 2.3 | интеграция памяти с OpenCode через stdio |
| ONNX Runtime | CPU/GPU-inference PyroVision, детектора и сегментации без PyTorch |
| PyroVision RexNet1.0x | baseline бинарной классификации wildfire (Apache-2.0) |
| ViT-B/16 fire/smoke | 4-class none/fire/smoke/both (Apache-2.0, ONNX) |
| YOLOS-tiny (ONNX) | раздел «Объекты», COCO bbox (Apache-2.0) |
| RetinaNet-ResNet50-FPN | учебный детектор fire/smoke на D-Fire (BSD-3-Clause) |
| DPT-Large ADE20K | семантическая маска растительности (Apache-2.0, ONNX) |
| CUDA 13 + cuDNN 9 | GPU-inference через onnxruntime-gpu, `preload_dlls` |
| Model Registry (JSON) | версии, SHA-256 весов, лицензии и статусы моделей |
| ONNX Runtime + SHA-256 | проверка весов перед inference, кеш сессий |
| Brier / ECE | оценка калибровки вероятностей в benchmark |
| Streamlit | быстрый локальный UI с нативной темой |
| Folium + streamlit-folium | карта, слои, маркеры, выбор области |
| fpdf2 | PDF A4 с кириллицей |
| IBM Plex Sans/Mono (OFL) | типографика интерфейса и PDF, локально |
| Git | история, ветки, воспроизводимость решений |

## Основные файлы

| Файл | За что отвечает |
|---|---|
| `AGENTS.md` | правила работы агента, границы, протокол отчётов, журнал разработки |
| `schemas.py` | контракт брифа и `FrameAnalysis` — единственная схема результата |
| `storage.py` | сохранение/чтение/фильтры анализов, миграция, дедупликация |
| `opencode.json` | MCP-сервер `siberia` только для проекта |
| `.streamlit/config.toml` | тема, палитра, локальные шрифты, static serving |
| `memory/db.py` | схема SQLite, FTS5-триггеры, vec0, метрики |
| `memory/embeddings.py` | Ollama `/api/embed`, нормализация, кеш, деградация |
| `memory/chunking.py` | Python `ast`, Markdown-заголовки, оконные чанки |
| `memory/indexer.py` | инкрементальная индексация, фильтр секретов |
| `memory/search.py` | BM25 + KNN + путь/символ, RRF |
| `memory/api.py` | save/read/status/checkpoint, защита VERIFIED |
| `memory/server.py` | MCP-сервер, 8 инструментов |
| `memory/cli.py` | те же операции из терминала |
| `app/vision/classifier.py` | выбор baseline из реестра, ONNX, sigmoid, fingerprint |
| `app/vision/fire_smoke.py` | ViT 4-class fire/smoke (ONNX, temperature scaling) |
| `app/vision/runtime.py` | CUDA/CPU провайдер ONNX с fallback |
| `app/vision/model_registry.py` | реестр, SHA-256 весов, задачи, benchmark-поля |
| `app/vision/quality.py` | качество кадра: резкость, контраст, экспозиция |
| `app/vision/uncertainty.py` | эвристика неопределённости (энтропия + margin + качество) |
| `app/vision/aggregation.py` | сборка компонентов в `FrameAnalysis` |
| `app/vision/evaluation.py` | метрики, ECE, latency, RAM для benchmark |
| `app/vision/vegetation.py` | индексы растительности и качество кадра |
| `app/vision/pipeline.py` | кадр → выбранная модель → компоненты → storage |
| `app/vision/detector.py` | экспериментальный YOLO; pipeline его не использует |
| `app/vision/annotate.py` | рисование реальных bbox (на будущее) |
| `models/registry.json` | 7 моделей: лицензии, SHA-256, статусы, benchmark |
| `models/model_cards/` | карточки моделей с ограничениями и метриками |
| `benchmarks/` | манифесты, README, JSON/Markdown результаты |
| `app/lab/detector.py` | YOLOS COCO-детектор для учебного модуля |
| `app/lab/app.py` | отдельное Streamlit-приложение Detection Lab |
| `app/lab/README.md` | назначение, модели, ограничения лаборатории |
| `app/ui/app.py` | тема, шапка, навигация, роутинг разделов |
| `app/ui/theme.py` | палитра и точечная настройка нативных виджетов |
| `app/ui/components.py` | KPI, бейджи, карточка анализа, PDF/JSON |
| `app/ui/mapview.py` | Folium-карта, слои, DEMO-маркеры, Draw |
| `app/ui/demo.py` | пять синтетических состояний |
| `app/ui/sections/overview.py` | карта, DEMO-панель, последние результаты |
| `app/ui/sections/analysis.py` | загрузка, inference, результат, дедупликация |
| `app/ui/sections/archive.py` | поиск, фильтр, просмотр записи, CSV |
| `app/ui/static/fonts/` | IBM Plex Sans/Mono + OFL |
| `app/reports/pdf.py` | PDF в идентичности SIBERIA / NET |
| `tools/fetch_model.py` | загрузка default/--model/--all с SHA-256 |
| `ml/prepare_benchmark.py` | OpenFire validation smoke-выборка |
| `ml/prepare_benchmark_aerial.py` | аэро smoke-выборка (fire + VisDrone) |
| `ml/benchmark_models.py` | сравнение бинарных моделей, summary/registry |
| `ml/prepare_benchmark_fire_smoke.py` | D-Fire 4-class smoke-выборка |
| `ml/benchmark_fire_smoke.py` | сравнение 4-class ViT/ConvNeXt/Swin/EffNet |
| `ml/train_multilabel_fire_smoke.py` | обучение MobileNetV3 multi-label на D-Fire |
| `ml/evaluate_multilabel_fire_smoke.py` | независимый test-00001 vs ViT/baseline |
| `ml/calibrate_fire_smoke.py` | temperature scaling ViT |
| `ml/evaluate_fire_smoke_detector.py` | Grounding DINO AP@50/50:95 |
| `ml/audit_dfire.py` | дубликаты, near-duplicates, источники шардов |
| `tools/fetch_sample.py` | один Apache-2.0 validation-кадр |
| `tools/make_samples.py` | синтетические фикстуры |
| `development_tools/scripts/seed_memory.py` | воспроизводимое наполнение памяти |
| `development_tools/scripts/e2e_memory.py` | сквозной тест памяти через перезапуск |
| `development_tools/scripts/mcp_smoke.py` | проверка MCP-протокола |
| `tools/setup.ps1` | установка и первичная проверка |
| `tests/` | 44 теста: память, индексатор, схема, storage, карта, pipeline, registry, uncertainty, evaluation, fire_smoke, lab |
| `docs/` | концепция, требования, архитектура, ADR, research, handoff |
| `docs/screenshots/` | реальные скриншоты UI и PDF |

## История разработки

### Итерация 01 — фундамент проекта

**Дата:** 2026-11-26.
**Коммиты:** `1d85f7d` (scaffold, `.gitignore`), `2698656` (память, RAG, MCP,
прототип, документация, 50 файлов, +5923 строки), `08872c1` (статусы проверок,
seed-скрипт).

**Что добавлено:**

- исследование OpenCode v2.3.0, Ollama, 5 готовых memory-MCP и модели из брифа;
- память: SQLite + FTS5 + sqlite-vec + Ollama, RRF, инкрементальная индексация,
  дедупликация, статусы, checkpoint'ы, фильтр секретов;
- MCP-сервер на 8 инструментов, подключённый только к проекту;
- прототип: загрузка кадра, wildfire-вероятность, растительность, SQLite,
  PDF, Streamlit;
- документация: `AGENTS.md`, `README.md`, `CHANGELOG.md`, 13 файлов в `docs/`;
- скрипты воспроизведения и 19 тестов.

**Технологии:** Python 3.14, uv, SQLite/FTS5, sqlite-vec, Ollama
`qwen3-embedding:0.6b`, MCP 2.3, ONNX Runtime, PyroVision, Streamlit, fpdf2.

**Инженерные решения:** D-001 (свой MCP вместо готового), D-003 (эмбеддинги
Ollama 1024), D-004 (только fire/smoke), D-006 (`ast` вместо Tree-sitter),
D-007 (ONNX вместо ultralytics), D-013 (модель брифа считать AGPL).

**Найденные проблемы:** рекомендованная брифом YOLO-модель на реальном
fire-кадре выдаёт `person 0.838` и `fire ≈ 1.8e-7`; в метаданных ONNX —
AGPL-3.0 при заявленной Apache-2.0. Модель отклонена, выбрана PyroVision
RexNet1.0x (Apache-2.0).

**Проверки:** 19 тестов; e2e памяти через перезапуск; MCP smoke; UI в браузере
(95.5% wildfire); PDF ~157 КБ; анализ 76 мс, поиск 45 мс.

### Итерация 02 — развитие продукта

**Дата:** 2026-11-26.
**Коммиты:** `f76829b` (typed `FrameAnalysis`, storage-миграция, PDF),
`972e6ea` (UI SIBERIA / NET, карта, архив, отчёты), `ab72dc3` (research,
скриншоты, документация), `c38f7f2` (синхронизация handoff). Итого 54 файла,
+2697/−729 строк.

**Что добавлено:**

- единый `FrameAnalysis` вместо словарей; `ModelInfo`, `Detection`;
- `payload_json` + индексируемые колонки, безопасная миграция legacy-строк;
- дизайн-система SIBERIA / NET и четыре раздела;
- DEMO-карта Esri/OSM с 5 маркерами и статусами;
- архив с поиском, фильтрами, сортировкой, CSV и деталями;
- отчёты с предпросмотром и PDF;
- дедупликация повторного анализа по sha256 + порогу;
- локальные IBM Plex Sans/Mono (OFL);
- 10 новых тестов (всего 30), скриншоты 1920/1366 и PDF;
- постоянный протокол инженерных отчётов в `AGENTS.md` §12.

**Изменения архитектуры:** `report.py` заменён пакетом `app/reports/`; `app/ui/app.py`
разделён на `theme/components/mapview/sections`; `app/ui/pages` переименован в
`app/ui/sections`, чтобы Streamlit не включал автоматическую multipage-навигацию;
pipeline больше не вызывает bbox-адаптер.

**Новые технологии:** Streamlit `theme.fontFaces`, Folium +
streamlit-folium, локальные OFL-шрифты, `payload_json` как слой чтения.

**Исправленные ошибки:**

- `storage.py` писал архив в `E:\Projects\data\results.db` вне проекта —
  исправлено на `E:\Projects\siberia-net\data\results.db`, БД перенесена;
- legacy-строки не попадали в статистику — добавлен backfill в `payload_json`;
- `app/ui/pages/` включал лишний сайдбар — переименовано в `app/ui/sections/`;
- CSS-оверрайд ломал иконки Material — шрифт исключён из правила;
- повторный анализ создавал дубли — добавлена дедупликация;
- счётчики обновлялись со второго взаимодействия — `st.rerun()`.

**Проверки:** 30 тестов; браузер 1920×1080 и 1366×768; реальный fire 95.5%;
PDF 183 КБ / 2 страницы; повторный запуск без дубля; 5 уникальных анализов;
MCP search находит решения итерации.

**Ограничение:** проверены 4 ONNX-детектора fire/smoke — у всех AGPL-3.0 в
метаданных и/или непригодное качество. Локализация очага остаётся BLOCKED;
рамки не имитируются.

### Итерация 03 — Multi-Model ML Architecture

**Дата:** 2026-11-26.
**Коммиты:** `24550a5` (реестр, multi-model pipeline, uncertainty, dedupe),
`facfa97` (два benchmark, 7 моделей, baseline selection); коммит этого журнала —
`git log -1`.

**Исследование.**

- `pyronear/pyro-vision` архивирован 2024-04-12; `pyronear/vision-rd` активен
  (2026-11-24), но готовых новых ONNX-классификаторов не даёт.
- 7 моделей PyroVision (ONNX, Apache-2.0): RexNet 1.0x/1.3x/1.5x,
  MobileNetV3-Small/Large, ResNet-18/34. Веса проверяются по SHA-256.
- OpenFire: 7143 train / 792 validation, веб-происхождение, бинарная метка.
- Два smoke-набора: OpenFire validation (73: 33 fire / 40 no-fire) и аэро
  VanRakshak + VisDrone negatives (60: 30/30).

**Что реализовано.**

- `models/registry.json` + 7 карточек: лицензии, версии, SHA-256, input,
  preprocessing, ограничения, статусы, benchmark.
- `app/vision/model_registry.py`: проверка весов, доступные модели, обновление
  benchmark-полей.
- `app/vision/classifier.py`: выбор модели по `model_id`, fingerprint весов,
  кеширование сессий, latency в результате.
- `app/vision/quality.py`, `uncertainty.py`, `aggregation.py`: независимые
  компоненты и `FrameAnalysis.components`/`uncertainty`.
- Dedupe: image sha256 + model_id + fingerprint весов + threshold; старые
  записи без fingerprint не переиспользуются.
- UI: выбор модели, версия/fingerprint, неопределённость, таблица компонентов.
- PDF: версия/fingerprint, неопределённость, статусы компонентов.
- Benchmark: `app/vision/evaluation.py`, подготовка двух наборов, JSON/Markdown
  отчёты, accuracy/P/R/F1/CM/FPR/Brier/ECE/latency/RAM.
- 10 новых тестов (всего 40).

**Результаты экспериментов.**

| Датасет | Лидер | F1 | Baseline RexNet1.0x |
|---|---|---:|---:|
| OpenFire validation (73) | RexNet1.5x | 0.923 | 0.844 |
| Аэро (60) | RexNet1.3x | 0.500 | 0.481 |

На аэро **все модели близки к случайному уровню**: RexNet1.5x — 0.304,
baseline — 0.481. Это domain shift: прирост на OpenFire не переносится на
аэроснимки. Baseline **сохранён**, ни одна модель не `VALIDATED` для аэро.
Классификация трактуется как слабый сигнал, требуется ручная проверка.

**Исправленные ошибки.**

- Первый выбор по OpenFire заменил baseline на RexNet1.5x; аэро-benchmark
  показал деградацию — выбор пересмотрен.
- UI падал на `ModelInfo.architecture`; поле добавлено, тест и повторный запуск
  прошли.
- Первая подготовка датасета шла последовательно и зависала на мёртвых URL;
  переписана на параллельную загрузку с таймаутом 8 с.

**Проверки.**

- `pytest`: **40 passed**.
- Runtime всех 7 моделей, SHA-256 совпадает с реестром.
- Реальный fire-кадр baseline: 0.9555, uncertainty 0.209 (low).
- UI: выбор модели, dedupe, компоненты; PDF с новыми полями.
- Benchmark JSON/Markdown для двух наборов.

**Ограничения.**

- Оба набора — smoke, не промышленная валидация; аэро-набор не независимый.
- Нет калибровки вероятностей на независимом test-сплите.
- Bbox fire/smoke — BLOCKED; огонь и дым не разделяются.
- Лицензии исходных изображений аэро-набора неоднозначны.

**Следующий шаг.** Независимый аэро-набор 150+ изображений и калибровка (ECE)
на test-сплите; менять default-модель только при подтверждённом приросте.

### Итерация 04 — Computer Vision Quality

**Дата:** 2026-11-26.
**Коммиты:** `0d4b994` (4-class fire/smoke, contract, UI/PDF), `e9c3633`
(Detection Lab); коммит этого журнала — `git log -1`.

**Что реализовано.**

- Независимый ViT-B/16 4-class (Apache-2.0): none/fire/smoke/fire_and_smoke,
  экспорт в ONNX (343 МБ, parity 2.4e-7).
- Категория `uncertain` при confidence < 0.50, margin < 0.10 или расхождении
  с PyroVision baseline; `status` и component statuses разделены.
- `analysis_key` (baseline + fire/smoke + fingerprints + пороги) для dedupe.
- UI/PDF: вероятности 4 классов, обе модели, версия/fingerprint, компоненты.
- D-Fire 4-class smoke benchmark (80 изображений) + скрипты.
- Detection Lab: отдельное приложение YOLOS-tiny/small (Apache-2.0) с реальными
  COCO bbox; 6 категорий; без БД/карты/трекинга/лиц.
- 4 новых теста (всего 44).

**Исследованные модели.** ViT-B/16, Swin-T, ConvNeXt-T, EfficientNet-B2
(shawnmichael/*, Apache-2.0). ViT лучший: macro F1 0.673, binary F1 0.931 на
D-Fire test. Baseline PyroVision оставлен как отдельный компонент.

**Результаты.**

| Проверка | Значение |
|---|---|
| D-Fire 4-class accuracy / macro F1 | 0.700 / 0.673 |
| D-Fire binary F1 (ViT / baseline) | 0.931 / 0.864 |
| OpenFire binary F1 (ViT / baseline) | 0.831 / 0.844 |
| Аэро binary F1 (ViT / baseline) | 0.605 / 0.481 |
| fire-only recall | 0.25 (ограничение) |
| Реальный fire-кадр | `uncertain`: ViT both 0.46, baseline 0.9555 |
| Lab YOLOS-tiny | 260 мс, 67 детекций, RAM Δ 45 МБ |

**Исправленные ошибки.**

- Dedupe не учитывал вторую модель → `analysis_key`.
- Бинарный wildfire мог трактоваться как fire/smoke → отдельный компонент и
  `uncertain`.
- Подписи fire/smoke были ниже изображения → перенесены наверх.
- Lab рисовал 60+ подписей → top-N (20 по умолчанию).

**Ограничения.**

- D-Fire: возможна утечка train/test; fire-only recall 0.25.
- Нет независимой промышленной валидации и калибровки.
- Bbox fire/smoke — BLOCKED: разрешительного детектора нет.
- Detection Lab — не benchmark, сравнение на одном кадре.
- CSV/PDF/JSON скачивание не проверено кликом.

**Следующий шаг.** Независимый 4-class набор (fire-only/smoke-only/both/none) и
ECE на test; отдельно — fire-only recall.

### Итерация 05 — Advanced Computer Vision

**Дата:** 2026-11-26.
**Коммит:** `3153d72` (калибровка, multi-label, Grounding DINO, lab в меню);
коммит этого журнала — `git log -1`.

**Что реализовано.**

- Temperature scaling ViT T=1.7: ECE test 0.395→0.224, NLL 1.79→1.34,
  accuracy 0.475 не изменилась. T в registry, применяется в runtime.
- Multi-label MobileNetV3-Small (fire/smoke) обучен на D-Fire test-00000+00002,
  балансировка классов, пороги по validation с FPR ≤ 0.15.
- Независимая оценка на test-00001 (80 изображений) и сравнение с ViT/baseline.
- Grounding DINO tiny (Apache-2.0) проверен на fire/smoke bbox (AP@50/50:95,
  FP на none-кадрах).
- Detection Lab встроен в главное меню как «Обнаружение объектов»; standalone
  сохранён.
- 44 теста; скриншоты 13–14.

**Исследованные модели.**

| Модель | Задача | Результат | Решение |
|---|---|---|---|
| MobileNetV3 multi-label (наша) | fire/smoke | fire F1 0.842, smoke F1 0.505, FPR 0.90 | отклонена |
| ViT 4-class + T=1.7 | fire/smoke | ECE 0.224, accuracy 0.475 | оставлена |
| Grounding DINO tiny | fire/smoke bbox | fire AP50 0.159, smoke 0.673, FP 5/5 | отклонена |
| YOLOS tiny/small | COCO bbox | реальные рамки, 260 мс / 1.9 с | Lab |

**Почему multi-label отклонён.** На validation macro F1 0.907 (fire 0.912,
smoke 0.901), но на независимом test-00001 smoke FPR 0.775 и any-hazard FPR
0.90. Это хуже ViT (FPR 0.05). Fire F1 0.842 лучше ViT 0.794, но общий продукт
не может платить таким уровнем ложных дымовых тревог.

**Почему bbox не подключён.** Grounding DINO fire AP50 0.159 и FP 5/5 — низкое
качество; smoke AP50 0.673, но ложные срабатывания. Рамки не рисуются,
локализация остаётся BLOCKED.

**Исправленные/уточнённые вещи.**

- Вероятности ViT откалиброваны; `uncertain` стал консервативнее.
- Multi-label порог не подбирался на test: только validation.
- Lab UI вынесен в `render(embedded)`, один код для standalone и меню.
- В меню 5 разделов; проверено 1920×1080 и 1366×768.

**Ограничения.** Нет пригодного fire/smoke-детектора; D-Fire shard shift;
промышленной валидации/калибровки нет; fire-only recall ViT 0.675.

**Следующий шаг.** Независимый 4-class набор и обучение permissive-детектора
(YOLOX) на D-Fire; сравнить mAP@50:95 и FPR.

### Итерация 06 — Model Quality & Product UX

**Дата:** 2026-11-26.
**Коммит:** `7770711` (UX, кеш, аудит данных, runtime); коммит этого журнала —
`git log -1`.

**Что сделано.**

- UI упрощён до 4 разделов: Обзор, Анализ, Объекты, Архив; отчёты встроены.
- Человеческое заключение («Нужна дополнительная проверка»), признаки огня/дыма,
  предупреждения; ID/SHA/fingerprint/компоненты — только в «Технических сведениях».
- Objects: настройки свёрнуты, показываются количество и категории объектов,
  добавлено скачивание аннотированного фото.
- `analysis_key` включает версию логики, модели, SHA-256 весов, пороги, T=1.7 и
  JSON препроцессинга; тест на чувствительность ключа.
- `app/vision/runtime.py`: CUDAExecutionProvider при наличии + CPU fallback.
- `ml/audit_dfire.py`: проверка дубликатов/источников/утечек.
- 45 тестов.

**Аудит данных.** 4306 изображений: 0 exact duplicates; 13 075 near-duplicate пар
внутри шардов (AoF-серии); 1 258 cross-shard пар, из них 1034 между train-00000
и test-00001; источники шардов разные (AoF / WEB / PublicDataset). Вывод:
test-00001 не независим, прежние метрики — smoke с загрязнением.

**Проверка скачивания.** Playwright реально скачал PDF (2 стр., кириллица),
JSON, CSV (кириллический заголовок), исходное фото и аннотированное фото.
Файлы открываются, данные корректны.

**GPU.** RTX 3050 8 GB и драйвер есть; torch/ORT — CPU-сборки. Код запрашивает
CUDA, если провайдер доступен, иначе CPU. CUDA-пакеты не устанавливались,
GPU-бенчмарк не заявлен.

**Модели.** Новых моделей не подключено: multi-label и Grounding DINO остаются
отклонёнными. Классификация — ViT + baseline; bbox fire/smoke BLOCKED.

**Ограничения.** Нет независимого теста; fire-only recall низкий; multi-label
FPR; GPU не проверен; remote отсутствует.

**Следующий шаг.** Source-held-out набор без near-duplicates и обучение
permissive fire/smoke детектора (YOLOX) на D-Fire.

### Итерация 07 — ML Quality & Portable Release

**Дата:** 2026-11-27.
**Коммиты:** см. `git log -1` (код и документация итерации 07).

**Что сделано.**

- Обучен детектор огня/дыма RetinaNet-ResNet50-FPN (torchvision, BSD-3-Clause)
  на D-Fire (CC0): 15 189 train, 2 032 val, 512 px, 10 эпох, RTX 3050.
- Реальная локализация: bbox fire/smoke в результате, PDF, JSON, архиве и UI;
  аннотированный кадр скачивается.
- Честные метрики на source-held-out PublicDataset (102 кадра, 70 smoke/39 fire
  боксов): AP50 smoke 0.802, fire 0.676; AP50:95 0.470/0.234; FPR@0.5 6.5%.
  На очищенном test_mixed (660 кадров): AP50 0.782/0.637, FPR@0.5 0.7%.
- FasterRCNN-MobileNetV3 обучен как альтернатива (2 483 кадра, AP50 0.688/0.506),
  но ONNX-экспорт сломан → оставлен негативным экспериментом; продукт на RetinaNet.
- Семантическая сегментация растительности DPT-Large ADE20K (Apache-2.0):
  маска tree/grass/plant/flower/palm, доля кадра; 40.3% против 43.4% RGB-оценки
  на тестовом аэроснимке.
- YOLOS-tiny экспортирован в ONNX: «Объекты» работают без torch/transformers.
- GPU-режим: `.venv-gpu` с `onnxruntime-gpu[cuda,cudnn]`, `ort.preload_dlls()`.
  Замеры: ViT 106.6→11.3 мс (9.4x), детектор 290→39.5 мс (7.4x),
  DPT 2809→271 мс (10.4x), YOLOS 283→31 мс (9.0x), baseline 18.1→10.0 мс.
- Переносимость: код на `pathlib`, `SIBERIA_RESULTS_DB`/`SIBERIA_MEMORY_DB`,
  запуск из другого каталога и с кириллицей проверен; `opencode.json` исключён
  из Git, добавлен `opencode.example.json`.
- Установка: `tools/setup.ps1` (CPU/GPU/objects/memory/dev), `setup.sh`,
  `start.bat`, `start.ps1`, `start.sh`, `pyproject.toml`, `.python-version`,
  раздельные requirements.
- 50 тестов; проверены реальные скачивания PDF (3 стр.), JSON (3 детекции),
  исходного и аннотированного фото.

**Данные.** D-Fire (CC0): официальный train + 3 test-шарда; near-duplicates
удалены из holdout (775 из 1435), поэтому метрики не завышены утечкой.
Публичный датасет не содержит промышленной валидации — только учебную.

**Ограничения.** AP50 fire 0.68 на 39 боксах имеет широкий доверительный
интервал; ночные блики дают ложные «огонь»-рамки; сегментация DPT не является
NDVI и не определяет болезни растений; Linux/macOS-скрипты не запускались;
GPU проверен только на RTX 3050.

**Следующий шаг.** Расширить source-held-out набор (несколько независимых
источников), добавить ночные/дымные негативы и повторить обучение; отдельно
проверить калибровку confidence детектора.

### Итерация 08 — GitHub Migration & Release

**Дата:** 2026-11-27.
**Репозиторий:** https://github.com/siberia-net/siberia-net (private).
**Релиз:** https://github.com/siberia-net/siberia-net/releases/tag/v0.7.0

**Что сделано.**

- История из 21 коммита перенесена без переписывания: авторы, даты и сообщения
  сохранены.
- Создан приватный репозиторий; remote `origin` настроен, feature-ветка и `main`
  отправлены.
- Подготовлен и смержен Pull Request `feat/bootstrap-memory-prototype → main`
  обычным Merge Commit (история не squash-нута). `main` — default branch.
- Тег `v0.7.0` и приватный GitHub Release; уникальные веса RetinaNet (ONNX + PT),
  YOLOS ONNX и чекпоинт FasterRCNN приложены как assets.
- Инвентаризация весов: размеры, SHA-256, лицензии, способ восстановления —
  `docs/MODEL_INVENTORY.md`.
- Добавлены `CONTRIBUTING.md`, CI-workflow (только тесты, без обучения) и
  `docs/releases/v0.7.0.md`.
- Резервная копия: Git bundle, SQLite-базы и веса в `E:\Backups\siberia-net`.
- Оформление репозитория приведено к нейтральному техническому виду: удалён
  `AUTHORS.md`, журнал перенесён в `docs/DEVELOPMENT_LOG.md`, персональные
  формулировки и упоминания статусов убраны из README и документации.

**Workflow.** `main` + `feat/*` + `fix/*`, изменения в `main` через PR с Merge
Commit. Ограничения доступа к организации определяются текущими правами
GitHub-аккаунта.

**Установка.** `tools/setup.ps1` (CPU/GPU), `.\start.ps1`; Linux/macOS —
`setup.sh`/`start.sh` (не проверялись запуском). Инструкции — README и
`CONTRIBUTING.md`.


### Итерация 09 — структура, документация и дистрибутив

**Дата:** 2026-11-27.
**Репозиторий:** https://github.com/siberia-net/siberia-net (private).

**Что сделано.**

- Код перенесён в `app/` (`ui`, `vision`, `reports`, `lab`, `schemas.py`,
  `storage.py`); обучение и экспорт — в `ml/`; установка и веса — в `tools/`.
- Память, MCP и инструкции — в `development_tools/`; база памяти перенесена в
  `development_tools/local/siberia.db`; индексация обновлена.
- Общий прогресс — `progress/` (STATUS, TASKS, CHANGELOG, DECISIONS, logs).
- Документация разделена: README, `docs/USER_GUIDE.md`,
  `docs/ARCHITECTURE.md`, `docs/ML_GUIDE.md`, `docs/internal/`.
- Добавлены `START.bat` (установка, веса, запуск) и `START_DEV.bat`
  (OpenCode); сборка пользовательского ZIP — `tools/build_user_zip.py`.
- Скриншоты вынесены в `docs/assets/`; README сокращён.
- Требования перенесены в `requirements/`.

**Проверки.** `pytest` 50 passed; запуск приложения из нового каталога; анализ
фото, рамки, сегментация, объекты, архив, PDF; RAG после переноса БД.

**Ограничения.** Linux/macOS не проверялись запуском; DPT (~1.3 ГБ) не входит в
пользовательский ZIP; GPU проверен на RTX 3050.

**Релиз.** `v0.8.0`, `Siberia-Net-Windows.zip`.


### Итерация 10 — Kardon, anti-slop и новый интерфейс

**Дата:** 2026-11-27.
**Ветка:** `feat/kardon-redesign`.
**Репозиторий:** https://github.com/siberia-net/siberia-net (private).

**Что сделано.**

- Ребрендинг Kardon: интерфейс, PDF, экспорты, `START.bat`, пользовательский ZIP
  `Kardon-Windows.zip`; старые env `SIBERIA_*` поддерживаются как fallback.
- Аудит Impeccable и axe на реальном приложении: 31 анти-паттерн до, 0 на обзоре
  после; axe critical `image-alt` и serious `color-contrast` устранены.
- Новый визуальный стиль: стальной акцент, текстовые вкладки, компактные секции,
  минимальный текст 12 px, без декоративных badges и псевдо-панели наблюдения.
- Обзор сфокусирован на последних анализах, демо-карта скрыта.
- Новые реальные скриншоты 1600×1100 в `docs/assets/`.
- `progress/contributors/`, `progress/activity/`, идемпотентный
  `sync_progress.py`; журналы строятся по Git SHA без LLM.
- `development_tools/design/DESIGN.md` и skill `ui-design`.

**Проверки.** `pytest` 50 passed; 1920/1440/1280/390 без overflow; анализ, рамки,
сегментация, объекты, архив, PDF; Impeccable 0; axe без critical/serious
(остаётся minor `presentation-role-conflict` внутри Streamlit).

**Ограничения.** Linux/macOS не проверялись; DPT не входит в ZIP; детектор
остаётся учебным.

### Итерация 16 — четыре акта и интерактивный фоторяд

**Дата:** 2026-11-29.
**Ветка:** `main`; PR #9 merged 2026-11-29 (`2e4d30e`).
**База:** `756cb62`.

**Что сделано.**

- Главная разбита на четыре акта: знакомство с объектом, раскрытие снимка,
  галерея «Три кадра — три результата» и компактная развязка «Снимок → Анализ →
  Результат» с одним действием «Открыть анализатор».
- 3D-раскрытие сохранено и усилено: плоскости расходятся в глубину, активная
  выходит вперёд, кромки получают короткий световой акцент, затем слои сходятся
  в тот же DOM-слайдер. Переход проверен в обе стороны.
- Галерея собрана на трёх реальных прогонах D-Fire: `PublicDataset01206` (дым,
  классификатор 56.9%, детектор 74%), `01281` (туман/блики, `uncertain` 77.1%,
  детектор 75.6%) и `01302` (чистый пейзаж, `clear` 81.1%, без рамок).
- «Рассмотреть рамку» приближает фактическую область детекции и возвращает к
  полному кадру; работает мышью, клавиатурой и нажатием на мобильном.
- Минерал получил боковой свет и мягкую реакцию камеры на курсор; при раскрытии
  уходит в фон. Убраны повторяющиеся fade-in, счётчики и бегущие строки.
- Переключатель слоёв на время 3D закреплён внизу справа, без сдвига документа;
  после перехода остаётся в потоке секции.
- Анализатор: одна кнопка «Открыть пример», спокойные состояния, без лишней
  рамки и дублирующего текста.

**Проверки.** Impeccable 0 и axe 0 critical/serious на `/` и `/app`;
1280×800, 900×900, 390×844 без overflow; на 900×900 кадр целиком, кнопка и
переключатель помещаются; слайдер 0/50/100; клавиатура слоёв и галереи;
мобильный архив с фокусом; reduced motion и no-WebGL; PDF/JSON;
`pytest tests/test_web.py` — 3 passed.

**Скорость.** Lighthouse в одинаковых условиях: desktop 92 → 97, mobile 70 → 76,
mobile TBT 450 → 80 мс. Прямой замер 3G/4× CPU: LCP 4.6 → 4.0 с. Симулированный
Lighthouse LCP на мобильном остаётся шумным (5.1 → 6.4 с), поэтому первый экран
дополнительно проверен прямым Throttle-замером.

**Ограничения.** Реальный смартфон не проверялся — только 390×844 через
Playwright; мобильный Lighthouse 76 и LCP остаются ниже desktop; модели учебные.

## 2026-11-30 — пульт добавлен на дизайн 28 ноября

**Дата:** 2026-11-30.
**Ветка:** `main`; новый swarm/MAVLink бэкенд — `070c7d4`.
**Визуальная основа:** фронтенд от 2026-11-28, ~21:00 МСК (`67d1b7a`).

**Что сделано.**

- Лендинг возвращён как есть: исходные `App`, `LandingPage`, `Header`,
  графит, Prata, крупный KARDON, минерал и разделы. Композиция не
  перестраивалась.
- Пульт добавлен отдельным маршрутом `/console`; на главной появились
  пункт `Пульт` и спокойная ссылка «Пульт наблюдения». Анализатор остался
  на `/app`.
- Пульт: карта сектора на ~67% ширины, слева пять аппаратов с зарядом и
  статусом, справа инциденты и действия. Карта — офлайн SVG с маршрутами,
  зоной, базой и отметками находок.
- Управление использует существующий контракт: шаг миссии, пресеты
  «Патруль», инциденты отказа/GPS/геозоны, отчёт. Пауза — клиентский таймер,
  потому что в API нет start/pause.
- На 900×900 карта выводится полосой сверху, под ней два рельса. На 390×844
  карта 308 px, аппараты — горизонтальная лента, лента инцидентов
  прокручивается, все кнопки помещаются.
- Метки «Техника в лесу» и люди/транспорт отфильтрованы: пульт остаётся
  гражданской демонстрацией мониторинга.

**Проверено.** Impeccable 0 на `/` и `/console`; axe 0 на `/`, `/console`,
`/app`; 1280×800, 900×900, 390×844 — overflow 0; шаг/пауза/пресет/отчёт,
выбор дрона и инцидента, клавиатура; `/app` — демо-результат «Дым»;
`pytest tests/test_web.py tests/test_swarm_api.py` — 6 passed.

**Ограничение.** `MissionRunner` работает в mock-режиме; это не телеметрия
реальных БПЛА и не управление полётом. Реальный телефон не проверялся —
только 390×844 в Playwright.

## 2026-11-30 — слои и галерея на длинной главной

**Дата:** 2026-11-30.
**Ветка:** `feat/living-matter-final` от `9a2c001`.
**База:** длинная главная 28 ноября (`67d1b7a`) и новые `/api/swarm/*`.

**Что сделано.**

- Оригинальная композиция сохранена: герой, «Три ответа», метод, сравнение,
  финал и минерал не перестраивались.
- В герой добавлен реальный кадр D-Fire; отдельная 3D-сцена PhotoLayers
  появляется только при подходе к слоям и не дублирует герой.
- Перед сравнением добавлен раздел «Один кадр. Три плоскости.»: плоскости
  расходятся в глубине, сходятся и передаются плоскому слайдеру по общей
  позиции; сравнение скрыто до завершения 3D, поэтому нет двух копий.
- После доказательства добавлена галерея «Три кадра — три результата» с
  реальными прогонами, слоями, зумом рамки и возвратом к кадру.
- Слайдер: подписи «Оригинал»/«Рамки» скрываются на краях; ручка не выходит
  за пределы; клавиатура и aria-valuetext сохранены.
- `/app` получил спокойные состояния, один «Открыть пример» и мобильный
  переход к результату с фокусом на заголовке.
- Пульт `/console` остался отдельным рабочим экраном на прежнем контракте.

**Проверено.** Impeccable 0 на `/` и `/console`; axe 0 на `/`, `/console`,
`/app`; 1280×800, 900×900, 390×844, 360 px — без горизонтального overflow;
слои вперёд/назад, стык 3D→слайдер, слайдер 0/50/100, три кадра, зум,
клавиатура, `/app` и `/console`; `pytest` — 6 passed. Запись 30,4 с.

**Ограничения.** Реальный телефон не проверялся — только ширина 390/360 в
Playwright. Галерея и слои используют публичные D-Fire кадры; модели учебные.

## 2026-11-30 — первый экран и светлая галерея

Первый экран заменён на фотопластину с крупным KARDON, короткой строкой и
одним действием. Длинная композиция 28 ноября сохранена: фотоатлас, светлый
разворот результатов, слои, сравнение и возвращение минерала. Слои получили
видимое управление рядом с кадром; стык 3D→DOM проверен в обе стороны.

Галерея переведена на тёплую бумагу: три превью слева, крупный кадр справа,
вердикт, слои и приближение реальной рамки. На мобильном превью стоят над
фото. `/app` сохранил один демо-вход, мобильный фокус заголовка и PDF/JSON.

Проверки: Impeccable 0 на `/`, axe 0 на `/`, `/console`, `/app`; 1280, 900, 390
и 360 без горизонтального overflow; reduced motion и no-WebGL; 6 тестов.
Lighthouse: mobile 78, desktop 98; TBT 160/70 ms. Реальный телефон не
проверялся.

## 2026-12-01 — оптика, слои и переход галереи

Ночной проход усилил три вещи, которые были незаметны в прошлой записи.
Первый экран получил световую кромку и выпрямление пластины; тот же кадр
продолжается фотоатласом. Сцена слоёв закреплена на 230vh: переключатель
остаётся рядом с кадром, плоскости расходятся и сходятся в DOM-сравнение без
второй копии. Галерея теперь переносит выбранное превью в геометрию большого
кадра через GSAP-клон.

`/app` перестроен вокруг фотографии: «Выбрать фото» и «Открыть пример» на
первом экране, крупная пластина, мобильный порядок «действия → фото → архив».
Повреждённый файл отдаёт 422 и русский текст, не попадает в архив.

Проверки: Impeccable 0 на `/`, `/app`, `/console`; axe 0; overflow 0 на
1280×800, 1440×900, 900×900, 390×844, 360; reduced motion и без WebGL;
слайдер 0/50/100; 6 тестов. Lighthouse median mobile 77 / desktop 97, CLS 0.
Записи: 30 s desktop и 17 s mobile.

## Как запустить

```powershell
cd E:\Projects\siberia-net

uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements/requirements.txt

ollama pull qwen3-embedding:0.6b
.venv\Scripts\python.exe tools\fetch_model.py --all
uv pip install --python .venv\Scripts\python.exe -r requirements/requirements-benchmark.txt
.venv\Scripts\python.exe ml\export_fire_smoke.py

.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

.venv\Scripts\streamlit.exe run app/ui/app.py

# учебная лаборатория (отдельные зависимости)
uv pip install --python .venv\Scripts\python.exe -r requirements/requirements-lab.txt
.venv\Scripts\streamlit.exe run lab\app.py
```

Проверки и benchmark:

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe development_tools/scripts\e2e_memory.py
.venv\Scripts\python.exe development_tools/scripts\mcp_smoke.py
.venv\Scripts\python.exe ml\benchmark_models.py
.venv\Scripts\python.exe ml\benchmark_fire_smoke.py
```

MCP проверяется через `opencode mcp list` (должно быть `✓ siberia connected`).

## Что осталось

1. **Качество детектора ограничено.** AP50 fire 0.68 на 39 боксах; нужен
   больший source-held-out набор и ночные негативы.
2. **Независимый тест всё ещё мал.** PublicDataset — 102 кадра; D-Fire шарды
   имеют 1258 cross-shard near-duplicates.
3. **Fire-only recall / multi-label FPR** не решены.
4. **GPU проверен на одной карте** (RTX 3050); другие GPU не тестировались.
5. **Detection Lab** — учебный модуль, не benchmark; COCO GT-метрик нет.
6. **Юридическое решение по AGPL/Ultralytics** до распространения.
7. **Remote GitHub/PR** — PR #9 merged into `main` at `2e4d30e`; release v1.1.0
   пока не опубликован.
8. **Compaction-hook** не подключён.
9. **Демо-видео/презентация** — V1.2: 13-секундный фоторяд, 32-секундное демо и
   пять кадров в `docs/assets`; реальный телефон всё ещё не проверялся.

Новые итерации добавляются в конец этого раздела; сводные разделы выше
обновляются, история не удаляется.
