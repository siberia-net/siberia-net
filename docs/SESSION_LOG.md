# Журнал сессий

Одна запись на существенный этап. Детали проверок — здесь; текущее состояние —
в `HANDOFF.md`.

## 2026-11-26 — Bootstrap проекта и памяти

**Цель.** Создать локальный репозиторий, документацию, постоянную память,
гибридный RAG, MCP и начальный гражданский прототип; провести сквозной тест.

**Среда.** Windows 11, OpenCode v2.3.0, Python 3.14.7, Ollama с
`qwen3-embedding:0.6b`, sqlite-vec 0.1.9, ONNX Runtime 1.32, Streamlit 1.67.
Каталог `E:\Projects\siberia-net`.

**Сделано.**

1. Изучен бриф (4 стр.) и документация OpenCode/Ollama; проверены 5 готовых
   решений памяти (все MIT) — ни одно не покрывает набор, реализован свой сервер.
2. Создана память: FTS5 + vec0 + Ollama, RRF, инкрементальность, дедупликация,
   статусы, checkpoint'ы, фильтр секретов.
3. Создан MCP-сервер (8 инструментов), подключён в `opencode.json`; OpenCode
   показывает `✓ siberia connected`; инструменты вызваны агентом.
4. Создан прототип: загрузка, классификатор wildfire, растительность, SQLite,
   PDF, Streamlit.
5. Проверена модель из брифа — отклонена; выбрана PyroVision (Apache-2.0).
6. Созданы 13 документов, AGENTS.md, README, CHANGELOG, тесты, скрипты.

**Проверки (фактические).**

- `pytest`: **19 passed** (память, чанкинг, индексатор, секреты, растительность,
  пайплайн, PDF).
- `scripts/e2e_memory.py`: сохранение в процессе A → процесс B → семантический
  поиск по перефразировке → факт найден; checkpoint не дублируется. PASS.
- `scripts/mcp_smoke.py`: initialize, 8 tools, save→search, reindex, code search,
  checkpoint. PASS.
- `opencode mcp list`: `✓ siberia connected`.
- Code Mode: `project_memory_status/save/search` вернули данные.
- Реальный fire-кадр `fire_image_100_2_0.jpg`: PyroVision **0.9555**; здоровый
  лес 0.0000; VisDrone (не-fire) 0.6286 — ложное срабатывание зафиксировано.
- Модель из брифа: `best.onnx` и `best.pt` дают `person` на огне (0.838),
  `fire` ≈ 1.8e-7; на VisDrone совпал 1 бокс из 78. Отклонена.
- UI: Streamlit HTTP 200, страница отрендерена, загрузка кадра и результат
  «95.5% wildfire» подтверждены скриншотом.
- PDF: ~157 КБ, кириллица, модель, вероятность, ограничения.
- Производительность: полный анализ кадра **76 мс**, гибридный поиск **45 мс**
  (4 канала), инференс модели ~25 мс.
- Индекс: 50 файлов, **342 чанка**, 0 без эмбеддингов; память: **14 записей**
  (8 APPROVED, 5 VERIFIED, 1 BLOCKED), checkpoint №1.
- Git: `main` → `1d85f7d` (scaffold), feature-ветка → `2698656` (bootstrap).

**Решения.** D-001…D-014 (см. `docs/DECISIONS.md`). Ключевые: свой MCP вместо
готового; `ast` вместо Tree-sitter; ONNX вместо ultralytics; только fire/smoke;
без карты и управления; модель брифа отклонена; PyroVision Apache-2.0.

**Проблемы.**

- Bbox-детекция fire/smoke не работает: нет пригодной модели (FR-07 BLOCKED).
- PyroVision не локализует очаг и даёт ложное срабатывание на VisDrone.
- GitHub remote/PR отсутствуют (нет URL/доступа).
- Автоматический compaction-hook не подключён (D-012).
- Счётчики UI обновляются со следующего взаимодействия (косметика).

