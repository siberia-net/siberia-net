# Backlog

Статусы: `PROPOSED`, `APPROVED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`,
`BLOCKED`, `REJECTED`, `SUPERSEDED`.
Приоритет: P0 — блокер, P1 — важно, P2 — позже.


## АПК-конкурс — профиль в KARDON

Концепция, границы и формулы — [docs/agro/CONCEPT_AND_PLAN.md](../docs/agro/CONCEPT_AND_PLAN.md).

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| A-001 | `app/agro/`: контракты, правила, риск, очередь, экспорт | P0 | VERIFIED | 13 тестов, ruff, mypy --strict, демо и экспорт |
| A-002 | API `/api/agro/*` и миграции SQLite | P0 | VERIFIED | 4 теста API, план и экспорт |
| A-003 | Маршрут `/agro`: карта, приоритеты, сравнение очередей | P0 | VERIFIED | 1440/390, 0 ошибок консоли, overflow 0 |
| A-004 | PDF/CSV/JSON/XML и шаблон обмена для 1С:ERP АПК | P1 | PROPOSED | файл открывается, подпись верна |
| A-005 | Реальная CV-модель (ONNX, офлайн) | P1 | PROPOSED | macro-F1 на отложенной выборке |
| A-006 | Профиль «Техосмотр» на общих контрактах | P2 | PROPOSED | отдельные классы и ведомость |
| A-007 | Презентация и демо-сценарий на 10 минут | P1 | PROPOSED | прогон вслух, тайминг |
| A-008 | «Муравьиный» планировщик: феромон, ACO, разведка по энтропии | P0 | VERIFIED | детерминизм по seed, сравнение стратегий |
| A-009 | Статусы плана DRAFT/REVIEW/APPROVED и журнал правок | P0 | VERIFIED | тест: экспорт без APPROVED отклонён |
| A-010 | Демо-видео 90 с и репетиция защиты | P1 | PROPOSED | прогон без интернета |
| A-011 | Навигация из личного кабинета: главная и разделы | P0 | VERIFIED | сайдбар, переход в /agro проверен |
| A-012 | Датасет PlantVillage (CC-BY-SA-3.0), канонические сплиты | P0 | VERIFIED | 38 классов, 43 596 / 10 709, 2 ГБ локально |
| A-013 | Обучение MobileNetV3-Small на RTX 3050 | P0 | VERIFIED | macro-F1 0,9654 на 2 244 тестах, 585 МБ VRAM |
| A-014 | ONNX-инференс, API `/diagnose`, загрузка фото в `/agro` | P0 | VERIFIED | браузер: Apple scab 99,1%, 0 ошибок консоли |
| A-015 | Карточка модели, лицензия и ограничения | P1 | VERIFIED | `docs/agro/MODEL_CARD.md` |
| A-016 | Персистентность наблюдений и планов в SQLite | P1 | VERIFIED | история переживает reload; план и экспорт — перезапуск сервера |
| A-017 | Список последних планов в интерфейсе | P2 | VERIFIED | состояния, задачи, литры, автор |
| A-018 | PDF «Задание на обработку» для утверждённого плана | P1 | VERIFIED | 2 страницы, 55 КБ, русский текст извлекается |
| A-019 | Паспорт поля: SQLite, выбор и создание, привязка наблюдений | P0 | VERIFIED | API-тесты, браузер: «Северное поле» 84,5 га |
| A-020 | EXE/NSIS сборка с новым UI | P0 | VERIFIED | exe 21,6 МБ запущен, health 1.4.1; NSIS 121,35 МиБ |
| A-021 | Схема файлового обмена с 1С | P1 | IMPLEMENTED | `docs/agro/EXCHANGE_1C.md`, не сверена с конфигурацией |
| A-022 | PlantDoc zero-shot: доменный разрыв | P0 | VERIFIED | 236 фото: accuracy 0,2076, macro-F1 0,1416 |
| A-023 | Fine-tune на PlantDoc | P0 | VERIFIED | 27 классов: accuracy 0,5593, macro-F1 0,5384 |
| A-024 | Сценарная экономика на `/agro` | P1 | VERIFIED | цена, потери, ROI; помечено как оценка |
| A-025 | Ночная очередь и Task Scheduler | P0 | VERIFIED | тест `LastTaskResult=0`; build 121,37 МиБ, `web/static` восстановлен |
| A-026 | FTS5-поиск по истории наблюдений | P1 | VERIFIED | `/api/agro/search`, поиск Apple в браузере |
| A-027 | Реестр моделей и выбор активной | P1 | VERIFIED | две модели, F1 в списке, смена активной в браузере |
| A-028 | Обмен с 1С: схема, проверка, журнал, дедупликация | P1 | VERIFIED | XML 200, дубль не журналируется, панель в UI |
| A-029 | Паспорта оборудования: SQLite, API, таблица и форма | P1 | VERIFIED | добавлен «Тестовый культиватор» в браузере |
| A-030 | PlantDoc v2: 12 эпох | P1 | VERIFIED | accuracy 0,6059, macro-F1 0,5965 |
| A-031 | Исправление расписания: 01:00 и недельное обучение | P0 | VERIFIED | NextRun 15.12 01:00; WeeklyTrain 20.12 02:00 |
| A-032 | RAG-ответы со ссылками на записи | P1 | VERIFIED | `/api/agro/ask`, Apple → наблюдение + ссылка |
| A-033 | PDF-паспорт поля с наблюдениями | P1 | VERIFIED | 47 098 байт, 200, ссылка в карточке |
| A-034 | Аномалии оборудования по измерениям | P1 | VERIFIED | score 15,51, UI «есть (1)» |
| A-035 | Мобильная полировка `/agro` | P2 | VERIFIED | 390: overflow 0, scrollWidth 351 |
| A-036 | Роли viewer/operator/expert и запрет утверждения | P1 | VERIFIED | API 403, кнопка disabled в UI |
| A-037 | Модель внутри установщика | P0 | VERIFIED | 128,6 МиБ, exe: available=true |
| A-038 | Пилот PlantDoc v2 на полевых фото | P1 | VERIFIED | 236 фото: 0,5890 / 0,5747, отчёт |
| A-039 | Release candidate и SHA-256 | P1 | VERIFIED | 128,62 МиБ, `2A7130BA…115B2`, не опубликован |
| A-040 | Пакетная проверка до 20 фото | P1 | VERIFIED | batch 200, изображения по sha256 |
| A-041 | Подтверждение/исправление наблюдений | P1 | VERIFIED | confirm → confirmed, correct/reject |
| A-042 | Экспорт подтверждённой разметки JSONL/CSV | P1 | VERIFIED | `/api/agro/training/export` |
| A-043 | OData-адаптер 1С: preview, dry-run, confirm | P1 | VERIFIED | 17 строк; 409/422 проверены |
| A-044 | Пилотный набор фото и манифест | P1 | VERIFIED | тест манифеста, дедупликация sha256 |
| A-045 | HANDOFF и очистка корня | P2 | VERIFIED | нет лишних файлов, ruff чист |
| A-046 | Журнал обслуживания оборудования (API) | P1 | IMPLEMENTED | POST/GET, 24 теста; UI следующий |


