# Задачи

## 4.0.0-rc.2 · 17.12.2026

- [x] Проверить первое открытие демо, обе прикладные цепочки и состав пакета.
- [ ] Пройти установку на чистой Windows x64 и проверить окно WebView2.
- [ ] Сверить прогнозы на новых снимках хозяйства и измерить трудозатраты.

Активные и открытые задачи. Прежний реестр доступен через `git show 4a4f102:progress/archive/TASKS_2026-12-14.md`.

Статусы: `PROPOSED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`, `BLOCKED`,
`DONE`, `REJECTED`.

## Агропрофиль

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| A-046 | Журнал обслуживания оборудования (API) | P1 | IMPLEMENTED | POST/GET, тест |
| A-047 | UI журнала ТО в карточке оборудования | P1 | VERIFIED | запись и история в браузере |
| A-055 | Сервисный отчёт PDF по оборудованию | P1 | VERIFIED | `/equipment/{id}/service.pdf`, текст проверен |
| A-056 | Календарь ТО: остаток дней и просрочки | P1 | VERIFIED | `service_days_left`, `service_due`, UI-метка |
| A-057 | Изоляция тестов от рабочей БД | P1 | VERIFIED | `KARDON_RESULTS_DB` в conftest |
| A-058 | Сводка хозяйства PDF и раздел «Отчётность» | P1 | VERIFIED | 52 КБ, текст проверен |
| A-059 | Подписи PlantDoc без `___` в истории | P1 | VERIFIED | Corn / rust leaf, тест |
| A-060 | Приватность путей в API наблюдений | P1 | VERIFIED | только имя файла |
| A-061 | Фактические затраты на ТО в экономике | P1 | VERIFIED | `/api/agro/economics`, 3 200 ₽ / 134,5 га |
| A-062 | Вкладки в `/agro` вместо длинной ленты | P1 | VERIFIED | 6 разделов, hash-навигация, 176 тестов |
| A-063 | Порядок в `ml/` и `research/deploy` | P2 | VERIFIED | `ml/fire_smoke/`, README |
| A-064 | Последний план при открытии без создания нового | P1 | VERIFIED | `GET /plans/{id}`, база стабильна |
| A-065 | CSS в `frontend/src/styles/` | P2 | VERIFIED | 14 файлов, порядок сохранён |
| A-066 | Плотность, мобильная адаптация и a11y вкладок | P1 | VERIFIED | tablist/клавиатура, 341 px без overflow |
| A-067 | `Cache-Control: no-cache` для HTML-оболочки | P0 | VERIFIED | тест в `test_web.py` |
| A-068 | Оценка модели на фото хозяйства | P1 | VERIFIED | `eval_farm_folder.py`, smoke 4 фото |
| A-069 | 1С: сопоставление номенклатуры и проверка полей | P1 | VERIFIED | `mapping`, `validate_payload`, 2 теста |
| A-070 | Запуск и сборка одной командой (1.4.2) | P1 | VERIFIED | `START.bat`, `BUILD.bat`, build.ps1 |
| A-071 | Релиз 1.4.2 | P1 | VERIFIED | 134 908 097 байт, `E8F08963…8DC7` |
| A-072 | Дизайн-система LIVING MATTER вместо слоёв CSS | P0 | VERIFIED | `styles/kardon/`, старые файлы удалены |
| A-073 | 3D-герой LivingField с уровнями качества | P1 | VERIFIED | 90 к/с на RTX 3050, 1920/2560/3840 |
| A-074 | Адаптивность 320…5120 на всех маршрутах | P0 | VERIFIED | `tools/audit.py`, переполнения нет |
| A-075 | Инструменты визуального аудита | P1 | VERIFIED | `audit.py`, `contact_sheet.py`, `class_inventory.py` |
| A-076 | Релиз 1.5.0 (новый фронт) | P1 | VERIFIED | 135 071 478 байт, `0257B97F…A317` |
| A-077 | Язык LIVING MATTER на рабочих страницах | P1 | VERIFIED | `ContourBand`, `FieldMap`, `stage.css`, 181 тест |
| A-078 | Релиз 1.5.1 | P1 | VERIFIED | 135 074 472 байт, `2454D306…3939` |
| A-079 | Вкладки агро, сетка снимков, карта покрытия | P1 | VERIFIED | `LeafSpecimen`, `.agro-fleet-strip`, `.photos-toolbar` grid |
| A-080 | Релиз 1.5.2 | P1 | VERIFIED | 135 070 707 байт, `6C4F2A57…894A` |
| A-048 | Реорганизация репозитория (`kardon/`, `research/`, `static/`) | P1 | VERIFIED | 172 теста, запуск API |
| A-049 | Пересборка установщика после реорганизации | P0 | VERIFIED | 128,66 МиБ, `3CAB6337…1E04` |
| A-050 | Пилот на реальных фото хозяйства | P1 | BLOCKED | нет снимков |
| A-051 | Реальная конфигурация 1С | P1 | BLOCKED | нет доступа |
| A-052 | Публикация release candidate | P1 | VERIFIED | prerelease `v1.4.1-agro.20261214`, digest совпал |
| A-053 | Проверка установщика на чистом профиле Windows | P2 | BLOCKED | нет профиля |

