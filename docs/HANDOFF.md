# HANDOFF — текущее состояние

Обновлено: 2026-11-26 (итерация 06). История — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: ветка `feat/bootstrap-memory-prototype`; актуальный HEAD — `git log -1`.
- Remote: **нет**, push не выполнялся.
- Версия: **0.6.0**.
- Память: `.memory/siberia.db`; счётчики — `python -m memory.cli status`.
- Журнал вклада: `README_SULTAN.md` (AGENTS §13).
- UI: 4 раздела — Обзор, Анализ, Объекты, Архив; отчёты встроены.
- ML: PyroVision baseline + ViT 4-class с T=1.7; bbox fire/smoke BLOCKED.
- Benchmark: OpenFire 73, аэро 60, D-Fire 4-class 80, multi-label 80,
  Grounding DINO 20. Все D-Fire-метрики — smoke, test не независим.
- GPU: RTX 3050 есть, runtime CPU; CUDA провайдер запрашивается при наличии.

## Что работает

- анализ фото с человеческим заключением, признаками и PDF/JSON;
- 4-class fire/smoke + calibration T=1.7;
- Objects: YOLOS tiny/small, реальные COCO bbox, скачивание аннотации;
- архив: поиск/фильтр/просмотр/PDF/JSON/CSV;
- analysis_key учитывает модели, веса, пороги, T, препроцессинг и версию логики;
- CPU fallback для ONNX; CUDA при наличии провайдера.

## Проверено

- `pytest` — **45 passed**;
- Playwright download: PDF (2 стр., кириллица), JSON, CSV, фото, аннотация;
- UI 1920×1080 и 1366×768, без переполнения;
- аудит D-Fire: 0 exact, 13 075 within-shard и 1 258 cross-shard near-dup;
- реальный fire-кадр: `uncertain`, ViT both 0.38 после калибровки;
- старые записи читаются.

## Блокеры

1. **Bbox fire/smoke — BLOCKED**: нет пригодного permissive-детектора.
2. **Независимый тест отсутствует**: 1034 near-dup между train-00000 и test-00001.
3. **GPU runtime не установлен**; GPU-бенчмарк не заявлен.
4. **Fire-only recall / multi-label FPR** не решены.
5. **GitHub remote/PR** — нет URL и доступа.
6. **Compaction-hook** не подключён.

## Следующий конкретный шаг

Собрать source-held-out набор с удалением near-duplicates и обучить
permissive fire/smoke детектор (YOLOX) на D-Fire; измерить mAP@50:95 и FPR.
До этого bbox не включать.

## Команды

```powershell
cd E:\Projects\siberia-net
git status
.venv\Scripts\python.exe -m pytest
.venv\Scripts\streamlit.exe run ui\app.py
.venv\Scripts\streamlit.exe run lab\app.py
```

## Не делать без согласования

- push, remote, публикация;
- использование AGPL-модели в распространяемом продукте;
- управление БПЛА, роевая логика, трекинг людей/транспорта;
- изменение глобальной конфигурации OpenCode.
