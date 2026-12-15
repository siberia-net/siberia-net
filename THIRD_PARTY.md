# Внешние компоненты KARDON

Краткий реестр библиотек, данных и сервисов, которые используются продуктом.
Лицензии указаны по официальным репозиториям и документации.

## Картография и 3D

| Компонент | Лицензия | Назначение |
| --- | --- | --- |
| Leaflet 1.9 | BSD-2-Clause | Интерактивная карта в кабинете и пульте. Выбрана вместо MapLibre GL: уже входит в сборку, поддерживает растровые подложки OSM/Esri и офлайн-фолбэк без стороннего style-хоста. |
| OpenStreetMap tiles | ODbL (данные) | Подложка «Карта». Загружается по сети с атрибуцией, без массовой выгрузки тайлов. |
| Esri World Imagery | Esri Terms of Use, атрибуция обязательна | Подложка «Спутник». Показывается с атрибуцией Esri, Maxar, Earthstar Geographics, GIS User Community. |
| three.js 0.181 | MIT | WebGL-сцены: живое поле `LivingField`, рельеф пульта, просмотр 3D-моделей. |
| @react-three/fiber 9 | MIT | React-обёртка для three.js. |

## Облака точек и 3D-форматы

| Компонент | Лицензия | Назначение |
| --- | --- | --- |
| laspy 2.7 | BSD-3-Clause | Чтение заголовков и точек LAS/LAZ, подготовка прореженного превью. |
| lazrs 0.7 | MIT / Apache-2.0 | Декодирование LAZ для laspy. |
| PLYLoader, OBJLoader, GLTFLoader | MIT (three.js examples) | Загрузка PLY, OBJ, GLB, GLTF в просмотрщике `TerrainViewer`. |
| RoomEnvironment | MIT (three.js examples) | Нейтральное освещение PBR-материалов glTF. |

Просмотрщик не использует Potree: для сельскохозяйственных съёмок до 300 МБ
достаточно прореженного облака (до 120 000 точек) и штатных загрузчиков three.js.
Импортированные файлы хранятся локально в `data/terrain/files`.

## Интерфейс

| Компонент | Лицензия | Назначение |
| --- | --- | --- |
| React 19 | MIT | UI. |
| Golos Text Variable (@fontsource-variable/golos-text) | SIL OFL 1.1 | Основная типографика. |
| IBM Plex Mono | SIL OFL 1.1 | Моноширинные метки и измерения. |
| GSAP 3 | GreenSock Standard License (бесплатно для сайтов и приложений) | Анимации лендинга и сцен. |

## Backend и ML

| Компонент | Лицензия | Назначение |
| --- | --- | --- |
| FastAPI, Uvicorn, Pydantic | MIT / BSD-3-Clause | HTTP API и отдача статики. |
| NumPy, Pillow | BSD-3-Clause / HPND | Обработка изображений и массивов. |
| ONNX Runtime | MIT | Локальный инференс моделей. |
| PlantVillage MobileNetV3 (веса проекта) | см. `models/model_cards/` | Диагностика болезней растений. |
| Tauri 2 | MIT / Apache-2.0 | Настольная оболочка Windows. |

## Нативные компоненты

| Компонент | Лицензия | Назначение |
| --- | --- | --- |
| `native/kardon_metrics.cpp` (WIC, MSVC) | собственный код проекта | dHash и метрики качества изображения за один проход WIC без сторонних библиотек; ускоряет `imaging.inspect` на JPEG/PNG/BMP/TIFF. |

## Исследованные инструменты

- **knip**, **jscpd**, **vulture**, **ruff**, **oxc/biome**, **dependency-cruiser** — детерминированная очистка кода; в миссии применены `knip`, `jscpd`, `vulture`, `ruff` (см. `docs/TOOLING.md`). Постоянные зависимости проекта не раздувались: knip и jscpd запускаются через `npx`, ruff и vulture — через `uvx`.
- **NVlabs/nanolize** (Apache-2.0) — изучен (github.com/NVlabs/nanolize): переписывает репозиторий силами подключённого кодинг-агента (Claude Code / Codex / Gemini / Pi) с заморозкой проверок. Полный запуск не выполнялся из-за бюджета; принципы применены вручную к `frontend/src/lib/api.ts` и общим форматтерам (см. `docs/TOOLING.md`).
- **MapLibre GL JS** — векторные стили требуют внешнего style-хоста; для двух растровых подложек и офлайн-фолбэка достаточно Leaflet.
- **Potree / OpenLiDARViewer** — избыточны для импорта до 300 МБ; собственный рендер не писался, используются загрузчики three.js.
- **motiondivision/motion**, **@react-three/drei**, **postprocessing** — не подключались: текущие анимации решены CSS/View Transitions API и существующими R3F-сценами, дополнительные зависимости не дали бы измеримого выигрыша.


