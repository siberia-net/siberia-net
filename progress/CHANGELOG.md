# Changelog

Формат: Keep a Changelog. Версии проекта — смысловые, не semver-обещание.


## [1.3.1] - 2026-12-08

### Fixed

- Запуск на компьютерах без установленного WebView2: установщик содержит
  загрузчик WebView2, а при невозможности создать окно KARDON открывается
  в браузере.
- Добавлен резервный ярлык «KARDON (браузер)» в меню «Пуск».
- Добавлен журнал `%LOCALAPPDATA%\KARDON\launcher.log` и аварийные сообщения
  вместо молчаливого выхода.
- Заголовок окна и стартовая страница браузерного режима.

### Verified

- Release exe 1.3.1: API 200, sidecar ready.
- Браузерный режим: процесс жив, API 1.3.1, открывается `/workspace`.
- Установщик 175,12 МиБ, portable 241,90 МиБ.

## [1.3.0] - 2026-12-07

### Added

- Новая оболочка: семь разделов, контекстные подвкладки, главная с продолжением работы.
- Единая дизайн-система, плотный режим, мягкие переходы и reduced-motion.
- Tauri Updater: latest.json, minisign-подпись, GitHub Releases, прогресс и заметки.
- NSIS-хук останавливает backend перед заменой файлов.
- Визуальное сравнение PDF: страницы, наложение, текст и области различий.
- WASM-песочница Wasmtime и менеджер расширений с включением/удалением.
- Инкрементальные резервные копии с дедупликацией и восстановлением.
- Восстановление проекта, раздела, фильтров, плотности и прокрутки.
- Полнотекстовый поиск SQLite FTS5 по отчётам и разметке.
- Lazy-декодирование изображений в VirtualGrid.
- Portable-сборка и скрипт `desktop/build_portable.ps1`.
- Английская и русская локализация оболочки, настроек и ключевых экранов.
- Диагностика перенесена из основного интерфейса в отдельный раздел.

### Changed

- Версия синхронизируется из `app/version.py` скриптом `tools/sync_version.py`.
- Технические ID, пути и отладочные сообщения убраны с рабочих экранов.
- Шаблоны отчётов стали компактными, история отделена от создания.
- Статус-строка заменена верхней панелью с одним главным действием.

### Verified

- `pytest tests` — 110 passed.
- Обновление 1.2.9 → 1.3.0: обнаружение, скачивание, установка, перезапуск.
- Повреждённая подпись отклонена, установщик не запущен.
- Данные после обновления сохранены, `PRAGMA integrity_check = ok`.
- Portable: запуск, API 200, данные в локальной папке.
- WASM: нормализация текста, импорты запрещены.

## [1.2.0] — 2026-12-07

### Added

- Разметка материалов: область, линия, текст, выбор, перемещение, изменение
  размера, undo/redo, версии, восстановление, экспорт PNG/PDF/JSON.
- Сравнение версий разметки слайдером и комментариев; история отчётов и
  сравнение их состава.
- Настоящая виртуализация архива (`VirtualGrid`): 10 000 карточек → 16 DOM.
- PWA: manifest, service worker, иконки и офлайн-просмотр сохранённых PDF.
- Декларативные плагины с `api_version`, разрешениями и CSV-экспортом находок.
- Профиль организации, логотип и подпись на титульном листе PDF.
- Пакет диагностики без базы, документов, токенов и паролей.
- Журнал действий, первый запуск, профиль организации в настройках.

### Changed

- «Health Center» → «Диагностика», «Smart culling» → «Умный отбор»; технические
  данные моделей раскрываются по запросу.
- Версия продукта, API и desktop — 1.2.0.
- MCP дополнен read-only инструментами отчётов, разметки, плагинов и профиля.

### Verified

- `pytest tests` — 105 passed.
- Chromium 1440×920 и 390×844: ошибок консоли нет, overflow 0.
- 10 000 карточек: 16 DOM-карточек, 291 элемент, 48,6 МБ heap, 0 long tasks,
  avg frame 16,3 мс, p95 22,3 мс.
- Пакетные запросы проекта: 10 000 кадров / 2 000 анализов — 68 182 мс → 65 мс.
- Сохранённый PDF открывается при `offline=true` (HTTP 200 из кэша).
- Отчёт с профилем организации и подписью: текст найден, подпись верна.

## [Unreleased] — итерация 23

### Added