## Итерация 26 — KARDON 1.3.0

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| E-016 | UX-реорганизация на семь разделов | P0 | VERIFIED | Chromium 1440×920 и 390×844, overflow 0 |
| E-017 | Единая дизайн-система и motion | P0 | VERIFIED | скриншоты, reduced-motion |
| E-018 | Tauri Updater и latest.json | P0 | VERIFIED | 1.2.9 → 1.3.0, подпись, перезапуск |
| E-019 | Отказ повреждённой подписи | P0 | VERIFIED | «Invalid encoding in minisign data», установщик не запущен |
| E-020 | Единый источник версии | P0 | VERIFIED | 1.3.0 в frontend, Cargo, Tauri, API |
| E-021 | PDF visual diff | P1 | VERIFIED | страницы, области, текст |
| E-022 | Delta backup и восстановление | P1 | VERIFIED | дедупликация, integrity_check ok |
| E-023 | WASM-песочница и менеджер | P1 | VERIFIED | Wasmtime, импорты запрещены, текст |
| E-024 | FTS5 по отчётам и разметке | P1 | VERIFIED | тест поиска |
| E-025 | Workspace restore | P1 | VERIFIED | проект, фильтры, scroll |
| E-026 | Lazy decoding | P1 | VERIFIED | VirtualGrid, только видимые превью |
| E-027 | Локализация RU/EN | P1 | IMPLEMENTED | оболочка, настройки, ключевые экраны |
| E-028 | Portable edition | P2 | VERIFIED | запуск, API 200, локальная data |
| E-029 | Release workflow | P2 | VERIFIED | GitHub Release v1.3.0 опубликован, 5 ассетов |
| E-030 | Linux-приёмка | P0 | BLOCKED | нет целевой Ubuntu |
| E-031 | Запуск без WebView2 и браузерный fallback | P0 | VERIFIED | release exe, process alive, `/workspace` |

