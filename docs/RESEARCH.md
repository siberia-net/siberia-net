# Исследование

Дата проверок: 2026-11-26. Все выводы ниже получены запуском на этой машине,
если не указано иное.

## 1. OpenCode

- Версия: **v2.3.0** (`opencode --version`).
- Проектная конфигурация: `opencode.json` в корне проекта.
- MCP в v2: `mcp.servers` (имена серверов **не** кладутся напрямую в `mcp`).
- Локальный сервер: `type: "local"`, `command: [...]`, `cwd`, `environment`,
  `timeout.startup/catalog`, `codemode` (по умолчанию `true`).
- Имена инструментов: `<server>_<tool>`; в Code Mode — `tools.<server>.<tool>`.
- Документированный hook для сжатия контекста: `ctx.session.hook("compaction", ...)`
  (`https://opencode.ai/docs/build/plugins/server/`). Плагин не подключён (D-012).
- Проверка: `opencode mcp list` → `✓ siberia connected`; инструменты вызваны
  агентом через Code Mode (save → search → status).
- Глобальная конфигурация `C:\Users\Sultan\.config\opencode\opencode.json` **не
  изменялась**.

Источники: `https://opencode.ai/docs/`, `/docs/mcp-servers/`, `/docs/plugins/`,
`/docs/build/plugins/server/`.

## 2. Локальная среда

| Компонент | Версия / состояние |
|---|---|
| Windows | 11, PowerShell |
| Python | 3.14.7 (venv через `uv 0.12.23`) |
| SQLite | 3.50.4, FTS5 доступен |
| sqlite-vec | 0.1.9 (`vec_version()`, `vec0` работает) |
| Ollama | запущен на `127.0.0.1:11434` |
| Эмбеддинги | `qwen3-embedding:0.6b`, **1024** dim, `/api/embed` |
| MCP SDK | `mcp 2.3.0`; `FastMCP` переименован в `MCPServer` (`mcp.server.mcpserver`) |
| ONNX Runtime | 1.32.0, CPU |
| PyTorch | 2.14.0+cpu (использовался только для проверки `best.pt`) |
| Pillow / NumPy | 13.0.0 / 2.5.5 |
| Streamlit | 1.67.0 |
| fpdf2 | 2.9.0 |

Проверка эмбеддингов: запрос «пожар в лесу Томской области» → вектор длиной 1024.
Проверка FTS5: `CREATE VIRTUAL TABLE ... USING fts5` — успешно.

## 3. Готовые решения памяти

Все кандидаты — MIT. Оценка по состоянию на 2026-11-26 (GitHub API).

| Репозиторий | Лицензия | Stars | Последний push | Что даёт | Почему не выбрано |
|---|---|---|---|---|---|
| `rajarshighoshal/opencode-memory` | MIT | 3 | 2026-07-05 | Rust MCP, SQLite + sqlite-vec, llama.cpp эмбеддинги | Rust-бинарник, не Ollama, нет статусов/checkpoint'ов проекта |
| `Marcin-Stanczyk/brain-mcp` | MIT | 0 | 2026-08-12 | локальная память FTS5 + векторы | очень молодой проект, нет проектных статусов и code index |
| `glommer/codemogger` | MIT | 350 | 2026-05-20 | библиотека и MCP для индексации кода | только код, нет курируемой памяти и отчётных статусов |
| `nathanmauro/local-code-indexer` | MIT | 0 | 2026-07-16 | SQLite FTS5 + sqlite-vec + Ollama, код | только код; нет записей-решений, checkpoint'ов, VERIFIED-правила |
| `Michael-Logies/semantic-memory-mcp` | MIT | 1 | 2026-11-18 | single-file, FTS5 + vec + RRF, ONNX-эмбеддинги | нет Ollama, нет code index и проектных статусов |

**Вывод.** Ни один не закрывает набор целиком (память + код + статусы +
checkpoint + инкрементальность + Ollama). Идеи (RRF, FTS5+vec, хеш-дедупликация)
реализованы самостоятельно в `memory/` (D-001). Код кандидатов не копировался.

Windows-совместимость: Python-решения совместимы; Rust-бинарник не проверялся.

## 4. Кандидаты для vision