- Tauri 2 desktop shell: Rust-окно, запуск Python sidecar, нативный выбор папки,
  SHA-256 файлов, NSIS installer.
- C++ `kardon_metrics.dll`: dHash через Windows Imaging Component.
- Импорт папки/SD, автоскан, очередь с паузой/отменой/восстановлением.
- Контроль качества съёмки, EXIF GPS, локальная карта покрытия, GeoJSON.
- Паспорт снимка, цепочка аудита, Ed25519-подпись и проверка отчёта.
- Активное обучение: COCO/YOLO/KARDON JSON, версии датасетов.
- Локальный помощник Ollama, похожие кадры по dHash, режимы Оператор/Эксперт.
- Portable-профиль (`portable.flag`), LAN-токен и мобильный браузер.
- CLI `tools/kardon_cli.py`, плагины детекторов/экспорта, бенчмарк моделей.

### Changed

- `KARDON_DATA_DIR`, `KARDON_MODELS_DIR`, `KARDON_NATIVE_DIR` поддерживаются
  сервером, реестром моделей и pipeline.
- Шаблоны отчётов сохраняются пользователем; PDF получил страницу паспорта.
- Sidecar собирается PyInstaller; installer ≈105 МБ.

### Verified

- `test_studio` + `test_web` + `test_storage` + `test_pipeline` +
  `test_swarm_api` — 25 passed.
- Tauri `cargo check` и release build; NSIS installer собран.
- Smoke: импорт папки → очередь → паспорт → отчёт → подпись → dataset.
- C++ DLL собрана MSVC и проверена на JPEG.

## [Unreleased] — итерация 22

### Added

- Новые скриншоты 1280×800 и 390×844: герой, слои, галерея, пульт, модель,
  анализатор и кабинет.
- Видеовизитка 33 с, 1600×900, 60 FPS с титрами, монтажом и фоновой темой.
- Миниатюры архива `/api/analysis/{id}/thumb` (360 px WebP) и `thumb_url`.
- Gzip, ETag/`304`, `Cache-Control` для изображений, PDF и собранных ассетов.
- Дедупликация загрузок по SHA-256; повторный кадр возвращает готовый анализ.

### Changed

- `/workspace` вынесен в отдельный чанк; лендинг и анализатор не грузят
  drag-and-drop код. Стартовый JS: 526 → 446 кБ.
- Архив и очередь проверки используют миниатюры вместо полноразмерных кадров.
- SQLite: WAL, миграции один раз на процесс, индекс по SHA-256, кэш анализов.
- Скругления кнопок уменьшены через общие токены `--radius-*`: капсулы стали
  rounded-rect, панели и фотопластины — чуть строже.
- Мобильный заголовок и состояния загрузки архива стали аккуратнее.

### Verified

- Передача: лендинг 1.20 → 0.72 МБ, `/app` 2.99 → 0.79 МБ,
  `/console` 1.40 → 0.87 МБ.
- `test_web` + `test_storage` + `test_pipeline` + `test_swarm_api` — 21 passed.
- Смоук Playwright: лендинг, слои, галерея, пульт, модель, анализатор,
  кабинет и демо-проект — 0 ошибок.
- Видео: H.264 60 FPS, 33.6 с, AAC, 1600×900.

## [Unreleased] — итерация 20

### Added

- Первый экран с большой фотопластиной, короткой строкой и одним действием.
- Светлый разворот результатов и финальная схема «Снимок → Анализ → Результат»
  с раскрываемыми техническими деталями.
- Светлая галерея: три превью, крупный кадр, вердикт, слои, zoom и мобильный
  порядок «превью над фото».
- Записи 37 s desktop и 11 s mobile; before/after героя и галереи.

### Changed

- Слои получили видимое управление рядом с кадром; стык со слайдером проверен.
- `/app` сохранил один демо-вход, фокус заголовка и PDF/JSON; заголовок
  результата больше не окрашивается янтарным.

### Verified

- Impeccable 0, axe 0, overflow 0 на 1280/900/390/360, 6 tests.
- Lighthouse mobile 72→78, desktop 98→98; TBT 400→160 ms; CLS 0.001→0.

## [Unreleased] — итерация 19

### Added

- Реальный кадр в герое лендинга; на 390 он не перекрывает KARDON.
- Раздел слоёв: оригинал, рамки и маска в глубине, ручной выбор и сведение
  в плоское сравнение.