## KARDON 3.0.0-rc.2 Genesis — визуал и dev-инструменты

- **Leaflet 1.9 + @types/leaflet** (BSD-2-Clause) — восстановленная интерактивная карта GeoMap из v2.0.1; входит в frontend-сборку.
- **Three.js / @react-three/fiber / PLYLoader** (MIT) — уже использовались в v2.0.1; восстановленный TerrainViewer использует существующие зависимости.
- **pgserver 0.1.4** (MIT, PyPI) — только dev-инструмент для временного изолированного PostgreSQL 16.2 при проверке миграции; **не входит** в установщик KARDON и не требуется пользователю.
- **Docker Compose/Dockerfile.box** — подготовленные файлы развёртывания, не проверялись из-за отсутствия Docker; не входят в Desktop-установщик.
- Код сторонних проектов в KARDON не копировался; восстановленные компоненты — собственные исходники KARDON v2.0.1 из истории Git.

## KARDON 3.0 — новые зависимости и исключённые из поставки компоненты

- **psycopg 3 + psycopg-binary** (LGPL-3.0) — драйвер PostgreSQL для корпоративного режима платформы; подключается опционально, обычному пользователю SQLite-версии не требуется.
- **openpyxl 3.1 + et-xmlfile** (MIT) — чтение XLSX при импорте исторических таблиц.
- **Исключены из поставки 3.0:** `hustvl/yolos-tiny` (Apache-2.0) и модели пожар/дыма PyroVision RexNet, ViT fire/smoke, RetinaNet (Apache-2.0 / BSD-3-Clause + CC0) — не соответствуют концепции платформы предприятия; локальные файлы репозитория и релизы 2.0 сохранены.
- **Демо-материалы 3.0 (`platform_demo`, 16 файлов, 1,72 МБ):** PlantDoc (CC-BY-4.0), учебные PDF/сканы KARDON (CC0), учебные Landsat/растительность/PLY из прежнего `demo_pack` (NASA/USGS public domain, Wikimedia CC0/CC BY, синтетика KARDON). Полный манифест 2.0.1 остаётся в `demo_pack/manifest.json`.
- Открытые ориентиры (изучены, не подключены как зависимости): farmOS, AgGateway ADAPT, FIWARE Smart Data Models, OGC SensorThings API, STAC, PostGIS.

## KARDON Demo Experience 2.0.1 — материалы и лицензии

Встроенный пакет `demo_pack/` (73 материала, 8,11 МиБ) использует только отдельные файлы
открытых источников; полные датасеты не включены. Точные авторы, URL, лицензии и SHA-256 —
в `demo_pack/manifest.json`.

| Источник | Лицензия | Использование |
| --- | --- | --- |
| PlantDoc (`pratikkayal/PlantDoc-Dataset`) | CC-BY-4.0 | 12 полевых фото clean-теста + 2 производных учебных ухудшения |
| PlantVillage (`mohanty/PlantVillage`) | CC-BY-SA-3.0 | 8 лабораторных фото clean-теста |
| Wikimedia Commons: NASA / NASA Earth Observatory / USGS, U.S. Forest Service, U.S. Fish and Wildlife Service, NOAA, VOA, NARA, фотографы CC0/CC BY/CC BY-SA | Public domain, CC0-1.0, CC BY 2.0/4.0, CC BY-SA 3.0/4.0 | 4 снимка Landsat, 5 фото растительности, 6 фото пожара/дыма/негативов, 9 гражданских фото |
| GroMo25 (`MrigLabIITRopar/GroMo25`, IIT Ropar) | CC-BY-4.0 | 18 фото пшеницы и редиса (дни 1/10/20); фон отделён цветовой маской для учебной морфометрии |
| KARDON (сгенерировано) | CC0-1.0 / учебные материалы KARDON | 6 PDF + 2 скана без персональных данных, учебный калибровочный лист, синтетическое облако точек PLY |

Новые программные зависимости для KARDON Demo Experience не добавлялись: используются
существующие FastAPI/httpx, React/TypeScript, KARDON Charts, three.js/R3F и локальный
процесс-воркер KARDON.

## KARDON 2.0 — новые принципы без новых зависимостей