**Артефакты.** `.memory/siberia.db`, `data/results.db`, `data/reports/*.pdf`,
`models/pyro_rexnet1_0x.onnx` (вне Git).

## 2026-11-26 — Итерация 02: CV-модуль и профессиональный UI

**Цель.** Законченный демонстрационный модуль: CV, структурированный результат,
визуализация, 4 раздела, карта, архив, PDF, проверка 1920/1366.

**Исследование моделей.** Проверены 4 ONNX-детектора fire/smoke. Все содержат
AGPL-3.0 в метаданных (карточки заявляют MIT/CC-BY); качество: 0 детекций или
невалидные боксы. Локализация остаётся BLOCKED, классификатор PyroVision
сохранён (RESEARCH §9, D-015).

**Сделано.**

1. `FrameAnalysis` + `ModelInfo` + `Detection`: единый контракт, сериализация,
   миграция старой БД, `to_defect_report()` только при известных координатах.
2. `storage.py`: `payload_json`, индексы, backfill legacy, `find_by_sha`.
3. UI SIBERIA / NET: тема, IBM Plex локально, 4 раздела, карта Folium,
   DEMO-состояния, архив, отчёты, дедупликация, PDF/JSON.
4. PDF: новая идентичность, 5 разделов, 2 страницы, кириллица.
5. Screenshots 1920/1366 и PDF в `docs/screenshots/`.
6. AGENTS.md §12: постоянный протокол инженерных отчётов.

**Проверки.**

- `pytest`: **30 passed** (schema, storage, migration, pipeline, map, memory).
- Браузер: 1920×1080 и 1366×768; горизонтального переполнения нет.
- Реальный fire-кадр: 95.5%, карточка результата, PDF/JSON, архив.
- Повторный запуск: «использован существующий результат», новой записи нет.
- PDF: 183 КБ, 2 страницы; текст и значения растительности присутствуют.

**Найденные и исправленные дефекты.**

- `storage.ROOT` указывал на `E:\Projects` → архив писался вне проекта.
  Исправлено, БД перенесена в `data/results.db`.
- Legacy-строки не попадали в статистику → добавлен backfill в `payload_json`.
- Streamlit делал multipage из `ui/pages/` → переименовано в `ui/sections/`.
- Шрифтовой CSS ломал иконки Material → исключён из оверрайда.
- Повторный анализ создавал дубли → дедупликация по sha+порог.
- Счётчики не обновлялись → `st.rerun()` и свежие запросы.

**Проблемы.** Bbox BLOCKED; drag-выбор области не автоматизирован; CSV-скачивание
не проверено; AGPL-риск детекторов.

**Артефакты.** `docs/screenshots/*.png`, `data/reports/*.pdf`, `data/results.db`
(5 уникальных анализов).

## 2026-11-26 — Итерация 03: multi-model ML и benchmark

**Цель.** Модульная ML-система: реестр моделей, независимые компоненты,
воспроизводимое сравнение, обоснованный выбор без подмены baseline.

**Исследование.** `pyronear/pyro-vision` архивирован 2024-04-12; `vision-rd`
активен. Взяты 7 ONNX-классификаторов PyroVision (Apache-2.0) с проверкой
SHA-256. OpenFire: 7143 train / 792 validation, веб-происхождение. Собраны два
smoke-набора: OpenFire validation (73: 33/40) и аэро VanRakshak+VisDrone (60: 30/30).

**Сделано.**

1. `models/registry.json`, 7 карточек, `vision/model_registry.py` с hash-check.
2. `vision/classifier.py` — выбор модели по model_id, fingerprint в результате.
3. `vision/quality.py`, `uncertainty.py`, `aggregation.py`; `FrameAnalysis`
   получил `uncertainty`/`components`, `ModelInfo` — fingerprint/architecture.