- Галерея «Три кадра — три результата» после сравнения: три реальных прогона,
  слои, вердикт и приближение рамки.
- Запись 30 секунд: первый экран → слои → стык → галерея → финал.

### Changed

- Лендинг 28 ноября сохранён: Prata, минерал, светлая вставка и разделы
  не перестраивались.
- Пульт `/console` и анализатор `/app` сохранены.

### Verified

- Impeccable 0 на `/` и `/console`; axe 0 на `/`, `/console`, `/app`.
- 1280×800, 900×900, 390×844 — overflow 0; слои и стык в обе стороны.
- Слайдер 0/50/100, три кадра, zoom, клавиатура.
- `pytest tests/test_web.py tests/test_swarm_api.py` — 6 passed.

## [Unreleased] — итерация 18

### Added

- Рабочий пульт `/console`: карта сектора, пять аппаратов, лента инцидентов
  и управление. На главной появились пункт `Пульт` и ссылка
  «Пульт наблюдения».
- Адаптивные раскладки пульта для 1280×800, 900×900 и 390×844; карта
  строится офлайн в SVG по реальным координатам зоны.
- Контракт `/api/swarm/state|step|preset|incidents|report` используется как
  есть; отчёт скачивается файлом `KARDON-swarm-tick-*.json`.

### Changed

- Лендинг 28 ноября сохранён как есть: композиция, Prata, минерал и разделы
  не перестраивались.
- `/app` сохранён как отдельный анализатор фотографий.

### Verified

- Impeccable 0 на `/` и `/console`; axe 0 на `/`, `/console`, `/app`.
- 1280×800, 900×900, 390×844 — без горизонтального overflow.
- `pytest tests/test_web.py tests/test_swarm_api.py` — 6 passed.
- Сборка ~250 kB JS; 3D-сцена грузится отдельным чанком только на лендинге.

## [1.1.0] - 2026-11-29

Итерация 16: четыре акта главной и интерактивный фоторяд.

### Added

- Галерея «Три кадра — три результата» на трёх реальных прогонах D-Fire:
  явный дым, туман/блики с `uncertain`, чистый пейзаж.
- Приближение реальной области детекции «Рассмотреть рамку» и возврат к кадру;
  на мобильном работает нажатием.
- Компактный блок «Как работает»: снимок → анализ → результат, технические
  детали и одно действие «Открыть анализатор».
- Боковой свет минерала и мягкая реакция камеры на курсор.
- Запись `living-matter-gallery.webm` (13 с) и кадры V1.2 в `docs/assets`.

### Changed

- Главная разбита на четыре акта: знакомство, раскрытие, фоторяд, развязка.
- Переключатель слоёв на время 3D закреплён внизу справа и не вызывает сдвига.
- Активная плоскость 3D выходит вперёд; кромки получили короткий световой
  акцент, внешний контур остался нейтральным.
- Убраны повторяющиеся fade-in, декоративные счётчики и бегущие строки.
- Анализатор: одна «Открыть пример», спокойные состояния, без лишней рамки.

### Verified

- Impeccable 0 и axe 0 critical/serious на `/` и `/app`.
- 1280×800, 900×900, 390×844 без горизонтального overflow; на 900 кадр целиком.
- Слайдер 0/50/100, клавиатура слоёв и галереи, мобильный архив, reduced motion,
  no-WebGL, PDF/JSON.
- Lighthouse: desktop 92 → 97, mobile 70 → 76; mobile TBT 450 → 80 мс.
- `pytest tests/test_web.py`: 3 passed.

## [0.9.0] — 2026-11-27

Итерация 10: ребрендинг Kardon, redesign и anti-slop аудит.

### Added

- Бренд Kardon в UI, PDF, установщике и пользовательском ZIP.
- `development_tools/design/DESIGN.md`, UI-skill, аудит Impeccable/axe.
- `progress/contributors/`, `progress/activity/`, `sync_progress.py`.
- Совместимость env: `KARDON_*` с fallback на `SIBERIA_*`.

### Changed

- Новый визуальный стиль: стальной акцент, текстовые вкладки, компактные
  секции, читаемая типографика, удалены декоративные badges.
- Overview сфокусирован на последних анализах; демо-карта скрыта.
- PDF и имена экспортов — KARDON.
- Пользовательский архив: `Kardon-Windows.zip`.

### Verified

- `pytest`: 50 passed.
- Impeccable: 31 → 0 замечаний на обзоре.
- axe: critical `image-alt` и serious `color-contrast` устранены.
- 1920/1440/1280/390 без горизонтального overflow.