| Решение | Лицензия | Stars | Push | Примечание |
|---|---|---|---|---|
| `pyronear/pyro-vision` | Apache-2.0 | 65 | 2024-04-12 | wildfire-классификация, ONNX-модели на HF |
| `weecology/DeepForest` | MIT | 792 | 2026-11-20 | кроны деревьев, не fire/smoke |
| `microsoft/torchgeo` | MIT | 4250 | 2026-11-26 | геопространственные датасеты/модели, тяжёлый стек |
| `OpenDroneMap/ODM` | AGPL-3.0 | 6645 | 2026-11-24 | фотограмметрия, не детекция |
| `ultralytics/ultralytics` | AGPL-3.0 | 63768 | 2026-11-26 | YOLO; AGPL, нужна коммерческая лицензия |
| `qgis/QGIS` | GPL-2.0 | 14891 | 2026-11-26 | ГИС, вне текущего контура |

## 5. Модель из брифа: проверка и отклонение

Бриф рекомендует `sanjeevafk/vanrakshak-forest-yolov8n` (YOLOv8n, 6 МБ).

**Лицензия — конфликт.** Карточка HF заявляет `apache-2.0`, но метаданные
`best.onnx` содержат: `license = "AGPL-3.0 License (https://ultralytics.com/license)"`.
Считать модель AGPL-3.0 до юридического уточнения (D-013).

**Качество — не подтверждено.** Проверено на реальном validation-кадре
`fire_image_100_2_0.jpg` (Apache-2.0 датасет, 3 GT-бокса fire):

```
best.onnx (ONNX Runtime):  4 детекции, все класс person, max conf 0.837
best.pt  (ultralytics):    person 0.838, person 0.519, person 0.465, person 0.319
```

Обе версии помечают очаг огня классом `person`, а класс `fire` имеет максимум
~1.8e-7. На кадре VisDrone (56 vehicle, 22 person GT) модель нашла 17 объектов,
все `person`; совпал 1 бокс из 78. Вывод: **модель не пригодна для детекции
fire/smoke**; заявление брифа не подтверждено. Модуль `vision/detector.py`
оставлен как экспериментальный адаптер и по умолчанию отключён
(`SIBERIA_ENABLE_BBOX=1`).

Датасет `sanjeevafk/vanrakshak-forest-aerial-thermal` — Apache-2.0, 7.9k кадров;
validation-сплит в первых 1000 строках содержит только fire (1018 боксов).

## 6. Выбранная модель: PyroVision RexNet1.0x

- HF: `pyronear/rexnet1_0x`, лицензия **Apache-2.0**, `model.onnx` 13.45 МБ.
- Задача: бинарная классификация «Wildfire / не wildfire» по всему кадру.
- Вход: 3×256×384, ImageNet-нормализация, выход 1 логит → sigmoid.
- Инференс CPU: **~25 мс/кадр**.

Фактические результаты:

| Кадр | Вероятность wildfire |
|---|---|
| реальный fire `fire_image_100_2_0.jpg` | **0.9555** |
| здоровый лес (синтетика) | 0.0000 |
| поле (синтетика) | 0.0220 |
| 6 fire-кадров validation | 4/6 ≥ 0.5; 2 низких кадра имели 0 GT-боксов |
| VisDrone (person/vehicle, без огня) | **0.6286 — ложное срабатывание** |

Ограничения: нет локализации, огонь и дым не разделяются, возможны ложные
срабатывания, выборка мала (не операционная валидация). Это зафиксировано в
отчёте и UI.

Альтернатива `pyronear/mobilenet_v3_small` (Apache-2.0, 6 МБ) проверена: на
реальном fire дала 0.19, на синтетическом — 0.99. Отклонена как менее устойчивая.

## 7. Лицензии зависимостей

| Пакет | Версия | Лицензия |
|---|---|---|
| mcp | 2.3.0 | MIT |
| sqlite-vec | 0.1.9 | MIT / Apache-2.0 |
| streamlit | 1.67.0 | Apache-2.0 |
| fpdf2 | 2.9.0 | LGPL-3.0-only (динамическое использование) |
| onnxruntime | 1.32.0 | MIT |
| pillow | 13.0.0 | MIT-CMU |
| numpy | 2.5.5 | BSD-3-Clause и др. |
| requests | 2.34.2 | Apache-2.0 |
| pytest | 9.2.0 | MIT |
| ultralytics | 8.4.219 | **AGPL-3.0** (только research, не в requirements) |
| pyro rexnet1_0x | — | Apache-2.0 |

`fpdf2` — LGPL: используем как библиотеку без модификации, исходники не
включаем; для распространения проверить условия LGPL.

## 8. Источники