4. Dedupe: image+model+fingerprint+threshold; старые записи не переиспользуются.
5. UI: выбор модели, неопределённость, компоненты; PDF — версия/fingerprint.
6. Benchmark: `vision/evaluation.py`, два подготовочных скрипта, отчёты JSON/MD.
7. 10 новых тестов (всего 40).

**Результаты (реальные).**

- OpenFire: RexNet1.5x F1 0.923 / Acc 0.931; baseline 0.844 / 0.863.
- Аэро: RexNet1.5x F1 0.304; baseline 0.481; лучший RexNet1.3x 0.500 — всё
  близко к случайному уровню.
- Domain shift подтверждён; baseline **сохранён**. Ни одна модель не VALIDATED.
- Реальный fire-кадр baseline: 0.9555, uncertainty 0.209 (low).

**Ошибки/ограничения.**

- Первый прогон benchmark выбрал RexNet1.5x по OpenFire; проверка на аэро
  показала деградацию → выбор пересмотрен, baseline возвращён.
- Один UI-запуск упал из-за отсутствующего `ModelInfo.architecture`; поле
  добавлено, тесты и повторный запуск прошли.
- Аэро-набор не является независимым тестом; лицензии исходных изображений
  неоднозначны; bbox по-прежнему BLOCKED.

**Проверки.** 40 тестов; runtime 7 моделей; benchmark 73+60 изображений;
UI 1920×1080; PDF 2 страницы; dedupe с моделью/порогом.

**Артефакты.** `benchmarks/results/*`, `models/registry.json`,
`models/model_cards/*`, `models/README.md`.

## 2026-11-26 — Итерация 04: CV quality и Detection Lab

**Цель.** Независимый fire/smoke (4 класса), честное состояние `uncertain`,
bbox-локализация при наличии пригодной модели, учебная лаборатория детекции.

**Исследование.** PyroVision — единственное семейство бинарных моделей.
Найдены независимые Apache-2.0 классификаторы `shawnmichael/*` с классами
None/Fire/Smoke/Smoke and Fire. D-Fire test (CC0 upstream) использован для
4-class smoke benchmark. Готовых fire/smoke-детекторов с разрешительной
лицензией нет — bbox BLOCKED. Для Lab выбраны YOLOS-tiny/small (Apache-2.0,
COCO).

**Сделано.**

1. ViT-B/16 экспортирован в ONNX (343 МБ, parity 2.4e-7), добавлен в registry.
2. `vision/fire_smoke.py` + компонент в aggregation; `uncertain` при
   confidence<0.50, margin<0.10 или расхождении с baseline.
3. Контракт: fire/smoke/fire_and_smoke/uncertain; status/component statuses.
4. `analysis_key` (обе модели + пороги) для dedupe; старые записи не
   переиспользуются без ключа.
5. UI/PDF: вероятности 4 классов, обе модели, fingerprint, компоненты.
6. D-Fire 4-class benchmark (80 изображений) и отчёты.
7. `lab/` — отдельное приложение YOLOS-tiny/small с реальными bbox.
8. 4 новых теста (всего 44).

**Результаты.**

- ViT 4-class: accuracy 0.700, macro F1 0.673; binary F1 0.931, FPR 0.10.
- Per-class F1: none 0.818, smoke 0.800, both 0.704, fire 0.370.
- Binary vs baseline: D-Fire 0.931/0.864; OpenFire 0.831/0.844; аэро 0.605/0.481.
- Реальный fire-кадр: ViT fire_and_smoke 0.46 → итог `uncertain`; baseline 0.9555.
- Lab: YOLOS-tiny 260 мс, 67 детекций (20 показано), RAM Δ 45 МБ.

**Исправленные ошибки.**

- Dedupe не учитывал вторую модель → `analysis_key`.
- Бинарный wildfire мог трактоваться как fire/smoke → отдельный компонент и
  `uncertain`.
- Fire/smoke подписи были ниже изображения → перенесены вверх.
- Lab рисовал 60+ подписей → top-N (20 по умолчанию).