## [0.8.0] — 2026-11-27

Итерация 09: реорганизация проекта, единый запуск, пользовательский дистрибутив.

### Added

- Структура `app/`, `ml/`, `tools/`, `development_tools/`, `progress/`.
- `START.bat` для Windows: подготовка окружения, публичные веса, запуск браузера.
- `tools/build_user_zip.py` и `Siberia-Net-Windows.zip` с уникальными весами.
- `docs/USER_GUIDE.md`, `docs/ML_GUIDE.md`, `docs/assets/`.
- `progress/`: статус, задачи, changelog, решения, логи.
- `development_tools/`: инструкции, память, MCP, START_DEV.bat.

### Changed

- `app/vision/`, `app/ui/`, `app/reports/`, `app/lab/` перенесены в `app/`.
- Скрипты разделены на `ml/` и `tools/`.
- Требования перенесены в `requirements/`.
- Память разработки: `development_tools/local/siberia.db`.
- README сокращён до пользовательской документации.

### Verified

- `pytest`: 50 passed.
- START.bat и запуск из чистого каталога.
- Классификация, рамки, сегментация, объекты, архив, PDF.
- RAG: старые записи и поиск после переноса БД.

### Known issues

- См. `progress/STATUS.md`.

## [0.7.0] — 2026-11-27

Итерация 07: реальная локализация огня/дыма, семантическая сегментация
растительности, проверенный GPU-режим и переносимая установка.

### Added

- Детектор RetinaNet-ResNet50-FPN (torchvision, BSD-3-Clause), обучен на D-Fire
  (CC0): 15 189 train / 2 032 val, 512 px, 10 эпох. Реальные bbox fire/smoke,
  аннотированный кадр, таблица областей в UI/PDF/JSON.
- Метрики на source-held-out PublicDataset (102 кадра, 39 fire-боксов):
  smoke AP50 0.802, fire AP50 0.676; AP50:95 0.470/0.234; FPR@0.5 6.5%.
  На очищенном test_mixed (660 кадров): 0.782/0.637, FPR@0.5 0.7%.
- `app/vision/segmentation.py`: DPT-Large ADE20K (Apache-2.0) — маска растительности
  и доля кадра; RGB-индексы сохранены.
- `app/vision/runtime.py`: `ort.preload_dlls()`, CUDA/CPU-провайдеры,
  `SIBERIA_DEVICE=cpu`, фактический runtime в UI/PDF.
- GPU-режим `.venv-gpu` (`onnxruntime-gpu[cuda,cudnn]`), замеры CPU/GPU:
  ViT 106.6→11.3 мс, детектор 290→39.5 мс, DPT 2809→271 мс, YOLOS 283→31 мс.
- YOLOS-tiny ONNX: «Объекты» работают без torch/transformers на рантайме.
- `ml/prepare_dfire_det.py`, `train_dfire_detector.py`,
  `train_dfire_retinanet.py`, `benchmark_runtime.py`, `export_yolos_onnx.py`,
  `fetch_segmentation_model.py`, `audit_dfire.py`.
- `pyproject.toml`, `.python-version`, `requirements-objects/gpu/memory/dev`,
  `setup.sh`, `start.sh`, `start.bat`, `start.ps1`.
- `docs/ML_GUIDE.md`, скриншоты 21–27.

### Changed

- `FrameAnalysis` допускает детекции от отдельного детектора при классификаторе
  кадра; проверяются координаты боксов.
- `analysis_key` включает SHA-256 детектора.
- Лимитации и подписи UI обновлены: рамки — учебный детектор, не подтверждение.
- `opencode.json` исключён из Git; добавлен `opencode.example.json`.
- README/документация: CPU/GPU-режимы, установка, ML-эксперименты, ограничения.

### Verified

- `pytest`: 50 passed.
- GPU: CUDAExecutionProvider для ViT, детектора, DPT, YOLOS на RTX 3050.
- Скачивания в браузере: PDF (3 стр.), JSON с 3 детекциями, фото и аннотация.
- Запуск из другого каталога и с кириллицей в пути.
- `bash -n setup.sh start.sh` (Linux/macOS-скрипты не запускались).

### Known issues

- AP50 fire 0.68 на 39 боксах: широкий доверительный интервал.
- Ночные блики дают ложные fire-рамки.
- DPT не NDVI и не агродиагноз.
- Linux/macOS не проверялись на реальном запуске.
- GitHub remote отсутствует.

