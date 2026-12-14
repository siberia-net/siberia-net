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
- `development_tools/scripts/e2e_memory.py`: сохранение в процессе A → процесс B → семантический
  поиск по перефразировке → факт найден; checkpoint не дублируется. PASS.
- `development_tools/scripts/mcp_smoke.py`: initialize, 8 tools, save→search, reindex, code search,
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

**Решения.** D-001…D-014 (см. `progress/DECISIONS.md`). Ключевые: свой MCP вместо
готового; `ast` вместо Tree-sitter; ONNX вместо ultralytics; только fire/smoke;
без карты и управления; модель брифа отклонена; PyroVision Apache-2.0.

**Проблемы.**

- Bbox-детекция fire/smoke не работает: нет пригодной модели (FR-07 BLOCKED).
- PyroVision не локализует очаг и даёт ложное срабатывание на VisDrone.
- GitHub remote/PR отсутствуют (нет URL/доступа).
- Автоматический compaction-hook не подключён (D-012).
- Счётчики UI обновляются со следующего взаимодействия (косметика).

**Артефакты.** `development_tools/local/siberia.db`, `data/results.db`, `data/app/reports/*.pdf`,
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
- Streamlit делал multipage из `app/ui/pages/` → переименовано в `app/ui/sections/`.
- Шрифтовой CSS ломал иконки Material → исключён из оверрайда.
- Повторный анализ создавал дубли → дедупликация по sha+порог.
- Счётчики не обновлялись → `st.rerun()` и свежие запросы.

**Проблемы.** Bbox BLOCKED; drag-выбор области не автоматизирован; CSV-скачивание
не проверено; AGPL-риск детекторов.

**Артефакты.** `docs/screenshots/*.png`, `data/app/reports/*.pdf`, `data/results.db`
(5 уникальных анализов).

## 2026-11-26 — Итерация 03: multi-model ML и benchmark

**Цель.** Модульная ML-система: реестр моделей, независимые компоненты,
воспроизводимое сравнение, обоснованный выбор без подмены baseline.

**Исследование.** `pyronear/pyro-vision` архивирован 2024-04-12; `vision-rd`
активен. Взяты 7 ONNX-классификаторов PyroVision (Apache-2.0) с проверкой
SHA-256. OpenFire: 7143 train / 792 validation, веб-происхождение. Собраны два
smoke-набора: OpenFire validation (73: 33/40) и аэро VanRakshak+VisDrone (60: 30/30).

**Сделано.**

1. `models/registry.json`, 7 карточек, `app/vision/model_registry.py` с hash-check.
2. `app/vision/classifier.py` — выбор модели по model_id, fingerprint в результате.
3. `app/vision/quality.py`, `uncertainty.py`, `aggregation.py`; `FrameAnalysis`
   получил `uncertainty`/`components`, `ModelInfo` — fingerprint/architecture.
4. Dedupe: image+model+fingerprint+threshold; старые записи не переиспользуются.
5. UI: выбор модели, неопределённость, компоненты; PDF — версия/fingerprint.
6. Benchmark: `app/vision/evaluation.py`, два подготовочных скрипта, отчёты JSON/MD.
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
2. `app/vision/fire_smoke.py` + компонент в aggregation; `uncertain` при
   confidence<0.50, margin<0.10 или расхождении с baseline.
3. Контракт: fire/smoke/fire_and_smoke/uncertain; status/component statuses.
4. `analysis_key` (обе модели + пороги) для dedupe; старые записи не
   переиспользуются без ключа.
5. UI/PDF: вероятности 4 классов, обе модели, fingerprint, компоненты.
6. D-Fire 4-class benchmark (80 изображений) и отчёты.
7. `app/lab/` — отдельное приложение YOLOS-tiny/small с реальными bbox.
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
`app/lab/`, скриншоты 10–12.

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

**GPU.** RTX 3050 8 GB и драйвер есть; torch/ORT — CPU. `app/vision/runtime.py`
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
с кириллицей; `tools/setup.ps1`/`setup.sh`, `start.*`, раздельные requirements;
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
- Исторические архив исследований,
  `progress/DECISIONS.md`, архив исследований приведены к техническим формулировкам.