## Платформа

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-069 | Сборка под Linux | P1 | IMPLEMENTED | не проверено на Linux |
| B-063 | Сквозная проверка скачивания CSV/PDF/JSON | P2 | PROPOSED | — |
| B-064 | Бенчмарк Detection Lab на размеченном COCO | P2 | PROPOSED | — |
| B-060 | Независимая валидация 4-class fire/smoke | P1 | BLOCKED | нет чистого test-набора |
| B-061 | Улучшить fire-only recall (0,25) | P1 | PROPOSED | нужен датасет |

## KARDON 2.0.0-rc.3

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| C-001 | Аудит PlantDoc: SHA-256 + dHash≤8, конфликтные метки, групповой split | P0 | VERIFIED | `ml/datasets/plantdoc-clean.json`: 2498 фото, 1619/377/502, 0 пересечений групп |
| C-002 | Переобучение и независимая оценка `plantdoc-mobilenetv3-clean` | P0 | VERIFIED | accuracy 0.5817, macro-F1 0.5509, 502 теста; калибровка T=0.8648 |
| C-003 | KARDON Evidence: ядро, API, UI, risk–coverage | P0 | VERIFIED | `kardon/core/evidence_core.py`, `/api/intelligence/evidence/model/...`, Playwright |
| C-004 | BioLab v3: ID растения, повторности, дизайн, калибровка, ДИ разности, g Хеджеса, protocol.json | P0 | VERIFIED | pytest, Playwright, SciPy-сверка `research/verify_biolab_stats.py` |
| C-005 | Удаление legacy-страниц и перенос функций в единый UI | P0 | VERIFIED | алиасы `/agro`, `/app`, `/documents`, `/console` → workspace; WorkspacePage 37,66 КБ |
| C-006 | Motion: View Transitions, анимация научных графиков, risk–coverage chart | P1 | VERIFIED | Playwright (0 ошибок консоли), reduced-motion в CSS |
| C-007 | Пакетный анализ, анализ кадра с архивом, документы в отчётах, план работ/ТО/1С | P0 | VERIFIED | Playwright; demo seed; новых тяжёлых зависимостей нет |
| C-008 | Чистка frontend: legacy-компоненты, неиспользуемые API-обёртки и npm-пакеты | P1 | VERIFIED | ruff/vulture/knip/tsc чисто |
| C-009 | Демо-профиль rc.3 | P1 | VERIFIED | `tools/seed_demo_rc3.py`, демо-профиль создан, PDF/CSV/протокол сгенерированы |
| C-010 | Сборка 2.0.0-rc.3, sidecar smoke, установка в изолированный каталог | P0 | VERIFIED | 143 756 250 байт, SHA-256 `39708937…E354`; установка/запуск/удаление код 0 |
| C-011 | Публикация GitHub Release 2.0.0-rc.3 | P1 | BLOCKED | требуется разрешение владельца |
| C-012 | Реальная валидация агрономами и собственные полевые фото | P0 | BLOCKED | нет данных/доступа |
| C-013 | Authenticode-сертификат и ключ updater | P1 | BLOCKED | нет сертификата/ключа |