## [0.6.0] — 2026-11-26

## [0.6.0] — 2026-11-26

Итерация 06: аудит данных, финальный UX, фактическая проверка скачивания,
исправление ключа кеша и GPU-ready fallback.

### Added

- `ml/audit_dfire.py`: exact/near-duplicate аудит, источники, cross-shard
  утечки. Результат: 0 exact duplicates, 13 075 within-shard и 1 258
  cross-shard near-duplicate пар (1034 между train-00000 и test-00001).
- `app/vision/runtime.py`: CUDAExecutionProvider при наличии + CPU fallback.
- Новый UX: 4 раздела (Обзор, Анализ, Объекты, Архив), человеческое заключение,
  признаки, скрытые «Технические сведения», встроенные отчёты.
- Скачивание аннотированного фото в «Объектах».
- Скриншоты 15–20.

### Changed

- `analysis_key` включает версию логики, T калибровки, препроцессинг и обе
  модели; старые записи читаются.
- Отдельная страница «Отчёты» удалена; PDF/JSON — в результате и архиве.
- Таблицы архива/обзора — человеческие колонки, без ID и fingerprint.
- Lab: настройки свёрнуты, показываются количество и категории объектов.

### Verified

- `pytest`: 45 passed.
- Playwright: PDF (2 стр., кириллица), JSON, CSV, фото и аннотированное фото
  реально скачаны и проверены.
- UI 1920×1080 и 1366×768, без горизонтального переполнения.
- D-Fire audit подтверждает, что test-00001 не независим.

### Known issues

- Bbox fire/smoke — BLOCKED.
- Независимого теста нет; метрики — smoke с утечкой.
- GPU runtime не установлен; GPU-бенчмарк не заявлен.
- Fire-only recall и multi-label FPR остаются.
- GitHub remote отсутствует.

## [0.5.0] — 2026-11-26

Итерация 05: калибровка ViT, проверка multi-label и open-vocabulary детекции,
Detection Lab в главном меню.

### Added

- `ml/train_multilabel_fire_smoke.py`: MobileNetV3-Small multi-label
  fire/smoke на D-Fire shards, class balancing, threshold tuning по validation
  с ограничением FPR.
- `ml/evaluate_multilabel_fire_smoke.py`: независимый test-00001,
  сравнение multi-label / ViT / baseline.
- `ml/calibrate_fire_smoke.py`: temperature scaling ViT.
- `ml/evaluate_fire_smoke_detector.py`: Grounding DINO tiny, AP@50/AP@50:95,
  FP на none-кадрах.
- Раздел «Обнаружение объектов» в главном меню (встроенный Detection Lab),
  standalone `app/lab/app.py` сохранён.
- Журнал разработки: итерация 05.

### Changed

- ViT вероятности temperature-scaled T=1.7; T хранится в registry.
- `FireSmokeClassifier` отдаёт logits и temperature; PDF/UI без изменений дизайна.
- Lab UI вынесен в `render(embedded)`; один код для standalone и встроенного.

### Research

- Multi-label: validation macro F1 0.907; test-00001 fire F1 0.842 (лучше ViT
  0.794), но smoke FPR 0.775 и any-hazard FPR 0.90 → отклонено.
- Temperature scaling: ECE 0.395→0.224, NLL 1.79→1.34, accuracy 0.475 без
  изменений.
- Grounding DINO: fire AP@50 0.159, smoke 0.673, FP 5/5, 6.5 с/кадр → bbox
  fire/smoke остаётся BLOCKED.

### Verified

- `pytest`: 44 passed.
- Calibration test-00001: ECE/NLL improved, accuracy unchanged.
- Main menu 5 sections, 1920×1080 и 1366×768; скриншоты 13/14.
- Detection Lab isolated: no DB/DefectReport/map writes.

### Known issues

- Bbox fire/smoke — BLOCKED.
- Multi-label rejected (smoke FPR); fire recall ViT 0.675.
- D-Fire shard distribution shift; smoke benchmarks.
- No industrial validation/calibration.
- GitHub remote absent; downloads not click-tested.

## [0.4.0] — 2026-11-26

Итерация 04: независимый 4-class fire/smoke, честное состояние `uncertain`,
составная дедупликация и отдельная Detection Lab.

### Added

