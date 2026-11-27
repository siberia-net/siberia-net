# Требования

Статусы: `PROPOSED`, `APPROVED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`,
`BLOCKED`, `REJECTED`. `VERIFIED` — только после фактического запуска.
Метки происхождения: `[BRIEF]`, `[FOUNDER]`, `[PROPOSAL]`, `[ASSUMPTION]`.

## 1. Функциональные требования

### 1.1 Прототип анализа изображений

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-01 | Загрузка разрешённых изображений (jpg/jpeg/png/webp/bmp/tif) | [FOUNDER] | VERIFIED | `vision.pipeline.analyze_image` на 8 кадрах |
| FR-02 | Предобработка: EXIF-поворот, RGB, ограничение размера | [FOUNDER] | VERIFIED | `vision/pipeline.py`, `vision/vegetation.py` |
| FR-03 | Отображение результатов и уверенности модели | [FOUNDER] | VERIFIED | UI в браузере: загрузка → 95.5% wildfire |
| FR-04 | Хранение результатов анализа в SQLite | [FOUNDER] | VERIFIED | `data/results.db`, 5 уникальных записей |
| FR-05 | PDF-отчёт с временем, кадром, уверенностью, ограничениями | [BRIEF] | VERIFIED | `data/reports/*.pdf` (183 КБ, 2 стр.) |
| FR-06 | Фиксация ограничений модели в каждом результате и отчёте | [FOUNDER] | VERIFIED | поле `limitations` + раздел 4 PDF |
| FR-07 | Детекция fire/smoke с локализацией (bbox) | [BRIEF] | BLOCKED | модель брифа даёт `person` на огне; нужна валидная модель |
| FR-08 | Индексная оценка растительности (ExG/VARI/GLI, сетка 3×3) | [PROPOSAL] | VERIFIED | `vision/vegetation.py`, синтетические и реальные кадры |
| FR-09 | Исключение классов person/vehicle/timber_truck/elephant | [FOUNDER] | VERIFIED | `tests/test_pipeline.py`, константа `ALLOWED_CLASSES` |
| FR-10 | Детерминированный результат без сети (кроме локальной Ollama) | [FOUNDER] | VERIFIED | анализ работает офлайн |
| FR-31 | ML-вероятность wildfire по кадру (классификация) | [PROPOSAL] | VERIFIED | PyroVision: fire 0.9555, лес 0.0000, 76 мс |

### 1.2 Память проекта

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-11 | SQLite + FTS5 BM25 | [FOUNDER] | VERIFIED | 158 чанков, русский поиск |
| FR-12 | Векторный поиск sqlite-vec | [FOUNDER] | VERIFIED | `vec_version v0.1.9`, KNN |
| FR-13 | Ollama `qwen3-embedding:0.6b`, 1024 dim | [FOUNDER] | VERIFIED | `/api/embed`, `dim=1024` |
| FR-14 | Гибридное ранжирование RRF | [FOUNDER] | VERIFIED | `mode=hybrid`, 2–4 канала |
| FR-15 | Инкрементальная индексация по sha256 | [FOUNDER] | VERIFIED | повторный `index`: `changed=0` |
| FR-16 | Удаление записей удалённых файлов | [FOUNDER] | VERIFIED | `tests/test_indexer.py` (`removed=1`) |
| FR-17 | Дедупликация записей по хешу | [FOUNDER] | VERIFIED | `deduplicated=true` на повторе |
| FR-18 | Статусы PROPOSED…SUPERSEDED | [FOUNDER] | VERIFIED | валидация в `api.save` |
| FR-19 | VERIFIED только с фактической проверкой | [FOUNDER] | VERIFIED | без evidence → `IMPLEMENTED` + warning |
| FR-20 | Checkpoint с 7 полями + дедупликация | [FOUNDER] | VERIFIED | `api.checkpoint`, повтор не создаёт дубль |
| FR-21 | Ссылки на исходные файлы и строки | [FOUNDER] | VERIFIED | `source_path`, `source_lines` |
| FR-22 | Автор, дата, git-коммит | [FOUNDER] | VERIFIED | поля записи, `2698656` |
| FR-23 | Запрет индексации секретов и `.env` | [FOUNDER] | VERIFIED | `secret_blocks=2`, ключ отсутствует в БД |
| FR-24 | Деградация до FTS5 без Ollama | [FOUNDER] | VERIFIED | `tests/test_memory.py`, `test_indexer.py` |
| FR-25 | Tree-sitter для символов «по возможности» | [FOUNDER] | VERIFIED (замена) | Python `ast` точнее; решение D-006 |