## Итерация 25 — продуктовая зрелость

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| E-001 | Разметка: область, линия, текст, undo/redo, перемещение, размер | P0 | VERIFIED | Playwright: 3 пометки, undo/redo, move |
| E-002 | Версии разметки и восстановление | P0 | VERIFIED | API + UI, 2 версии, сравнение слайдером |
| E-003 | Экспорт разметки PNG/PDF/JSON | P0 | VERIFIED | API 200, файлы созданы |
| E-004 | История и сравнение отчётов | P1 | VERIFIED | API 200, PDF с профилем организации |
| E-005 | Виртуализация 10 000 карточек | P0 | VERIFIED | 16 DOM-карточек, 291 элемент, 48,6 МБ heap, p95 22,3 мс |
| E-015 | Пакетные запросы проекта вместо N+1 | P0 | VERIFIED | 10 000 кадров: 68 182 → 65 мс (≈1049×) |
| E-006 | PWA и офлайн-просмотр PDF | P1 | VERIFIED | сохранённый PDF при offline=true — 200 |
| E-007 | Декларативные плагины и CSV-экспорт | P1 | IMPLEMENTED | манифест, разрешения, запуск 200 |
| E-008 | WASM-песочница плагинов | P2 | PROPOSED | не подключалась |
| E-009 | Профиль организации и логотип | P1 | VERIFIED | текст в PDF, подпись верна |
| E-010 | Пакет диагностики без секретов | P1 | VERIFIED | тест: нет БД, токенов и паролей |
| E-011 | Журнал действий и проверка цепочки | P2 | VERIFIED | UI + API |
| E-012 | Первый запуск и снижение технического шума | P2 | VERIFIED | UI Chromium |
| E-013 | Linux deb/AppImage на целевой машине | P0 | BLOCKED | нет Linux-машины |
| E-014 | Установщик на чистом профиле Windows | P0 | BLOCKED | нужен чистый профиль |

## Сделано в bootstrap

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-001 | Документация проекта (13 файлов + AGENTS/README/CHANGELOG) | P0 | VERIFIED | файлы созданы, git commit |
| B-002 | SQLite + FTS5 + sqlite-vec + Ollama память | P0 | VERIFIED | 19 тестов, e2e |
| B-003 | Гибридный поиск RRF (4 канала) | P0 | VERIFIED | `mode=hybrid`, `channels=4` |
| B-004 | Инкрементальная индексация + удаление файлов | P0 | VERIFIED | `tests/test_indexer.py` |
| B-005 | Фильтр секретов при индексации | P0 | VERIFIED | `secret_blocks=1`, ключ не в БД |
| B-006 | Дедупликация записей и checkpoint'ов | P0 | VERIFIED | тесты, e2e |
| B-007 | VERIFIED только с evidence | P0 | VERIFIED | тест |
| B-008 | MCP-сервер (8 инструментов) | P0 | VERIFIED | `development_tools/scripts/mcp_smoke.py` |
| B-009 | Подключение MCP к OpenCode | P0 | VERIFIED | `opencode mcp list` → connected |
| B-010 | Прототип анализа + PDF | P0 | VERIFIED | UI, PDF 157 КБ |
| B-011 | Проверка модели из брифа | P0 | VERIFIED | RESEARCH §5, модель отклонена |
| B-012 | Замена модели на Apache-2.0 классификатор | P0 | VERIFIED | PyroVision, 0.9555 на fire |
| B-013 | UI-проверка в браузере | P0 | VERIFIED | скриншот, 95.5% wildfire |
| B-014 | Git-репозиторий и feature-ветка | P0 | VERIFIED | commit, branch |
| B-015 | Скрипты воспроизведения окружения | P1 | VERIFIED | `tools/setup.ps1` |