- Release notes обновлены; код и ML-функциональность не менялись.
- Проверка: `pytest` 50 passed; поиск персональных упоминаний не находит
  избыточных ссылок.

## 2026-11-27 — Итерация 09: структура и дистрибутив

**Разработчик:** Leis4
**Задача:** упрощение структуры, документации, запуск и пользовательский релиз.

**Что сделано:**
- код перенесён в `app/`, обучение — в `ml/`, утилиты — в `tools/`;
- память и MCP — в `development_tools/`, общий прогресс — в `progress/`;
- добавлены установщик, `tools/setup.ps1` и сборка;
- README сокращён, добавлены USER_GUIDE, ML_GUIDE, docs/assets;
- обновлены тесты и пути импортов.

**Проверки:** pytest 50 passed; запуск приложения, анализ, рамки, сегментация,
объекты, архив, PDF; RAG после переноса БД.

**Ограничения:** Linux/macOS не проверялись; DPT не входит в ZIP.

**Следующий шаг:** второй независимый набор для детектора.

<!-- git-sync:start -->
- 2026-11-26 | Leis4 | `d6bb401` | docs: iteration 06 data audit, final UX and download verification
- 2026-11-26 | Leis4 | `7770711` | feat(ui): simplify four-section product UX and fix analysis cache key
- 2026-11-26 | Leis4 | `714e737` | docs: iteration 05 calibration, rejected detectors and lab integration
- 2026-11-26 | Leis4 | `3153d72` | feat(ml): calibrate fire/smoke probabilities and integrate objects section
- 2026-11-26 | Leis4 | `c47d86a` | docs: iteration 04 fire/smoke results, lab and handoff
- 2026-11-26 | Leis4 | `e9c3633` | feat(lab): independent COCO detection lab with real boxes
- 2026-11-26 | Leis4 | `0d4b994` | feat(vision): independent 4-class fire/smoke component and honest uncertain state
- 2026-11-26 | Leis4 | `7481762` | feat(ui): show selected model benchmark summary
- 2026-11-26 | Leis4 | `635c820` | docs: iteration 03 multi-model research, benchmark results and handoff
- 2026-11-26 | Leis4 | `facfa97` | feat(benchmark): two-domain evaluation and baseline selection
- 2026-11-26 | Leis4 | `24550a5` | feat(ml): model registry, multi-model pipeline and uncertainty
- 2026-11-26 | Leis4 | `a513b12` | docs: add Sultan personal contribution log and permanent rule
- 2026-11-26 | Leis4 | `c38f7f2` | docs: sync handoff memory counts
- 2026-11-26 | Leis4 | `ab72dc3` | docs: iteration 02 CV research, UI screenshots and handoff
- 2026-11-26 | Leis4 | `972e6ea` | feat(ui): SIBERIA / NET design system with demo map, archive and reports
- 2026-11-26 | Leis4 | `f76829b` | feat(core): typed FrameAnalysis, safe storage migration and branded PDF
- 2026-11-26 | Leis4 | `08872c1` | docs: record verification results and add memory seed script
- 2026-11-26 | Leis4 | `2698656` | feat: project memory, hybrid RAG, MCP and civilian vision prototype
- 2026-11-26 | Leis4 | `1d85f7d` | chore: initialize repository with ignore rules
- 2026-11-27 | Leis4 | `c59f3a5` | docs: record Kardon release archive checksum
- 2026-11-27 | Leis4 | `d16e122` | Merge pull request #7: Kardon redesign | committer: GitHub
- 2026-11-27 | Leis4 | `765ead4` | docs: point to v0.9.0 release and Kardon archive
- 2026-11-27 | Leis4 | `e2f14fd` | chore(progress): sync Git activity and contributor logs
- 2026-11-27 | Leis4 | `9452f4d` | docs: Kardon redesign, design system and shared Git progress
- 2026-11-27 | Leis4 | `ec0602e` | feat(ui): rebrand to Kardon and redesign product interface
- 2026-11-27 | superbelka228 | `cd27b59` | ci: install swarm requirements in workflow
- 2026-11-27 | superbelka228 | `e1065d0` | Add swarm requirements to CI workflow | committer: GitHub
- 2026-11-27 | superbelka228 | `ad26db3` | я кончил все
- 2026-11-27 | superbelka228 | `95bcf0d` | feat: add per-drone HMAC keys, onboard geofence, anomaly detector and audit log
- 2026-11-27 | superbelka228 | `6add47b` | feat: add automatic route rebalancing on drone dropout and recharge
- 2026-11-27 | superbelka228 | `355eac8` | feat: add dynamic return-to-home battery logic and swarm requirements
- 2026-11-27 | superbelka228 | `003edf7` | переделал я полностью engine и test, теперь они универсальные для любой местности
- 2026-11-27 | superbelka228 | `6f634e5` | feat: add base swarm engine, dispatcher and unit tests
- 2026-11-27 | Leis4 | `4781ed1` | docs: record v0.8.0 release and Windows archive
- 2026-11-27 | Leis4 | `5cbf5a7` | Merge pull request #4: project structure and Windows distribution | committer: GitHub
- 2026-11-27 | Leis4 | `87be7f4` | docs: split user/developer/internal docs and add project progress
- 2026-11-27 | Leis4 | `94d28ef` | refactor: move app to app/, training to ml/, tooling to tools/ and devtools
- 2026-11-27 | Leis4 | `536efd9` | Merge pull request #3: technical README sections | committer: GitHub
- 2026-11-27 | Leis4 | `814a223` | docs: add architecture, technology, training and limitations sections to README
- 2026-11-27 | Leis4 | `448edd7` | Merge pull request #2: neutral technical documentation | committer: GitHub
- 2026-11-27 | Leis4 | `654f098` | docs: make repository presentation neutral and technical
- 2026-11-27 | Leis4 | `2e3fd84` | Merge pull request #1: release v0.7.0 (ML quality, localization, portable release) | committer: GitHub
- 2026-11-27 | Leis4 | `c4f0a02` | test: make registry and cache-key tests independent of downloaded weights
- 2026-11-27 | Leis4 | `e0a6273` | ci: install memory extras so test suite runs without Ollama
- 2026-11-27 | Leis4 | `4975415` | docs: add authors, contributing, model inventory and release notes
- 2026-11-27 | Leis4 | `b55a99c` | fix(detector): cap product boxes at top-20 by confidence
- 2026-11-27 | Leis4 | `f0852b1` | feat(ml): real fire/smoke detection, vegetation segmentation and GPU release
- 2026-11-28 | Leis4 | `a50f40f` | docs(design): record V1.1 layered landing and comparisons
- 2026-11-28 | Leis4 | `81cd808` | feat(landing): unfold the real demo photo into layered 3D
- 2026-11-28 | Leis4 | `0ef65fb` | docs(progress): record analyzer ZIP checksum
- 2026-11-28 | Leis4 | `34c76a5` | docs(package): include analyzer web guide in the user ZIP
- 2026-11-28 | Leis4 | `433a000` | docs(progress): record single launch and PR #9
- 2026-11-28 | Leis4 | `844c09f` | ci: install analyzer dependencies for web API tests
- 2026-11-28 | Leis4 | `0b38e69` | feat(analyzer): add KARDON Living Matter web experience
- 2026-11-28 | Leis4 | `569d26d` | feat(launch): make START.bat the single Living Matter entry point
- 2026-11-28 | Leis4 | `b0a122b` | docs(demo): add short Living Matter screen recording
- 2026-11-28 | Leis4 | `34f30e5` | docs(progress): point night log to Living Matter iteration
- 2026-11-28 | Leis4 | `5a0a587` | docs(progress): reflect Living Matter launch and mobile limit
- 2026-11-28 | Leis4 | `41613e2` | docs(progress): update Living Matter artifact hash
- 2026-11-28 | Leis4 | `a6095a9` | docs(license): list web runtime and font licenses
- 2026-11-28 | Leis4 | `2c9bc70` | docs(progress): add Living Matter activity entry
- 2026-11-28 | Leis4 | `348c637` | docs(progress): record final Lighthouse CLS
- 2026-11-28 | Leis4 | `f1e0fff` | docs(package): describe the two KARDON launch modes in the ZIP readme
- 2026-11-28 | Leis4 | `374df27` | docs(design): codify KARDON Living Matter system and verification
- 2026-11-28 | Leis4 | `67d1b7a` | feat(web): add KARDON Living Matter interactive analyzer
- 2026-11-28 | superbelka228 | `b24c226` | Merge pull request #8 from siberia-net/feat/swarm-integration | committer: GitHub
- 2026-11-28 | superbelka228 | `00aff4e` | feat(ui): integrate SwarmEngine and Zero Trust dashboard into Kardon
- 2026-11-28 | Leis4 | `d14b7f6` | fix(missions): degrade gracefully in an older environment
- 2026-11-28 | Leis4 | `3ea81e4` | chore(release): bump KARDON to 1.0.0 and document Next Generation
- 2026-11-28 | Leis4 | `ae22bea` | feat(missions): add virtual mission control with map, audit and PDF
- 2026-11-28 | Leis4 | `fc676dc` | fix(swarm): keep engine importable and preserve security statuses
- 2026-11-28 | Leis4 | `9a146af` | Merge PR #5: swarm simulation and security modules
- 2026-11-28 | Leis4 | `eb92ef8` | chore(progress): final Git sync for iteration 10
- 2026-11-28 | Leis4 | `41cd954` | fix(mcp): launch local memory through wrapper after memory relocation
- 2026-11-28 | Leis4 | `a254377` | docs: add research cache and sync Git progress
- 2026-11-28 | Leis4 | `9dfdea2` | docs: correct Kardon archive size
- 2026-11-29 | Leis4 | `53ec846` | feat(ui): turn the landing into four acts with a real photo gallery
- 2026-11-29 | Leis4 | `756cb62` | fix(ui): close the 3D-to-slider handoff and fit intermediate widths
- 2026-11-29 | Leis4 | `95da04c` | feat(ui): complete V1.1 layered landing and analyzer audit fixes
- 2026-11-29 | Leis4 | `211a8d8` | docs(design): record V1.1 audit pass and presentation assets
- 2026-11-29 | Leis4 | `6dafbe3` | fix(ui): align comparison sides and layer controls
### 2026-11-30 — пульт на дизайне 28 ноября