### 1.3 MCP и интеграция

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-26 | Локальный MCP-сервер с 7 обязательными инструментами | [FOUNDER] | VERIFIED | `scripts/mcp_smoke.py` |
| FR-27 | Подключение только к этому проекту | [FOUNDER] | VERIFIED | `opencode mcp list` → `✓ siberia connected` |
| FR-28 | Агент находит решение/источник/код и сохраняет результат | [FOUNDER] | VERIFIED | MCP smoke: save→search→code search |
| FR-29 | Восстановление после перезапуска процесса | [FOUNDER] | VERIFIED | `scripts/e2e_memory.py` (3 процесса) |
| FR-30 | Checkpoint перед сжатием контекста | [FOUNDER] | IMPLEMENTED | документированный hook есть; плагин не подключён (D-012) |

### 1.4. Интерфейс, архив и отчётность (итерация 02)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-32 | Четыре раздела: Обзор, Анализ, Архив, Отчёты | [FOUNDER] | VERIFIED | скриншоты 1920/1366 |
| FR-33 | Карта с 5 DEMO-маркерами и статусами active/charging/failed/compromised | [BRIEF] | VERIFIED | `tests/test_map.py`, скриншот |
| FR-34 | Выбор прямоугольной области просмотра без маршрутов | [FOUNDER] | PARTIAL | Draw-плагин и парсер bounds; ручной drag не автоматизирован |
| FR-35 | Архив: поиск, фильтры, сортировка, просмотр, CSV | [FOUNDER] | VERIFIED | браузер, `tests/test_storage.py` |
| FR-36 | Раздел отчётов с предпросмотром и скачиванием PDF | [FOUNDER] | VERIFIED | браузер, PDF 183 КБ |
| FR-37 | Единый `FrameAnalysis`, безопасная миграция старой БД | [FOUNDER] | VERIFIED | `tests/test_schema.py`, `test_storage.py` |
| FR-38 | Никаких вымышленных bbox и координат | [FOUNDER] | VERIFIED | нет detections; lat/lon только вручную |
| FR-39 | Повторный анализ того же кадра не создаёт дубль | [FOUNDER] | VERIFIED | браузер: «использован существующий результат» |
| FR-40 | Отсутствие горизонтального переполнения на 1920×1080 и 1366×768 | [FOUNDER] | VERIFIED | скриншоты в `docs/screenshots/` |
| FR-41 | Локальные шрифты IBM Plex Sans/Mono (OFL), без CDN | [FOUNDER] | VERIFIED | `ui/static/fonts/`, визуальная проверка |
| FR-42 | Интерфейс обновляется сразу после сохранения результата | [FOUNDER] | VERIFIED | `st.rerun()` + свежие SQL-запросы |
| FR-43 | PDF в визуальной идентичности SIBERIA / NET | [FOUNDER] | VERIFIED | 2 страницы, см. screenshots 08–09 |
| FR-44 | Экспорт CSV отфильтрованного архива | [FOUNDER] | IMPLEMENTED | кнопка сформирована; скачивание не автоматизировано |

### 1.5. Multi-model ML и benchmark (итерация 03)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-45 | Model Registry с лицензиями, SHA-256 весов, статусами | [FOUNDER] | VERIFIED | `models/registry.json`, `tests/test_registry.py` |
| FR-46 | 7 ONNX-классификаторов с проверкой весов | [FOUNDER] | VERIFIED | runtime-прогон всех 7, hashes |
| FR-47 | Выбор модели без замены baseline без измеримой пользы | [FOUNDER] | VERIFIED | два benchmark, baseline сохранён |
| FR-48 | Воспроизводимый benchmark с accuracy/P/R/F1/CM/FPR/временем/RAM | [FOUNDER] | VERIFIED | `benchmarks/results/*`, 2 набора |
| FR-49 | Оценка неопределённости (эвристика, не калибровка) | [PROPOSAL] | VERIFIED | `vision/uncertainty.py`, UI/PDF |
| FR-50 | Независимый компонент качества кадра | [PROPOSAL] | VERIFIED | `vision/quality.py`, тесты |
| FR-51 | Агрегация компонентов в `FrameAnalysis.components` | [FOUNDER] | VERIFIED | `vision/aggregation.py`, UI/PDF |
| FR-52 | Дедупликация по image+model+fingerprint+threshold | [FOUNDER] | VERIFIED | `tests/test_storage.py` |
| FR-53 | UI: выбор модели, версия/fingerprint, неопределённость, компоненты | [FOUNDER] | VERIFIED | браузер, скриншот |
| FR-54 | Никаких вымышленных bbox/координат | [FOUNDER] | VERIFIED | detections пусты, локализация none |
| FR-55 | Два smoke benchmark: OpenFire и аэро; без подмены теста | [FOUNDER] | VERIFIED | 73 и 60 изображений, манифесты |
| FR-56 | Baseline сохранён из-за domain shift | [FOUNDER] | VERIFIED | RESEARCH §10, registry note |