- **KARDON Intelligence, экономика, BioLab, задачи, отчёты 2.0** — собственный код проекта (`kardon/core/intelligence.py`, `economics.py`, `biolab.py`, `tasks.py`, `kardon/reports/intelligence.py`), без добавления сторонних библиотек.
- **Диалоги и вкладки** — нативный `<dialog>` и семантические вкладки/таблицы; Radix UI, React Spectrum, TanStack Table/Virtual и axe-core изучались, но не добавлялись: существующих примитивов и нативного диалога достаточно для текущих сценариев.
- **BioLab** — Pillow/NumPy и чистый Python (t-тест Уэлча через регуляризованную неполную бета-функцию); PlantCV, Field-Book, statsmodels, BreedBase изучались как принципы, зависимости не добавлены.
- **Learning-аудит** — принципы cleanlab / FiftyOne / CVAT (отдельные исправления, дубли по SHA-256, низкая уверенность, контролируемый экспорт); библиотеки не добавлены.
- **@dnd-kit/core, modifiers, sortable, utilities** — удалены из `frontend/package.json` и lock-файла в 2.0 (не использовались после переработки рабочего пространства).
- **fpdf2, Leaflet, three.js, laspy/lazrs, Tauri, SQLite, FastAPI, ONNX Runtime, Pillow, NumPy** — используются без замены; новых тяжёлых движков карт, 3D, таблиц или анимаций не добавлено.


## KARDON 2.0.0-rc.2 — без новых зависимостей

- **Калибровка уверенности, Mann–Whitney U, поправка Холма, 95% ДИ через
  t-критическое, манифесты датасетов, экспорт/импорт проекта** реализованы
  собственным кодом на Python/NumPy; scikit-learn, SciPy, statsmodels не
  добавлялись.
- **PlantDoc** (pratikkayal/PlantDoc-Dataset, CC-BY-4.0) и **PlantVillage**
  (mohanty/PlantVillage, CC-BY-SA-3.0) используются локально для обучения и
  оценки; изображения в Git не коммитятся, в репозитории только манифесты с
  метаданными и контрольными суммами.
- **Impeccable / NN/g, cleanlab / FiftyOne / CVAT, PlantCV / Field-Book /
  BreedBase** по-прежнему применяются как принципы без установки библиотек.

## KARDON 2.0.0-rc.3 — лицензии и изменения зависимостей

- **Удалены неиспользуемые npm-зависимости:** `@panzoom/panzoom` (MIT), `d3-contour`
  (ISC), `@types/d3-contour`; вместе с legacy-страницами удалены `@dnd-kit/*`-остатки
  (ещё в rc.2). Новых зависимостей в rc.3 нет.
- **PlantDoc Clean:** данные `pratikkayal/PlantDoc-Dataset` — CC-BY-4.0; модель
  MobileNetV3-Small (torchvision, BSD-3-Clause) обучена на производном групповом split;
  изображения датасета в поставку и Git не входят, в Git — манифест и метрики.
- **PlantVillage:** `mohanty/PlantVillage` — CC-BY-SA-3.0; лабораторная альтернатива,
  в поставку входит с указанием лицензии и ограничений.
- **SciPy:** используется только в исследовательской проверке
  `research/verify_biolab_stats.py` (BSD-3-Clause), не импортируется продуктом и не
  входит в requirements поставки. SciPy уже был в dev-окружении.
- **PlantCV (MPL-2.0)** и найденные GitHub-проекты (MIT/без подтверждённой лицензии)
  не подключались; обзор и проверка лицензий — `docs/research/PLANT_VISION_RC3.md`.
- **Единый UI:** Leaflet, three.js, R3F, GSAP, React, Golos Text, IBM Plex Mono
  сохраняются; CSS legacy-страниц `agro/analyzer/console/documents` удалён.


## KARDON 2.0.0 — дополнения к лицензиям

- **EfficientNet-B0** (torchvision, BSD-3-Clause; ImageNet-1K pretrained weights) —
  архитектура и инициализация полевой модели `plantdoc-efficientnet-b0-clean`;
  обучение на PlantDoc (CC-BY-4.0), веса — результат обучения команды, входят в
  `models/release-manifest.json` с лицензией и происхождением.
- **PlantVillage Clean:** `mohanty/PlantVillage` (CC-BY-SA-3.0); модель
  `plantvillage-mobilenetv3` переобучена на очищенном split; изображения в Git не
  входят, только манифест `ml/datasets/plantvillage-clean.json`.
- **RapidOCR / PP-OCRv5 Cyrillic:** Apache-2.0; встроенные модели
  `rapidocr_onnxruntime` и `models/ocr/cyrillic_rec.onnx` входят в комплект.
- **WebView2 Offline Installer:** официальный установщик Microsoft Edge WebView2
  для Windows, встраивается Tauri/NSIS при сборке.
- **Графики:** собственный код KARDON Charts (`frontend/src/charts/`), без ECharts,
  uPlot, deck.gl и иных новых библиотек; 3D использует уже включённые three.js (MIT)
  и @react-three/fiber (MIT). Шрифты Golos Text (OFL) и IBM Plex Mono (OFL) —
  локально, без внешних CDN.
- **Новые зависимости 2.0.0:** нет (ни Python, ни npm).