## KARDON 2.0.0 FINAL

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| F-001 | Полный комплект моделей и манифест `release-manifest.json` | P0 | VERIFIED | `model_pack.verify` ok: 8 компонентов, 533,8 МБ, 0 mismatch |
| F-002 | Full Offline Installer (sidecar + WebView2 Offline + модели) | P0 | VERIFIED | `KARDON_2.0.0_x64-full-setup.exe`, чистая установка/запуск/удаление |
| F-003 | Первый запуск «KARDON готов к работе» | P0 | VERIFIED | Playwright + установленный sidecar: `mode=ready`, все checks ok |
| F-004 | Полевая EfficientNet-B0 PlantDoc Clean | P0 | VERIFIED | val macro-F1 0.7079; тест 0.7032 / 0.6834; T=0.9166; pytest |
| F-005 | PlantVillage Clean (dHash≤8, group-disjoint, переобучение) | P0 | VERIFIED | 44 732 фото, split 28 963/6 820/8 949, 0 пересечений; 0.9921 / 0.9890 |
| F-006 | KARDON Charts + 3D-чувствительность + 3D-PCA | P1 | VERIFIED | tsc/knip, Playwright 24/24, 0 console errors, скриншоты |
| F-007 | Экономика: водопад, структура, сценарии, чувствительность, поля | P1 | VERIFIED | `/sensitivity` API + Playwright + PDF графики |
| F-008 | BioLab: ДИ, распределения, forest, корреляции, PCA, маски | P1 | VERIFIED | pytest, SciPy-сверка, overlay PNG, Playwright |
| F-009 | ML-аналитика (risk–coverage, reliability, confusion, per-class) | P1 | VERIFIED | API `/api/agro/model`, Playwright, калибровка |
| F-010 | Динамика полей и обзор с демо-профилем | P1 | VERIFIED | Playwright, скриншоты |
| F-011 | PDF-графики в светлой теме | P1 | VERIFIED | PDF экономики/BioLab содержат графики; pytest PDF |
| F-012 | Исправление портативного выбора каталога моделей (Rust) | P0 | VERIFIED | установленный запуск portable: модели найдены, health ok |
| F-013 | Обновление rc.3 → 2.0.0 без потери данных | P0 | VERIFIED | маркерное поле и setup.json сохранены после установки 2.0.0 |
| F-014 | Публикация GitHub Release 2.0.0 | P1 | BLOCKED | требуется разрешение владельца |
| F-015 | Authenticode и приватный ключ updater | P1 | BLOCKED | нет сертификата/ключа |
| F-016 | Полевая валидация агрономами и собственные данные хозяйства | P0 | BLOCKED | нет доступа/данных |

## KARDON 2.0.1 Final Demo Edition

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| D-001 | Встроенный `demo_pack/` (73 материала, 8,11 МиБ) и манифест SHA-256/лицензий | P0 | VERIFIED | `tests/test_demo_experience.py`, `verify_pack`, 74 файла, лицензии и авторы |
| D-002 | Каталог 13 демонстраций и галерея «Демонстрации» | P0 | VERIFIED | Playwright: галерея, featured, master-detail, 0 ошибок консоли |
| D-003 | Реальные сценарии: объекты, пожар/дым, растения, спутник, растительность, 3D, BioLab, экономика, OCR, Evidence, хозяйство, отчёты | P0 | VERIFIED | Playwright + frozen sidecar: YOLOS-tiny 13 детекций, огонь/дым + RetinaNet, диагностика, ExG 72,8%, BioLab 18 измерений, 3D-поверхность/PCA, OCR 8 документов, PDF |
| D-004 | Режим конкурсной демонстрации: быстрая 3 мин, полная 10 мин, научная 7 мин | P1 | VERIFIED | Playwright: свободные переходы, этапы, выход; без автоматических необратимых действий |
| D-005 | Первый запуск: «Начать работу» / «Посмотреть возможности KARDON» | P0 | VERIFIED | Playwright (свежий профиль), UI установленного sidecar |
| D-006 | Изоляция демо-профиля, сброс, скрытие/включение, удаление | P0 | VERIFIED | pytest + Playwright; реальная БД/поля/проекты не изменены; frozen sidecar delete |
| D-007 | Сборка Full Installer 2.0.1 с demo_pack и сохранением 2.0.0 | P0 | VERIFIED | 942 828 745 байт, SHA-256 `545D9443…D66`, установка 1866 файлов, frozen demo prepare 13,4 с, удаление `/S` код 0 |
| D-008 | Документация, скриншоты v201, README/CHANGELOG/release notes | P0 | VERIFIED | `docs/DEMO_EXPERIENCE.md`, release notes 2.0.1, quick-start, 15 webp |
| D-009 | Публикация GitHub Release v2.0.1 | P0 | VERIFIED | https://github.com/siberia-net/siberia-net/releases/tag/v2.0.1 — стабильный Latest, тег v2.0.1 (`cd658c8`), 5 ассетов uploaded, digest установщика совпал, прямой URL 302→200 Content-Length 942828745; v2.0.0 не изменён |
| D-010 | Authenticode/ключ updater | P1 | BLOCKED | нет сертификата/ключа |