### 1.6. 4-class fire/smoke и Detection Lab (итерация 04)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-57 | Независимый 4-class fire/smoke (none/fire/smoke/both) | [FOUNDER] | VERIFIED | ViT ONNX, `tests/test_fire_smoke.py` |
| FR-58 | Не выдавать бинарный wildfire за fire/smoke | [FOUNDER] | VERIFIED | отдельные компоненты, UI/PDF |
| FR-59 | Категория `uncertain` при низкой уверенности/расхождении | [FOUNDER] | VERIFIED | aggregation, реальный fire-кадр |
| FR-60 | Различать no detection / no result / uncertain / error | [FOUNDER] | VERIFIED | category+status+components |
| FR-61 | Дедупликация по baseline+fs моделям и порогам | [FOUNDER] | VERIFIED | `analysis_key`, тест storage |
| FR-62 | UI: вероятности fire/smoke, обе модели, версия, fingerprint | [FOUNDER] | VERIFIED | браузер, скриншот 10 |
| FR-63 | PDF: fire/smoke вероятности и модель | [FOUNDER] | VERIFIED | PDF 2 стр., скриншот 12 |
| FR-64 | D-Fire 4-class smoke benchmark с реальными метриками | [FOUNDER] | VERIFIED | 80 изображений, JSON/MD |
| FR-65 | Обоснованное улучшение: ViT на D-Fire/аэро, baseline сохранён | [FOUNDER] | VERIFIED | RESEARCH §11 |
| FR-66 | Bbox fire/smoke | [BRIEF] | BLOCKED | нет permissive-детектора |
| FR-67 | Отдельный Detection Lab с реальными COCO bbox | [FOUNDER] | VERIFIED | `lab/`, скриншот 11 |
| FR-68 | Lab: person/car/truck/bus/motorcycle/bicycle, без лиц/трекинга/гео | [FOUNDER] | VERIFIED | `tests/test_lab.py`, UI |
| FR-69 | Lab не связан с DefectReport/БД/картой | [FOUNDER] | VERIFIED | архитектура, код |
| FR-70 | Совместимость старых записей без новых полей | [FOUNDER] | VERIFIED | 44 теста, архив |

### 1.7. Калибровка, multi-label и детекция (итерация 05)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-71 | Калибровка вероятностей ViT (temperature scaling) | [FOUNDER] | VERIFIED | T=1.7; ECE 0.395→0.224 на test-00001 |
| FR-72 | Сравнить multi-label fire/smoke с 4-class | [FOUNDER] | VERIFIED (negative) | fire F1 0.842, smoke FPR 0.775 → отклонено |
| FR-73 | Оценить open-vocabulary fire/smoke детектор | [FOUNDER] | VERIFIED (negative) | GDINO fire AP50 0.159, FP 5/5 → отклонён |
| FR-74 | Bbox fire/smoke | [BRIEF] | BLOCKED | нет пригодного permissive-детектора |
| FR-75 | Detection Lab в главном меню | [FOUNDER] | VERIFIED | раздел «Обнаружение объектов», скриншоты 13/14 |
| FR-76 | Изоляция Detection Lab от БД/DefectReport/карты | [FOUNDER] | VERIFIED | код, архитектура |
| FR-77 | Не выдавать калибровку за рост accuracy | [FOUNDER] | VERIFIED | accuracy 0.475 не изменилась |
| FR-78 | Не объявлять multi-label улучшением при FPR 0.90 | [FOUNDER] | VERIFIED | RESEARCH §12 |

### 1.8. Финальная стабилизация UX и данных (итерация 06)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-79 | 4 раздела: Обзор, Анализ, Объекты, Архив | [FOUNDER] | VERIFIED | браузер, скриншоты 15–20 |
| FR-80 | Отчёты встроены в результат/архив | [FOUNDER] | VERIFIED | PDF/JSON кнопки |
| FR-81 | Технические поля скрыты в «Технические сведения» | [FOUNDER] | VERIFIED | UI |
| FR-82 | Фактическое скачивание PDF/JSON/CSV/аннотации | [FOUNDER] | VERIFIED | Playwright download, файлы проверены |
| FR-83 | analysis_key учитывает T, препроцессинг, версию логики | [FOUNDER] | VERIFIED | тест конфигурации |
| FR-84 | Аудит D-Fire: дубликаты, near-duplicates, источники | [FOUNDER] | VERIFIED | `benchmarks/results/dfire-audit.json` |
| FR-85 | GPU-провайдер с CPU fallback | [FOUNDER] | PARTIAL | код есть; GPU runtime не установлен |
| FR-86 | Bbox fire/smoke | [BRIEF] | BLOCKED | нет пригодного детектора |
| FR-87 | Независимость test-данных подтверждена | [FOUNDER] | REJECTED | 1258 cross-shard near-duplicates |
| FR-88 | «Объекты»: скачивание аннотированного фото | [FOUNDER] | VERIFIED | Playwright |