- https://opencode.ai/docs/ (конфигурация, MCP, плагины)
- https://opencode.ai/docs/mcp-servers/
- https://opencode.ai/docs/build/plugins/server/
- https://docs.ollama.com/api/embed
- https://huggingface.co/sanjeevafk/vanrakshak-forest-yolov8n
- https://huggingface.co/datasets/sanjeevafk/vanrakshak-forest-aerial-thermal
- https://huggingface.co/pyronear/rexnet1_0x
- https://github.com/pyronear/pyro-vision
- GitHub API для метаданных репозиториев (звёзды, лицензии, даты push)

## 9. Детекторы fire/smoke: проверка кандидатов (итерация 02)

Цель: найти модель **детекции** (bbox) с fire/smoke, воспроизводимым inference и
подтверждённой лицензией. Проверялись не README, а метаданные ONNX и реальные
прогоны на кадре `fire_image_100_2_0.jpg` (3 GT fire) и VisDrone (person/vehicle).

| Модель | Лицензия в карточке | Лицензия в метаданных ONNX | Классы | Фактический результат |
|---|---|---|---|---|
| `DarshanM0di/fireandsmoke` | MIT | **AGPL-3.0** | smoke, fire | 18 боксов `fire` conf≈1.0 с невалидными координатами; на VisDrone 35 ложных |
| `fiacecson20/cctv-ai-fire-smoke` | MIT | **AGPL-3.0** | fire, smoke | 0 детекций на аэроснимке огня и VisDrone при conf 0.25 (обучен на CCTV) |
| `kenantabak/yolo26s-wildfire-smoke-early-detection-tr` | CC-BY-4.0 | **AGPL-3.0** | smoke | 0 детекций |
| `aryantyagiase/yolov8-fire-smoke-detection` | не указана | — | fire, smoke | отклонён без лицензии |

Вывод:

1. Все найденные ONNX-детекторы fire/smoke — производные Ultralytics и содержат
   **AGPL-3.0** в метаданных, даже если карточка заявляет MIT/CC-BY. Для
   распространяемого продукта это юридический риск (D-013).
2. Качество проверенных кандидатов непригодно: ложные/невалидные боксы либо
   полное отсутствие детекций на аэроснимках.
3. Поэтому локализация очага (bbox) остаётся **BLOCKED**, а рабочая модель —
   Apache-2.0 классификатор PyroVision. Вымышленные рамки не рисуются.
4. Для следующей итерации нужен либо собственный валидированный набор и
   обучение, либо коммерческая лицензия Ultralytics, либо не-Ultralytics
   архитектура (PaddleDetection/MMDetection) с проверенными весами.

## 10. Multi-model классификация и benchmark (итерация 03)

### Статус источников

- `pyronear/pyro-vision` — **архивирован** 2024-04-12 (GitHub API `archived=true`),
  Apache-2.0. Модели 2022 года остаются доступны, но репозиторий не развивается.
- `pyronear/vision-rd` — активен (push 2026-11-24), Apache-2.0: R&D по smoke
  detection. Новых готовых ONNX-классификаторов там не найдено.
- `pyronear/pyro-dataset` — активен, но лицензия в метаданных не указана;
  не использовался.
- OpenFire: 7143 train / 792 validation, Apache-2.0, изображения из веб-поиска,
  бинарная метка `is_wildfire`.

### Реестр моделей

В `models/registry.json` внесены 7 классификаторов PyroVision (ONNX, Apache-2.0):

| Архитектура | Вход | Размер | sha256 (начало) |
|---|---|---:|---|
| RexNet1.0x | 384×256 | 13.45 MB | `6c1e38fdb8d2…` |
| RexNet1.3x | 384×256 | 22.50 MB | `5332bcb6bdf9…` |
| RexNet1.5x | 384×256 | 29.79 MB | `fe1c9cb11a7a…` |
| MobileNetV3-Small | 224×224 | 5.79 MB | `8fd451f91949…` |
| MobileNetV3-Large | 224×224 | 16.01 MB | `f42407787d3a…` |
| ResNet-18 | 224×224 | 42.62 MB | `45c7829db12e…` |
| ResNet-34 | 224×224 | 81.17 MB | `be4f02c3bb75…` |

У всех карточка HF — Apache-2.0; в метаданных ONNX поле лицензии отсутствует
(противоречий нет). Веса проверяются по SHA-256 перед загрузкой в ONNX Runtime.

### Benchmark (smoke, 2026-11-26)

OpenFire validation: 73 изображения (33 fire / 40 no-fire), порог 0.5.