Лендинг 28 ноября возвращён без перестроения: исходные App, LandingPage,
Header, графит, Prata, минерал и разделы. Пульт добавлен отдельным маршрутом
`/console`; на главной появились пункт `Пульт` и спокойная ссылка «Пульт
наблюдения». Пульт собран вокруг карты: пять аппаратов с зарядом и статусом,
инциденты, шаг, пауза, пресет, отчёт и точечные команды. Для 900×900 карта
стала полосой сверху, для 390×844 — компактной сценой с горизонтальной лентой
аппаратов. Проверки: Impeccable 0, axe 0, overflow 0, 6 тестов. Пульт
использует mock-движок и не управляет реальными БПЛА.

### 2026-11-30 — слои и галерея на длинной главной

Длинная главная 28 ноября сохранена: герой, светлый разворот, метод,
сравнение и финал не перестраивались. Добавлены реальный кадр в герое,
раздел слоёв с 3D-плоскостями и стыком со слайдером, галерея трёх реальных
прогонов с зумом рамки. `/console` и `/app` сохранены. Проверено:
Impeccable 0, axe 0, 1280/900/390 без overflow, слайдер 0/50/100, слои
вперёд/назад, клавиатура, 6 тестов.

### 2026-11-30 — первый экран и светлая галерея

Первый экран собран вокруг большой фотопластины; длинный лендинг сохранён.
Добавлены светлый разворот, видимое управление слоями, светлая галерея с
zoom и мобильным порядком «превью над фото», финальная схема и раскрываемые
детали. `/app` сохранил демо, фокус архива и PDF/JSON. Проверки: Impeccable 0,
axe 0, overflow 0 на 1280/900/390/360, 6 тестов; Lighthouse mobile 78.

### 2026-12-01 — оптика, слои и переход галереи

Добавлены световая кромка hero и продолжение кадра в фотоатласе; сцена слоёв
закреплена, переключатель остаётся у кадра, стык с сравнением совпадает по
геометрии. Галерея переносит превью в крупный кадр через GSAP. `/app`
перестроен фото-первым, повреждённый файл даёт русскую ошибку 422. Проверки:
Impeccable/axe 0, overflow 0, reduced/no-WebGL, 6 тестов, видео 30 s и 17 s.

<!-- git-sync:end -->