## KARDON 3.0.0-rc.1 Platform

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| P-001 | Единая модель предприятия `platform_*`, диалектный слой SQLite/PostgreSQL | P0 | VERIFIED | `tests/test_platform_api.py`, демо-хозяйство 4/4/5/7/4 docs/8 memory/33 records |
| P-002 | Новый обзор хозяйства (KARDON Charts, производство, расходы, внимание) | P0 | VERIFIED | Playwright, farm screenshot, 0 ошибок консоли |
| P-003 | Оборудование: паспорта 8 категорий, KARDON Health, история, инциденты | P0 | VERIFIED | pytest + Playwright; состояния operational/attention/check/fault/retired/insufficient_data |
| P-004 | Демонстрация защитного механизма (синтетика, пауза, подтверждение) | P0 | VERIFIED | pytest + Playwright + frozen sidecar: без подтверждения 403, возобновление только с confirm |
| P-005 | Корпоративная память: FTS5, типы Evidence, связи, история, архив, экспорт, OCR, импорт истории | P0 | VERIFIED | pytest поиск без Ollama, Playwright, CSV/XLSX preview/confirm, duplicate protection |
| P-006 | PostgreSQL: конфиг, шифрование, проверка, переключение, миграция, бэкап, ошибки | P0 | VERIFIED (код/оффлайн) | psycopg в frozen sidecar, недоступный сервер возвращает понятную ошибку; реальный сервер — BLOCKED |
| P-007 | 1С: стенд/OData, 6 сущностей, предпросмотр/подтверждение/дубли/журнал, JSON/XML/CSV | P0 | VERIFIED (стенд) | pytest + Playwright + frozen sidecar; реальная 1С не подключалась |
| P-008 | Земля: поля, память/документы/наблюдения, участок освоения со сметой и PDF | P0 | VERIFIED | pytest, Playwright, PDF |
| P-009 | Производство: растениеводство (реальная диагностика + Evidence), животноводство, птицеводство; BioLab дополнительно | P0/P1 | VERIFIED | pytest + Playwright: модель EfficientNet-B0, 97% Томат/альтернариоз |
| P-010 | KARDON BOX: программная редакция без Tauri, статус сервисов, бэкап, концепт | P1 | VERIFIED | frozen sidecar box status/backup; docs/BOX.md; физический корпус — концепт |
| P-011 | Сокращение поставки: исключены YOLOS/fire-модели, старые экраны; модели 29,1 МБ, установщик 452 385 529 байт | P0 | VERIFIED | установка 2107 файлов, старая установка v1.5.2 не изменена |
| P-012 | Документация для защиты, сценарий, конкуренты, бизнес-модель, скриншоты | P1 | VERIFIED | DEFENSE_GUIDE, DEMO_SCRIPT_3.0, FORMATS, BOX, COMPETITORS, v300-*.webp |
| P-013 | Публикация GitHub Release 3.0.0-rc.1 | P2 | BLOCKED | требуется отдельное разрешение владельца |