## Следующие задачи

| ID | Задача | Приоритет | Статус | Примечание |
|---|---|---|---|---|
| B-016 | Подключить автоматический checkpoint через compaction-hook | P1 | PROPOSED | D-012; нужен TS-плагин и проверка |
| B-017 | Пакетная обработка папки из UI | P1 | PROPOSED | CLI уже умеет |
| B-018 | Валидация классификатора на 30+ кадрах, precision/recall | P1 | PROPOSED | нужен размеченный набор |
| B-019 | Юридическое заключение по AGPL/Ultralytics | P1 | BLOCKED | зависит от владельца проекта |
| B-020 | Детектор с локализацией fire/smoke (bbox) | P1 | BLOCKED | 4 кандидата отклонены (RESEARCH §9) |
| B-021 | Хранить порог и метку источника в записи анализа | P2 | VERIFIED | `ModelInfo.threshold`, `source_id` |
| B-022 | CSV/JSON-экспорт истории | P2 | IMPLEMENTED | CSV-кнопка и JSON на карточке; скачивание не автоматизировано |
| C-001 | OCR сканов и экран «Документы» | P0 | VERIFIED | RapidOCR PP-OCRv5 Cyrillic, 98% |
| C-002 | Гибридный поиск FTS5 + sqlite-vec | P0 | VERIFIED | RRF, 26 фрагментов, fallback |
| C-003 | Обмен разметкой COCO/YOLO/CVAT/LS | P1 | VERIFIED | round-trip тесты |
| C-004 | Шаблоны отчётов и Typst | P1 | VERIFIED | PDF 61 КБ и .typ |
| C-005 | Каталог моделей и VRAM | P1 | VERIFIED | SHA-256, план CPU/GPU |
| B-023 | Ручная привязка кадров к участку и карта | P2 | PARTIAL | карта и выбор области есть; привязки кадра к области нет |
| B-024 | Косметика: обновление счётчиков после анализа | P2 | VERIFIED | `st.rerun` + свежие запросы |
| B-025 | Remote GitHub и PR-процесс | P0 | BLOCKED | нужен URL/доступ от владельца |
| B-026 | Демо-видео и презентация (бриф) | P1 | BLOCKED | после стабилизации и модели |
| B-027 | Интеграция `swarm/`, `security/` | P2 | BLOCKED | вне текущей границы |
| B-031 | Дизайн-система SIBERIA / NET и 4 раздела | P0 | VERIFIED | скриншоты 1920/1366 |
| B-032 | DEMO-карта с 5 маркерами и статусами | P0 | VERIFIED | `tests/test_map.py` |
| B-033 | Архив: фильтры, сортировка, детали, CSV | P0 | VERIFIED | браузер |
| B-034 | PDF в идентичности продукта | P0 | VERIFIED | 2 страницы, 183 КБ |
| B-035 | Единый `FrameAnalysis` и миграция БД | P0 | VERIFIED | 30 тестов |
| B-036 | Дедупликация повторного inference | P1 | VERIFIED | браузер |
| B-037 | Локальные IBM Plex Sans/Mono (OFL) | P1 | VERIFIED | визуально |
| B-038 | Завершить E2E-тест drag-выбора области карты | P2 | PROPOSED | нужен Playwright drag |
| B-039 | Проверить скачивание CSV/PDF/JSON в браузере | P2 | PROPOSED | кнопки сформированы |
| B-040 | Настроить `metricValueFontSize`/плотность под 1366 | P2 | VERIFIED | скриншоты |