**Ограничения.** D-Fire: возможна утечка train/test, fire-only recall 0.25;
нет независимой промышленной валидации/калибровки; bbox fire/smoke BLOCKED;
CSV/PDF/JSON скачивание не проверено кликом; remote отсутствует.

**Артефакты.** `models/vit_fire_smoke.onnx` (вне Git), `benchmarks/results/dfire-4class-*`,
`lab/`, скриншоты 10–12.

## 2026-11-26 — Итерация 05: калибровка, multi-label, open-vocabulary детекция

**Цель.** Улучшить качество отдельных классов, проверить multi-label и реальную
локализацию огня/дыма, встроить Detection Lab в меню.

**Multi-label.** MobileNetV3-Small (2 логита fire/smoke), обучение на D-Fire
test-00000+00002 (2871 изображений), stratified split, балансировка классов,
4 эпохи CPU. Validation: macro F1 0.907, fire 0.912, smoke 0.901; пороги
fire 0.40 / smoke 0.45 (FPR ≤ 0.15). Независимый test-00001: fire F1 0.842
(лучше ViT 0.794), smoke F1 0.505, macro 0.674, any-hazard F1 0.721, но
smoke FPR 0.775 и any FPR 0.90. **Отклонено**, ViT сохранён.

**Калибровка.** Temperature scaling ViT: T=1.7 (fit 200 изображений test-00002),
test-00001 ECE 0.395→0.224, NLL 1.788→1.339, accuracy 0.475 без изменений.
T записан в registry и применяется в runtime.

**Детекция.** Grounding DINO tiny (Apache-2.0), prompt «fire. smoke.», 20
изображений D-Fire: fire AP@50 0.159 / AP@50:95 0.074; smoke 0.673 / 0.467;
FP images 5/5; latency 6.5 с. **Отклонено**, bbox fire/smoke BLOCKED.

**UI.** Detection Lab встроен как раздел «Обнаружение объектов» (5-й пункт меню),
standalone сохранён. Проверено 1920×1080 и 1366×768, скриншоты 13–14.

**Проверки.** 44 теста; калибровка/ECE; multi-label и detector метрики;
UI-навигация; изоляция Lab (нет БД/DefectReport/карты).

**Ограничения.** Нет пригодного fire/smoke-детектора; multi-label FPR;
D-Fire shard shift; нет промышленной валидации/калибровки; remote отсутствует.

**Артефакты.** `benchmarks/results/dfire-multilabel-*`,
`benchmarks/results/fire-smoke-calibration.json`,
`benchmarks/results/fire-smoke-detector-*`, скрипты train/eval/calibrate.

## 2026-11-26 — Итерация 06: качество данных и финальный UX

**Цель.** Проверить качество данных, закрыть технический шум в UI, проверить
реальные скачивания, исправить кеш и подготовить GPU fallback.

**Аудит D-Fire.** 4306 изображений: 0 exact duplicates; 13 075 near-duplicate
пар внутри шардов (AoF-серии); 1 258 cross-shard пар, из них 1034 между
test-00000 и test-00001. Источники: 00000 — AoF, 00002 — WEB, 00001 — смесь.
Вывод: test-00001 **не независим**; прежние метрики — smoke с загрязнением.

**UX.** 4 раздела (Обзор, Анализ, Объекты, Архив); отдельная страница отчётов
удалена. Человеческое заключение («Нужна дополнительная проверка»), признаки
огня/дыма, предупреждения. ID/SHA/fingerprint/компоненты — в «Технических
сведениях». Объекты: настройки свёрнуты, категории/количество, скачивание
аннотированного фото.

**Кеш.** `analysis_key` теперь включает версию логики 2.0, baseline/fire-smoke
модели, SHA-256 весов, пороги, T=1.7 и JSON препроцессинга. Добавлен тест;
45 тестов.

**Скачивания.** Playwright перехватил реальные файлы: PDF 2 стр. с кириллицей,
JSON с корректными полями, CSV с кириллическим заголовком, фото и
аннотированное фото 960×540.