- `app/vision/fire_smoke.py`: ViT-B/16 ONNX (Apache-2.0), классы
  none/fire/smoke/fire_and_smoke; модель из реестра, SHA-256, softmax.
- `app/vision/aggregation.py`: решение по двум моделям, `uncertain` при
  confidence < 0.50, margin < 0.10 или расхождении; `components.fire_smoke`,
  `components.decision`.
- `analysis_key` (baseline + fire/smoke + fingerprint + пороги) в `meta`;
  dedupe требует совпадения ключа.
- Категории контракта: fire, smoke, fire_and_smoke, uncertain.
- UI: вероятности 4 классов, обе модели, версия/fingerprint, компоненты.
- PDF: fire/smoke вероятности, модель огня/дыма, компоненты.
- D-Fire 4-class smoke benchmark (80 изображений, CC0 upstream) и скрипты
  `prepare_benchmark_fire_smoke.py`, `benchmark_fire_smoke.py`.
- `app/lab/` — отдельное учебное приложение Detection Lab (YOLOS-tiny/small,
  Apache-2.0): реальные COCO bbox, 6 категорий, сравнение tiny/small.
- `requirements/requirements-lab.txt`, `requirements/requirements-benchmark.txt`.
- Скриншоты 10–12 и тесты `test_fire_smoke.py`, `test_lab.py`; всего 44.

### Research

- Независимые 4-class модели: ViT macro F1 0.673/binary F1 0.931,
  Swin 0.645/0.904, ConvNeXt 0.599/0.893, EfficientNet 0.261/0.547 на D-Fire test.
- ViT лучше baseline на D-Fire binary (0.931 vs 0.864) и аэро (0.605 vs 0.481),
  немного хуже на OpenFire (0.831 vs 0.844).
- Bbox fire/smoke: разрешительных весов не найдено → BLOCKED; D-Fire разметка
  доступна для будущего обучения.
- Detection Lab: YOLOS-tiny ~260 мс CPU, 67 детекций на VisDrone-кадре;
  YOLOS-small ~1.9 с.

### Fixed

- Дедупликация не учитывала вторую модель и её веса → составной `analysis_key`.
- Бинарный wildfire больше не выдаётся за fire/smoke: отдельный компонент и
  категория `uncertain`.
- UI-подписи fire/smoke перенесены над изображением, чтобы результат был виден
  без прокрутки.
- Lab: ограничение top-N убирает визуальный шум при 60+ детекциях.

### Verified

- `pytest`: 44 passed.
- Реальный fire-кадр: 4-class ViT fire_and_smoke 0.46, baseline wildfire 0.9555,
  итоговая категория `uncertain`, uncertainty 0.57 (medium).
- PDF 2 страницы с fire/smoke и моделью.
- Lab: реальные bbox на VisDrone-кадре, 20 из 67 отображено.
- Старые записи без новых полей читаются.

### Known issues

- Bbox fire/smoke — BLOCKED.
- D-Fire benchmark: возможна утечка train/test; fire-only recall 0.25.
- Нет независимой промышленной валидации и калибровки.
- CSV/PDF/JSON скачивание не проверено кликом.
- GitHub remote отсутствует.

## [0.3.0] — 2026-11-26

Итерация 03: multi-model ML-архитектура, реестр моделей, два воспроизводимых
benchmark и честный вывод о domain shift. Baseline сохранён.

### Added

- `models/registry.json` + 7 карточек PyroVision (ONNX, Apache-2.0): RexNet
  1.0x/1.3x/1.5x, MobileNetV3-Small/Large, ResNet-18/34; SHA-256 весов,
  лицензии, происхождение данных, препроцессинг, статусы.
- `app/vision/model_registry.py`: загрузка реестра, проверка SHA-256, доступные
  модели, обновление benchmark-полей.
- `app/vision/quality.py`: независимый компонент качества кадра.
- `app/vision/uncertainty.py`: энтропия + отступ от порога + качество; явно
  `calibrated=false`, не выдаётся за вероятность ошибки.
- `app/vision/aggregation.py`: компоненты Quality / Classification / Vegetation /
  Uncertainty → `FrameAnalysis` с `components` и `uncertainty`.
- `app/vision/evaluation.py` и `ml/benchmark_models.py`: accuracy, precision,
  recall, F1, confusion matrix, FPR, Brier, ECE, latency, RAM, threshold
  sensitivity; JSON + Markdown.