## Итерация 03 — multi-model ML

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-041 | Model Registry с SHA-256, лицензиями и статусами | P0 | VERIFIED | `models/registry.json`, тесты |
| B-042 | 7 ONNX-классификаторов PyroVision | P0 | VERIFIED | runtime-прогон всех |
| B-043 | Компонент качества кадра | P1 | VERIFIED | `app/vision/quality.py` |
| B-044 | Эвристика неопределённости | P1 | VERIFIED | `app/vision/uncertainty.py`, UI/PDF |
| B-045 | Агрегация компонентов без каскадных ошибок | P0 | VERIFIED | `app/vision/aggregation.py` |
| B-046 | Два smoke benchmark (OpenFire + аэро) | P0 | VERIFIED | 73 + 60 изображений |
| B-047 | Сохранение baseline из-за domain shift | P0 | VERIFIED | RESEARCH §10 |
| B-048 | Дедупликация по image+model+fingerprint+threshold | P0 | VERIFIED | тест storage |
| B-049 | UI: выбор модели, версия, неопределённость, компоненты | P0 | VERIFIED | браузер |
| B-050 | Промышленная валидация на аэро | P0 | BLOCKED | нет независимого набора |
| B-051 | Калибровка вероятностей на независимом наборе | P1 | PROPOSED | нужен dataset |
| B-052 | Собственный аэро-датасет и дообучение/детектор | P1 | PROPOSED | после лицензий |
| B-053 | Bbox fire/smoke | P1 | BLOCKED | нет валидной модели |

## Итерация 04 — CV quality и Detection Lab

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-054 | Независимый 4-class fire/smoke (ViT ONNX) | P0 | VERIFIED | `tests/test_fire_smoke.py`, UI |
| B-055 | Категории fire/smoke/both/uncertain | P0 | VERIFIED | `schemas.py`, реальный кадр |
| B-056 | D-Fire 4-class smoke benchmark | P0 | VERIFIED | 80 изображений, JSON/MD |
| B-057 | Составной `analysis_key` для dedupe | P0 | VERIFIED | тест storage |
| B-058 | UI/PDF: вероятности и обе модели | P0 | VERIFIED | скриншоты 10, 12 |
| B-059 | Detection Lab (YOLOS, COCO) | P0 | VERIFIED | скриншот 11, `tests/test_lab.py` |
| B-060 | Независимая валидация 4-class | P1 | BLOCKED | нет чистого test-набора |
| B-061 | Улучшить fire-only recall (0.25) | P1 | PROPOSED | нужен датасет/дообучение |
| B-062 | Bbox fire/smoke | P1 | BLOCKED | нет permissive-детектора |
| B-063 | Проверить скачивание CSV/PDF/JSON | P2 | PROPOSED | кнопки сформированы |
| B-064 | Бенчмарк Lab на размеченном COCO-наборе | P2 | PROPOSED | сейчас сравнение на одном кадре |

## Итерация 05 — калибровка, multi-label, детекция

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-065 | Temperature scaling ViT | P0 | VERIFIED | ECE 0.395→0.224 на test-00001 |
| B-066 | Multi-label MobileNetV3 | P0 | REJECTED | fire F1 0.842, smoke FPR 0.775 |
| B-067 | Grounding DINO fire/smoke | P0 | REJECTED | fire AP50 0.159, FP 5/5 |
| B-068 | Detection Lab в главном меню | P0 | VERIFIED | раздел «Обнаружение объектов» |
| B-069 | Bbox fire/smoke | P1 | BLOCKED | нет пригодного детектора |
| B-070 | Независимый multi-label набор | P1 | BLOCKED | D-Fire шарды различаются по распределению |
| B-071 | Калибровка smoke/fire на большем наборе | P1 | PROPOSED | текущая — smoke |