## KARDON 3.0.0-rc.2 Genesis Edition

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| G-001 | Реальная проверка PostgreSQL 16.2 и миграция SQLite→PostgreSQL с предпросмотром/копией | P0 | VERIFIED | изолированный PG 16.2: 124 строки, повтор 0/124 конфликта, FTS, backup/verify/restore, возврат SQLite |
| G-002 | Knowledge Core: контекстная хронология, глобальный поиск, фильтры, передача опыта PDF, дубликаты | P0 | VERIFIED | tests/test_genesis_api.py, Playwright, frozen sidecar |
| G-003 | Пакетный импорт/ZIP, SHA-256, журнал и отмена пакета | P0 | VERIFIED | tests + frozen sidecar |
| G-004 | Полный экспорт хозяйства KARDON Farm Archive 1.0 (JSON+документы+изображения+manifest) | P0 | VERIFIED | tests, frozen sidecar |
| G-005 | BOX: журнал, расписание, verify/restore в новое предприятие, готовность/диск, Docker Compose (не проверялся) | P0/P1 | VERIFIED (код) | tests, frozen sidecar; Docker без среды — BLOCKED |
| G-006 | Пользователи/роли опционально, scrypt, сессии, middleware | P1 | VERIFIED | tests, frozen sidecar (401 без токена, 200 с токеном) |
| G-007 | 1С: профили, маппинг, валидация, повтор частичного импорта, выборочная выгрузка | P1 | VERIFIED (стенд) | pytest, frozen sidecar; реальная 1С не подключалась |
| G-008 | Адаптеры (встроенные + JSON-контракт) | P1 | VERIFIED | tests, Playwright, frozen sidecar |
| G-009 | Профили хозяйств и 6 демо-сценариев; удаление учебных данных | P1 | VERIFIED | tests, Playwright, frozen sidecar |
| G-010 | Экономика участков: ₽/га, маржа, окупаемость, чувствительность, сравнение | P1 | VERIFIED | tests, Playwright, frozen sidecar |
| G-011 | Восстановление визуальных наработок v2.0.1 (LivingField, CommandPalette, GeoMap, TerrainViewer) | P0 | VERIFIED | tsc/Vite, Playwright: canvas LivingField, Leaflet, 3D PLY, 0 ошибок консоли |
| G-012 | Концепция физического BOX Start/Pro/Enterprise + SVG + цены-ориентиры | P1 | VERIFIED (док.) | docs/BOX_CONCEPT.md, docs/assets/box-concept.svg, BOX UI |
| G-013 | Документация Genesis: TECH_QA, PILOT_GUIDE, ADAPTERS, RESEARCH_JOURNAL, DEV_INFRA, DEMO/DEFENSE/FORMATS/COMPETITORS | P1 | VERIFIED | файлы созданы/обновлены |
| G-014 | Установщик 3.0.0-rc.2 и проверка frozen sidecar/чистой установки | P0 | VERIFIED | 452 750 819 байт, SHA-256 A6337556…809D; 2118 файлов; удаление код 0; v1.5.2 не изменена |
| G-015 | Публикация GitHub Release 3.0.0-rc.2 | P2 | BLOCKED | требуется отдельное разрешение владельца |

## KARDON 3.0.0-rc.3 Foundation Edition

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| F2-001 | Цифровой паспорт предприятия JSON + PDF из сохранённых данных | P1 | VERIFIED | tests/test_foundation_api.py, Playwright/Passport, frozen sidecar |
| F2-002 | Entity resolution названий и подтверждение связи без автообъединения | P1 | VERIFIED | tests + frozen sidecar (Поле №3 ↔ Поле 3, platform_entity_links) |
| F2-003 | Память решений: context/outcome, история, UI | P1 | VERIFIED | tests + frozen sidecar |
| F2-004 | Адаптеры Foundation: schema_version/required/units/нормализация/дубли/экспорт | P1 | VERIFIED | tests + frozen sidecar (валидация и kardon.normalized/1.0) |
| F2-005 | Опциональный GPU в продукте (`onnx_providers`, CPU fallback) | P0/P2 | VERIFIED (CPU) / GPU BLOCKED | frozen sidecar CPU-диагностика Томат; GPU-ремонт поручен VERITAS, ollama ps пуст |
| F2-006 | Документация Foundation, 1С, правила AGENTS.md | P2 | VERIFIED | docs/FOUNDATION.md, INTEGRATION_1C.md, TECH_QA/ADAPTERS/AGENTS |
| F2-007 | Установщик 3.0.0-rc.3 и финальная регрессия | P0 | VERIFIED | pytest 226 passed; 452 785 325 байт SHA-256 B4A89A36…D3B6; чистая установка 2118 файлов / 384 502 059 байт, код 0 |
| F2-008 | Публикация GitHub Release 3.0.0-rc.3 | P2 | BLOCKED | требуется отдельное разрешение владельца |

## Recovery после 975b76d (2026-12-16)

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| R-001 | build.ps1: только свежий установщик версии, проверка кода Tauri, только известное предупреждение ключа | P0 | VERIFIED | сборка 3.0.0, лог Tauri, установщик 452 781 443 байта |
| R-002 | Доступность вкладок: клавиатура, focus, roving tabindex | P0 | VERIFIED | Playwright ArrowRight/Left в Хозяйстве и Настройках, tsc |
| R-003 | Профили/поиск: guard разделов, без повторной фильтрации, поиск общей библиотеки 3D | P0 | VERIFIED | Playwright + test_shared_terrain_search_is_visible_only_in_work_enterprise |
| R-004 | LocalImagery → земельные участки, запрет для демо; удаление мёртвого MapWorkbench | P1 | VERIFIED | test_parcel_imagery_and_demo_isolation, UI upload, модель 64×48 |
| R-005 | NSIS: установка, первый запуск без Python, модели, перезапуск, обновление с сохранением данных | P0 | VERIFIED (изолированный профиль) | verify_installed/verify_upgrade; чистая Windows VM/сеть недоступны |
| R-006 | Сокращение platform.py/workspace.css по вызовам | P2 | VERIFIED (CSS) / partial (platform.py) | workspace.css 3035 → 1358 строк (−55,3%), CSS 9856 → 8179 (−17,0%), production 59 909 → 58 153 (−2,9%); удалён MapWorkbench и его API-обёртки; UI-аудит и лендинг без ошибок; platform.py массово не переписывался ради миграций |