**GPU.** RTX 3050 8 GB и драйвер есть; torch/ORT — CPU. `vision/runtime.py`
запрашивает CUDA, если провайдер доступен, иначе CPU; CUDA-пакеты не
устанавливались, GPU-бенчмарк не заявлен.

**Ограничения.** Bbox fire/smoke BLOCKED; независимого теста нет; GPU не
проверен; fire-only recall/multi-label FPR; remote отсутствует.

**Артефакты.** `benchmarks/results/dfire-audit.json`, скриншоты 15–20.

## 2026-11-27 — Итерация 07: локализация, GPU и переносимый релиз

**Цель.** Реальный прогресс ML: локализация огня/дыма, семантика растительности,
фактический GPU, переносимость и воспроизводимость.

**Детектор.** Скачан официальный train D-Fire (9 parquet, 15 189 кадров).
RetinaNet-ResNet50-FPN (torchvision, BSD-3-Clause), 512 px, 10 эпох на RTX 3050.
Source-held-out PublicDataset (102 кадра): smoke AP50 0.802, fire 0.676;
AP50:95 0.470/0.234; FPR@0.5 6.5%. test_mixed (660): 0.782/0.637, FPR 0.7%.
FasterRCNN-MobileNetV3 (2 483 кадра): AP50 0.688/0.506, FPR@0.5 32%; ONNX
не экспортируется → негативный результат.

**Сегментация.** DPT-Large ADE20K (Apache-2.0) в ONNX: маска и доля
растительности; 40.3% против 43.4% RGB на аэроснимке. CPU 2.81 с, GPU 0.27 с.

**GPU.** `.venv-gpu` + onnxruntime-gpu 1.32, CUDA 13.5, cuDNN 9.28,
`ort.preload_dlls`. Ускорение: ViT 9.4×, детектор 7.4×, DPT 10.4×, YOLOS 9.0×,
baseline 1.8×. Провайдер CUDA подтверждён в каждой сессии.

**YOLOS.** Экспорт в ONNX; «Объекты» без torch/transformers. 50 объектов на
VisDrone, CPU 283 мс / GPU 31 мс.

**Переносимость.** Относительные пути, env-переопределения БД, запуск из C:\ и
с кириллицей; `setup.ps1`/`setup.sh`, `start.*`, раздельные requirements;
`opencode.json` вне Git.

**Проверки.** 50 тестов; PDF 3 стр., JSON с 3 детекциями, фото и аннотация
скачаны в браузере; скриншоты 21–27.

**Ограничения.** AP fire на 39 боксах, ночные блики, Linux/macOS не запускались,
GPU только RTX 3050.

**Артефакты.** `benchmarks/results/dfire-retinanet-*.json`,
`dfire-detector-*.json`, `runtime-cpu/gpu-*.json`, `models/*.json`,
`docs/screenshots/21-27`.

## 2026-11-27 — Нейтральное оформление репозитория

**Цель.** Убрать персональные формулировки и оставить техническую документацию.

- `README_SULTAN.md` переименован в `docs/DEVELOPMENT_LOG.md`; история итераций
  сохранена, персональные разделы и статусы удалены.
- Удалён `AUTHORS.md`; из README убран раздел Founders & Authors, из
  CONTRIBUTING — упоминания ролей.
- `AGENTS.md`: §13 переведён в нейтральный DEVELOPMENT LOG, §14 оставлен только
  как правило корректного авторства коммитов; метка `[FOUNDER]` заменена на
  `[OWNER]`.
- Исторические `docs/TEAM.md`, `docs/CONCEPT.md`, `docs/VISION.md`,
  `docs/DECISIONS.md`, `docs/ROADMAP.md` приведены к техническим формулировкам.
- Release notes обновлены; код и ML-функциональность не менялись.
- Проверка: `pytest` 50 passed; поиск персональных упоминаний не находит
  избыточных ссылок.