| Модель | Accuracy | F1 | FPR | Brier | ECE | p95 |
|---|---:|---:|---:|---:|---:|---:|
| RexNet1.5x | 0.931 | 0.923 | 0.050 | 0.058 | 0.065 | 52 ms |
| ResNet-18 | 0.904 | 0.892 | 0.075 | 0.076 | 0.077 | 35 ms |
| MobileNetV3-Small | 0.904 | 0.889 | 0.050 | 0.087 | 0.111 | 28 ms |
| RexNet1.3x | 0.890 | 0.875 | 0.075 | 0.077 | 0.054 | 61 ms |
| ResNet-34 | 0.890 | 0.875 | 0.075 | 0.087 | 0.062 | 45 ms |
| RexNet1.0x (baseline) | 0.863 | 0.844 | 0.100 | 0.092 | 0.069 | 80 ms |
| MobileNetV3-Large | 0.863 | 0.844 | 0.100 | 0.105 | 0.102 | 30 ms |

Аэроснимки (VanRakshak + VisDrone negatives): 60 изображений (30/30), порог 0.5.

| Модель | Accuracy | F1 | FPR | Brier | ECE | p95 |
|---|---:|---:|---:|---:|---:|---:|
| RexNet1.3x | 0.500 | 0.500 | 0.500 | 0.290 | 0.309 | 35 ms |
| RexNet1.0x (baseline) | 0.533 | 0.481 | 0.367 | 0.329 | 0.324 | 35 ms |
| MobileNetV3-Small | 0.517 | 0.383 | 0.267 | 0.401 | 0.373 | 13 ms |
| MobileNetV3-Large | 0.500 | 0.318 | 0.233 | 0.420 | 0.390 | 14 ms |
| RexNet1.5x | 0.467 | 0.304 | 0.300 | 0.407 | 0.404 | 38 ms |
| ResNet-18 | 0.417 | 0.255 | 0.367 | 0.424 | 0.462 | 22 ms |
| ResNet-34 | 0.333 | 0.231 | 0.533 | 0.431 | 0.459 | 33 ms |

**Вывод.** OpenFire-лидер RexNet1.5x (F1 0.923) на аэроснимках падает до F1 0.304
— domain shift. Baseline RexNet1.0x на аэро F1 0.481, также близко к случайному
уровню. Ни одна модель не признана `VALIDATED` для аэро; baseline сохранён,
классификация трактуется как слабый сигнал с обязательной ручной проверкой.
Это честный отрицательный результат, а не основание для замены модели.

## 11. Независимый 4-class fire/smoke и Detection Lab (итерация 04)

### Кандидаты

На Hugging Face найдено независимое семейство классификаторов (Apache-2.0,
safetensors) с классами `None / Fire / Smoke / Smoke and Fire`:

| Модель | Архитектура | 4-class macro F1 | Binary F1 | p95 | RAM Δ |
|---|---|---:|---:|---:|---:|
| `shawnmichael/vit-base-fire-smoke-detection-v6` | ViT-B/16 | **0.673** | **0.931** | 184 ms | 395 MB |
| `shawnmichael/swin-fire-smoke-detection-v1` | Swin-T | 0.645 | 0.904 | 69 ms | 109 MB |
| `shawnmichael/convnext-tiny-fire-smoke-detection-v1` | ConvNeXt-T | 0.599 | 0.893 | 72 ms | 145 MB |
| `shawnmichael/efficienetb2-fire-smoke-detection-v1` | EfficientNet-B2 | 0.261 | 0.547 | 41 ms | 43 MB |

Карточки моделей не документируют датасет («None dataset»). Выбрана ViT как
лучшая по macro F1 и binary F1; веса экспортированы в ONNX (343 МБ, parity
2.4e-7), runtime — ONNX Runtime CPU. Это отдельный компонент, а не замена
PyroVision baseline.

### Benchmark D-Fire 4-class

Официальный test-сплит D-Fire (CC0 upstream; HF-зеркало без явной лицензии),
80 изображений: 20 none / 20 fire / 20 smoke / 20 both. Возможна утечка
train/test, поэтому это smoke benchmark.

| Класс | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| none | 0.750 | 0.900 | 0.818 | 20 |
| fire | 0.714 | 0.250 | 0.370 | 20 |
| smoke | 0.933 | 0.700 | 0.800 | 20 |
| fire_and_smoke | 0.559 | 0.950 | 0.704 | 20 |

Итог: accuracy 0.700, macro F1 0.673, binary any-hazard F1 0.931, FPR 0.100,
ECE 0.103. Слабое место — fire-only: 14 из 20 уходят в fire_and_smoke.
Поэтому категория `uncertain` при низком confidence/margin обязательна.