### 1.9. Локализация, сегментация и переносимость (итерация 07)

| ID | Требование | Источник | Статус | Проверка |
|---|---|---|---|---|
| FR-89 | Реальные bbox огня/дыма | [BRIEF] | VERIFIED | RetinaNet, UI/PDF/JSON |
| FR-90 | Метрики на source-held-out наборе | [FOUNDER] | VERIFIED | AP50 0.68/0.80, `dfire-retinanet-*.json` |
| FR-91 | Маска растительности (семантика) | [FOUNDER] | VERIFIED | DPT-Large, скриншот 23 |
| FR-92 | CPU/GPU-режимы без конфликта пакетов | [FOUNDER] | VERIFIED | `.venv` / `.venv-gpu`, providers CUDA |
| FR-93 | Фактическое ускорение GPU | [FOUNDER] | VERIFIED | 1.8–10.4×, `runtime-*.json` |
| FR-94 | Переносимость путей и запуск из другого каталога | [FOUNDER] | VERIFIED | Windows, кириллица, C:\ |
| FR-95 | Установка одной командой | [FOUNDER] | VERIFIED | `setup.ps1`, скриншоты |
| FR-96 | YOLOS без torch на рантайме | [FOUNDER] | VERIFIED | ONNX, 50 объектов |
| FR-97 | Воспроизводимость ML-экспериментов | [FOUNDER] | VERIFIED | `docs/ML_EXPERIMENTS.md`, манифесты |
| FR-98 | Linux/macOS-запуск | [FOUNDER] | PARTIAL | скрипты есть, не запускались |

## 2. Нефункциональные требования

| ID | Требование | Статус | Примечание |
|---|---|---|---|
| NFR-01 | Только локальные вычисления, без платных API | VERIFIED | Ollama + ONNX CPU |
| NFR-02 | Windows 11, Python 3.12+ | VERIFIED | Python 3.14.7, venv |
| NFR-03 | Воспроизводимость окружения | VERIFIED | `requirements.txt`, `scripts/setup.ps1` |
| NFR-04 | Отсутствие секретов в Git | VERIFIED | скан staged-файлов: только тестовые фикстуры |
| NFR-05 | Понятный небольшой код, без тяжёлого frontend | VERIFIED | ~1.9k строк Python |
| NFR-06 | Анализ кадра на CPU ≤ 5 с | VERIFIED | 76 мс полный пайплайн, 25 мс модель |
| NFR-07 | Память отвечает ≤ 2 с при < 5k записей | VERIFIED | 45 мс гибридный поиск (4 канала) |
| NFR-08 | Лицензии зависимостей проверены | IN_PROGRESS | модель: конфликт Apache/AGPL (D-013) |
| NFR-09 | Документация как источник истины | VERIFIED | 13 файлов + AGENTS/README/CHANGELOG |
| NFR-10 | Экономия контекста (RAG, без полного чтения репозитория) | VERIFIED | индекс + MCP |

## 3. Критерии приёмки текущего этапа

- [x] локальный Git-репозиторий и feature-ветка;
- [x] заполненная документация без дублирования;
- [x] постоянная SQLite-память;
- [x] рабочие локальные эмбеддинги;
- [x] гибридный RAG-поиск;
- [x] MCP-сервер и smoke-тест протокола;
- [x] индексация исходных файлов;
- [x] сохранение checkpoint и дедупликация;
- [x] восстановление факта после перезапуска процесса;
- [x] начальный прототип анализа + PDF;
- [x] подключение MCP в `opencode.json` и проверка `opencode mcp list`;
- [x] UI-проверка в браузере (1920×1080 и 1366×768, скриншоты);
- [x] четыре раздела, карта, архив, отчёты, PDF-идентичность;
- [x] единый `FrameAnalysis` и миграция без потери данных;
- [ ] замена/исправление модели детекции (блокер FR-07).

## 4. Вне границ (не реализовывать сейчас)

- управление БПЛА, pymavlink, полётные задания;
- роевая логика, автоподмена, изоляция;
- трекинг людей/транспорта, распознавание лиц;
- спутниковая карта и кнопки аварий из брифа;
- облачные API и платные сервисы;
- обучение большой модели с нуля.