## KARDON 4 — прикладной поток растений (P0)

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| K4-001 | Пакетные фото растений: API + UI + частичные ошибки + антидубли | P0 | VERIFIED | tests/test_platform_api.py -k "plant or batch_partial": 2 passed; Playwright 1366/2560/390 |
| K4-002 | Карточка поля: фото/сводка/переход/CSV/PDF с evidence | P0 | VERIFIED | Playwright field summary/review; CSV/PDF test; отчёт содержит модель/статус/исправление |
| K4-003 | Ограниченный ночной локальный раннер OpenCode CLI | P0 | VERIFIED | E:\KARDON_WORK\continuation; задачи KARDON4-Continuation / MorningStop, mutex, Pause/Resume/Stop/Status |
| K4-004 | Сборка нового EXE и публикация GitHub Release | P0/P2 | VERIFIED (candidate EXE) / BLOCKED (Release) | EXE 452 768 541 байт SHA-256 `EEC00759…16B9`; frozen sidecar smoke (диагностика/CSV/PDF); публикация Release — только по отдельному разрешению владельца |
| K4-005 | Полная чистовая Windows VM/офлайн-сеть, реальные 1С/PostgreSQL/поля | P1 | BLOCKED | среды/доступа нет; не заявлять как проверенное |
| K4-010 | Материалы участка: реальная загрузка PLY/LAZ/OBJ/GLTF, просмотр, метаданные, отвязка | P0 | VERIFIED | tests/test_platform_api.py parcel_materials; 18 passed; Playwright 1366/390, пусто без fake 3D, консоль 0, overflow 390 ≤0 |
| K4-011 | Свободное место C: ≥100 ГБ безопасной очисткой | P0 | VERIFIED | 75,15 → 100,49 ГБ: старые temp/npm, Apple firmware/backup, 9 KARDON-установщиков перенесены в D:\ARCHIVE\KARDON\downloads-archive |
| K4-012 | Память получает проверенный факт из наблюдения (без дублей) | P0 | VERIFIED | tests: memory_id, confirmed_fact, привязка к полю, повтор не дублирует |
| K4-013 | UI-аудит 8×13 полностью чист | P0 | VERIFIED | 0 переполнений, 0 ошибок консоли; kc-export меню на 320 px |
| K4-014 | Паспорт участка: почвенные/климатические сведения, протокол, пропуски и PDF | P1 | VERIFIED | tests/test_platform_api.py parcel_evidence: 8 passed; предварительные/подтверждённые состояния, отсутствующий показатель не равен 0/норме, PDF содержит те же сведения |
| K4-015 | Компактный калькулятор стоимости обследования поля на существующем backend | P0 | VERIFIED (UI + API) | `FieldEconomicsCalculator` в карточке поля; tests/test_field_economics_api.py: positive/negative/incomplete + PDF/CSV; Playwright desktop+mobile: overflow ≤0, 0 console errors, сохранение сценария; PDF/CSV содержат per-survey строки |
| K4-016 | Классические baseline и единая таблица PlantDoc Clean | P0 | VERIFIED | `ml/training/evaluate_baselines.py`, `ml/training/results/plantdoc-baselines.json`; Dummy 0.0737/0.0051, HOG+LinearSVC 0.1394/0.1033, MobileNetV3 clean 0.5817/0.5510, EfficientNet-B0 0.7032/0.6834; ONNX перепроверен на 502 тестах |
| K4-017 | Финальная сборка KARDON 4.0.0-rc.1 и `Kardon-Windows.zip` | P0 | VERIFIED | `build.ps1` успешно: установщик 452 843 478 B SHA-256 `98AA127F…CF251`, zip 452 968 014 B SHA-256 `F08C7D42…F9AA9`; frozen sidecar smoke (1.82 с, demo 4 поля/7 техники, экономика, PDF); pytest 237 — 233 passed / 4 skipped; tsc+vite чисто; Playwright 0 overflow/0 console errors; GitHub Release не публиковался (нужно отдельное разрешение владельца) |