### Сравнение с baseline на бинарной задаче

| Набор | PyroVision RexNet1.0x | ViT 4-class (any hazard) |
|---|---|---|
| D-Fire test (80) | Acc 0.800, F1 0.864, FPR 0.350 | **Acc 0.900, F1 0.931, FPR 0.100** |
| OpenFire validation (73) | F1 0.844 | F1 0.831 |
| Аэро (60) | F1 0.481 | **F1 0.605, FPR 0.000** |

ViT улучшает бинарное обнаружение на D-Fire и аэро, немного уступает на
OpenFire. Поэтому он подключён как уточняющий компонент, а baseline сохранён.

### Bbox fire/smoke

Готовых детекторов fire/smoke с разрешительной лицензией не найдено:
`TommyNgx/YOLOv10`, `Beehzod/yolov26`, ранее проверенные YOLO-модели —
AGPL/Ultralytics либо непригодное качество. D-Fire содержит YOLO-разметку
(CC0), поэтому возможен собственный детектор на Apache-архитектуре (YOLOX)
в будущем. Сейчас **bbox fire/smoke — BLOCKED**, рамки не рисуются.

### Detection Lab

Для учебного модуля выбраны YOLOS (Apache-2.0, COCO): `hustvl/yolos-tiny`
(~25 МБ, 260 мс CPU, 67 детекций на VisDrone-кадре) и `hustvl/yolos-small`
(~120 МБ, ~1.9 с). Категории: person, car, truck, bus, motorcycle, bicycle.
Модуль отдельный: без DefectReport, БД, трекинга, лиц и геолокации.

## 12. Multi-label, калибровка и open-vocabulary детекция (итерация 05)

### Multi-label обучение

MobileNetV3-Small (ImageNet → 2 логита fire/smoke), обучение на D-Fire
test-00000 + test-00002 (2871 изображений), stratified split 80/20, балансировка
классов, 4 эпохи CPU. Порог выбран на validation с ограничением FPR ≤ 0.15:
fire 0.40, smoke 0.45.

| Метрика (validation) | Fire | Smoke | Macro |
|---|---:|---:|---:|
| Precision | 0.905 | 0.910 | — |
| Recall | 0.918 | 0.893 | — |
| F1 | 0.912 | 0.901 | 0.907 |

Независимый test-00001 (80 изображений, 20/класс):

| Модель | Fire F1 | Smoke F1 | Macro F1 | Any-hazard F1 | FPR |
|---|---:|---:|---:|---:|---:|
| Multi-label MobileNetV3 | **0.842** | 0.505 | 0.674 | 0.721 | 0.900 |
| ViT 4-class | 0.794 | **0.575** | **0.685** | 0.702 | **0.050** |

Multi-label лучше по fire, но даёт неприемлемый smoke FPR (0.775) и any-hazard
FPR 0.90. **Не подключён**; ViT сохранён. Это отрицательный результат, а не
«улучшение».

### Temperature scaling ViT

Fit T на 200 изображениях test-00002 (50/класс), оценка на test-00001 (80).

| Метрика | До | После (T=1.7) |
|---|---:|---:|
| ECE test | 0.395 | **0.224** |
| NLL test | 1.788 | **1.339** |
| Accuracy test | 0.475 | 0.475 |

Калибровка снижает ECE/NLL без изменения accuracy; T=1.7 записан в registry и
применяется в runtime. Accuracy 0.475 на независимом шарде остаётся низкой —
калибровка не делает модель точнее.

### Open-vocabulary fire/smoke detection

Grounding DINO tiny (Apache-2.0), prompt `fire. smoke.`, threshold 0.25,
20 изображений D-Fire (5/класс), IoU/AP:

| Класс | AP@50 | AP@50:95 | GT | Pred |
|---|---:|---:|---:|---:|
| fire | 0.159 | 0.074 | 21 | 25 |
| smoke | 0.673 | 0.467 | 10 | 29 |

False-positive images: **5/5** на none-кадрах; latency 6.5 с mean / 6.9 с p95.
Детектор не подключается: fire-локализация слабая, ложные срабатывания высокие.
**Bbox fire/smoke остаётся BLOCKED.** D-Fire разметка доступна для обучения
permissive-детектора в будущем.

### Detection Lab в меню

YOLOS-tiny/small интегрированы в главное меню как «Обнаружение объектов»
(отдельный модуль). Isolation сохранена: нет записи в БД, DefectReport, карту,
телеметрию; нет трекинга/лиц/геолокации. Standalone `lab/app.py` также работает.