- `ml/prepare_benchmark.py` (OpenFire validation) и
  `ml/prepare_benchmark_aerial.py` (VanRakshak/VisDrone).
- UI: выбор модели, версия/fingerprint, неопределённость, таблица компонентов.
- PDF: версия/fingerprint модели, неопределённость, статусы компонентов.
- `tests/test_registry.py`, `test_uncertainty.py`, `test_evaluation.py`; всего 40.

### Changed

- `WildfireClassifier` берёт модель из реестра; сессии кешируются по model_id.
- `FrameAnalysis` получил `uncertainty` и `components`; `ModelInfo` — fingerprint
  и architecture. Старые payload читаются с пустыми значениями.
- Дедупликация: image sha256 + model_id + fingerprint весов + threshold.
- `tools/fetch_model.py` скачивает default/--model/--all с проверкой SHA-256.

### Research

- `pyronear/pyro-vision` архивирован (2024-04-12), `vision-rd` активен.
- OpenFire validation (73: 33 fire / 40 no-fire): RexNet1.5x F1 0.923,
  baseline 0.844.
- Аэро (60: 30/30): RexNet1.5x F1 0.304, baseline 0.481, все модели близки к
  случайному уровню → domain shift.
- **Baseline сохранён**: прирост на OpenFire не переносится на аэроснимки;
  ни одна модель не `VALIDATED` для аэро.

### Fixed

- Модель больше не выбирается жёстко: registry + UI + API.
- Дедупликация не переиспользует результат после смены модели/весов.
- Тест registry больше не зависит от конкретной выбранной модели.

### Verified

- `pytest`: 40 passed.
- Runtime всех 7 моделей, SHA-256 совпадает с реестром.
- Реальный fire-кадр baseline: 0.9555, uncertainty 0.209 (low).
- UI: выбор модели, dedupe, компоненты; PDF с новыми полями.
- Benchmark JSON/Markdown для двух наборов.

### Known issues

- Нет независимой промышленной валидации; аэро-набор — smoke.
- Bbox fire/smoke — BLOCKED; огонь и дым не разделяются.
- Калибровка вероятностей не подтверждена (ECE только на smoke).
- CSV/PDF/JSON скачивание не проверено кликом.
- GitHub remote отсутствует.

## [0.2.0] — 2026-11-26

Итерация 02: профессиональный интерфейс, карта, архив, отчёты и единая схема
результата. Локализация fire/smoke остаётся BLOCKED по итогам проверки моделей.

### Added

- Дизайн-система SIBERIA / NET: палитра, IBM Plex Sans/Mono (OFL, локально),
  собственные компоненты, четыре раздела (Обзор, Анализ, Архив, Отчёты).
- Демонстрационная карта Folium: Esri World Imagery + OSM, 5 DEMO-маркеров,
  статусы active/charging/failed/compromised, выбор прямоугольной области.
- Архив: SQL-фильтры по категории/статусу, поиск, сортировка, CSV, просмотр
  записи, PDF/JSON/оригинал.
- Отчёты: выбор записи, предпросмотр, скачивание PDF.
- `schemas.FrameAnalysis` — единый типизированный результат; `ModelInfo`,
  `Detection`, сериализация, `to_defect_report()` только при реальных координатах.
- `storage.py`: `payload_json` + индексируемые колонки, безопасная миграция,
  backfill legacy-строк, `find_by_sha()` для дедупликации.
- `app/reports/pdf.py`: A4-отчёт в идентичности SIBERIA / NET, кириллица, Consolas
  для ID, 5 разделов, ограничения, без вымышленных координат.
- Скриншоты интерфейса и PDF в `docs/screenshots/`.
- Журнал разработки `docs/DEVELOPMENT_LOG.md` и постоянное правило
  `AGENTS.md` §13 (обновление после каждой итерации).
- 10 новых тестов схемы, хранилища и карты (всего 30).

### Changed

- Прототип возвращает `FrameAnalysis`, а не словарь; UI/PDF читают его.
- `report.py` заменён пакетом `app/reports/`.
- `app/ui/pages/` переименован в `app/ui/sections/` (Streamlit делал лишний multipage).
- Повторная загрузка того же кадра с тем же порогом переиспользует результат.
- PDF: изображение 118 мм, компактнее; единая шапка/футер.

### Fixed

- **Критично:** `storage.py` вычислял корень как `E:\Projects`, из-за чего архив
  писался в `E:\Projects\data\results.db` вне проекта. Теперь
  `E:\Projects\siberia-net\data\results.db`; существующая БД перенесена.