## Итерация 07 — локализация и переносимый релиз

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-081 | Детектор fire/smoke на D-Fire (RetinaNet) | P0 | VERIFIED | AP50 0.68/0.80, UI/PDF |
| B-082 | Source-held-out тест PublicDataset | P0 | VERIFIED | 102 кадра, dedup 775 |
| B-083 | Семантическая сегментация растительности DPT | P1 | VERIFIED | маска + доля, CPU/GPU |
| B-084 | GPU-режим и замеры CPU/GPU | P0 | VERIFIED | CUDA providers, 1.8–10.4× |
| B-085 | YOLOS в ONNX без torch | P1 | VERIFIED | 50 объектов, скорость |
| B-086 | Переносимость и setup-скрипты | P0 | VERIFIED | Windows, другой каталог |
| B-087 | Linux/macOS-проверка | P2 | PROPOSED | скрипты не запускались |
| B-088 | Калибровка confidence детектора | P1 | PROPOSED | по результатам AP/FPR |
| B-089 | Больше ночных/дымных негативов | P0 | PROPOSED | снизить ложные fire |
| B-090 | Второй независимый источник для теста | P0 | PROPOSED | расширить PublicDataset |

## Итерация 06 — качество данных и финальный UX

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-072 | Аудит D-Fire: дубликаты/источники/утечки | P0 | VERIFIED | `dfire-audit.json` |
| B-073 | 4 раздела UI и человеческий язык | P0 | VERIFIED | скриншоты 15–20 |
| B-074 | Технические сведения только в expander | P0 | VERIFIED | UI |
| B-075 | Фактическое скачивание PDF/JSON/CSV/фото | P0 | VERIFIED | Playwright download |
| B-076 | analysis_key с T/препроцессингом/логикой | P0 | VERIFIED | тест |
| B-077 | GPU-провайдер с CPU fallback | P1 | PARTIAL | код; GPU runtime не установлен |
| B-078 | Bbox fire/smoke | P0 | BLOCKED | нет permissive-детектора |
| B-079 | Независимый source-held-out набор | P0 | BLOCKED | 1258 near-dup между шардами |
| B-080 | Fire-only recall / качество на чистом тесте | P1 | PROPOSED | после нового набора |

## Идеи (не одобрены)

| ID | Идея | Приоритет | Статус |
|---|---|---|---|
| B-028 | Сравнение кадров во времени для одного участка | P2 | PROPOSED |
| B-029 | Подпись PDF хешем и журнал целостности | P2 | PROPOSED |
| B-030 | Локальный OCR подписей/метаданных кадра | P2 | PROPOSED |

## Итерация 24 — продуктовый слой

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-060 | Health Center и `/api/diagnostics` | P0 | VERIFIED | API 200, Chromium |
| B-061 | Command palette `Ctrl+K` | P1 | VERIFIED | Chromium, поиск |
| B-062 | Smart culling по dHash и качеству | P1 | VERIFIED | `tests/test_product.py` |
| B-063 | A/B сравнение моделей | P1 | VERIFIED | API на демо-кадре |
| B-064 | Локальный естественный поиск | P1 | VERIFIED | `tests/test_product.py` |
| B-065 | Структурированные ошибки API | P0 | VERIFIED | 404/500 с `code`/`hint` |
| B-066 | Бэкап и восстановление SQLite | P0 | VERIFIED | roundtrip-тест |
| B-067 | Rust параллельный SHA-256 | P1 | VERIFIED | 254 мс / 5000 файлов |
| B-068 | Супервизор sidecar с backoff | P1 | VERIFIED | `cargo check`, release |
| B-069 | Linux Tauri config + CI | P1 | IMPLEMENTED | сборка не проверена на Linux |
| B-070 | MCP read-only инструменты KARDON | P1 | VERIFIED | MCP smoke + вызовы |
| B-071 | Документация для БПЛА и организаций | P1 | VERIFIED | `docs/DRONE_INTEGRATION.md` |