- Legacy-записи без `payload_json` восстанавливаются в `FrameAnalysis`.
- Статус `partial` для записей без ML-модели; лицензия PyroVision — Apache-2.0.
- Иконки Material в экспандерах больше не ломаются шрифтовым оверрайдом.
- Счётчики обновляются сразу после анализа (`st.rerun`).

### Research

- Проверены 4 ONNX-детектора fire/smoke: все с AGPL-3.0 в метаданных,
  качество неудовлетворительное → bbox BLOCKED (RESEARCH §9, D-015).
- PyroVision RexNet1.0x остаётся рабочей моделью: fire 0.9555, лес 0.0000.

### Verified

- `pytest`: 30 passed.
- Браузер 1920×1080 и 1366×768: Обзор, Анализ, Архив, Отчёты.
- Реальный fire-кадр: 95.5%, сохранение, архив, PDF 183 КБ (2 страницы).
- Дедупликация: повторный запуск вернул существующий `SBN-…` без нового inference.

### Known issues

- Bbox-детекция fire/smoke — BLOCKED; огонь и дым не разделяются.
- Выбор области карты проверен частично (плагин + парсер bounds, без drag-теста).
- CSV-экспорт сформирован, но скачивание не автоматизировано.
- AGPL-риск детекторов; PyroVision — Apache-2.0.

## [0.1.0] — 2026-11-26

Первый bootstrap: инфраструктура памяти, MCP, документация и гражданский
прототип офлайн-анализа.

### Added

- Локальная память `memory/`: SQLite WAL, FTS5 (BM25, русский), sqlite-vec,
  Ollama `qwen3-embedding:0.6b` (1024), кеш эмбеддингов, деградация до FTS5.
- Гибридный поиск: BM25 + KNN + путь/символ, Reciprocal Rank Fusion, топ-5 с
  путями и диапазонами строк.
- Инкрементальная индексация по sha256, удаление чанков удалённых файлов,
  фильтр секретов (`.env`, токены, приватные ключи).
- Чанкинг: Python `ast` (классы, методы, функции), Markdown-заголовки,
  оконные чанки для остального.
- Курируемая память: статусы PROPOSED…SUPERSEDED, дедупликация, checkpoint'ы,
  правило «VERIFIED только с evidence».
- MCP-сервер (`memory/server.py`) на `mcp 2.3`: 8 инструментов, stdio,
  smoke-тест протокола.
- Проектная конфигурация `opencode.json`; `opencode mcp list` → connected.
- Прототип: классификатор wildfire PyroVision RexNet1.0x (Apache-2.0, ONNX CPU),
  индексная оценка растительности (ExG/VARI/GLI, сетка 3×3, качество кадра),
  хранение результатов, PDF-отчёт fpdf2 с кириллицей и ограничениями.
- Streamlit-UI: загрузка, вероятность модели, порог, история, PDF.
- Документация: `AGENTS.md`, `README.md`, `CHANGELOG.md`, 13 файлов в `docs/`.
- Скрипты: `tools/setup.ps1`, `fetch_model.py`, `fetch_sample.py`, `make_samples.py`,
  `e2e_memory.py`, `mcp_smoke.py`.
- 19 тестов: память, чанкинг, индексатор, секреты, растительность, пайплайн, PDF.

### Changed

- Модель из брифа заменена: `vanrakshak-forest-yolov8n` отклонена после
  фактической проверки (огонь → `person`, AGPL в метаданных ONNX).
- ONNX Runtime вместо ultralytics в runtime-зависимостях.

### Verified

- `pytest`: 19 passed.
- Сквозной тест памяти: save → новый процесс → семантический поиск → read.
- MCP: initialize, tools/list, save→search, code search, checkpoint.
- Реальный fire-кадр: wildfire probability 0.9555; здоровый лес 0.0000.
- UI в браузере: загрузка кадра и результат 95.5%.
- PDF ~157 КБ с кириллицей и разделом ограничений.

### Known issues

- Bbox-детекция fire/smoke отсутствует (FR-07 BLOCKED).
- PyroVision не локализует очаг; на не-fire кадре VisDrone дала 0.6286.
- Автоматический checkpoint по compaction-hook не подключён (D-012).
- GitHub remote/PR не созданы (нет URL/доступа).
- Счётчики в UI обновляются со следующего взаимодействия.
