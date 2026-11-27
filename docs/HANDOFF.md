# HANDOFF — текущее состояние

Обновлено: 2026-11-27 (итерация 07). История — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: ветка `feat/bootstrap-memory-prototype`; актуальный HEAD — `git log -1`.
- Remote: **нет**, push не выполнялся.
- Версия: **0.7.0**.
- Память: `.memory/siberia.db`; счётчики — `python -m memory.cli status`.
- Журнал разработки: `docs/DEVELOPMENT_LOG.md` (AGENTS §13).
- UI: 4 раздела — Обзор, Анализ, Объекты, Архив; отчёты встроены.
- ML: PyroVision baseline + ViT 4-class (T=1.7) + RetinaNet fire/smoke.
- Сегментация растительности: DPT-Large ADE20K (опционально).
- GPU: `.venv-gpu`, CUDA 13.5 + cuDNN 9.28, провайдер CUDA проверен.
- Установка: `scripts/setup.ps1` (Windows), `setup.sh`; запуск `start.*`.

## Что работает

- анализ фото: заключение, признаки, вероятности, реальные рамки fire/smoke,
  аннотированный кадр, PDF/JSON, архив;
- RetinaNet-детектор: AP50 smoke 0.802 / fire 0.676 на held-out PublicDataset,
  FPR@0.5 6.5%; test_mixed 0.782/0.637, FPR@0.5 0.7%;
- DPT-сегментация: маска и доля растительности (tree/grass/plant/flower/palm);
- «Объекты»: YOLOS-tiny ONNX (person/car/truck/bus/motorcycle/bicycle), без torch;
- архив: поиск/фильтр/просмотр/PDF/JSON/CSV;
- GPU: ViT 9.4×, детектор 7.4×, DPT 10.4×, YOLOS 9.0× быстрее CPU;
- CPU-fallback и `SIBERIA_DEVICE=cpu`;
- `analysis_key` учитывает модели, веса, пороги, T, препроцессинг, SHA детектора.

## Проверено

- `pytest` — **50 passed**;
- Playwright download: PDF (3 стр.), JSON (3 детекции, `localization=ok`),
  исходное и аннотированное фото;
- UI 1920×1080 и 1366×768 без переполнения (скриншоты 21–27);
- GPU-провайдер CUDA для ViT, детектора, DPT, YOLOS;
- запуск из `C:\` и с кириллицей в пути;
- D-Fire audit: 0 exact, 13 075 within-shard, 1 258 cross-shard near-dup;
  из holdout удалено 775 near-duplicates.

## Блокеры и ограничения

1. **Качество детектора ограничено**: fire AP50 0.676 на 39 боксах; ночные
   блики дают ложные fire-рамки.
2. **Независимый тест мал**: PublicDataset — 102 кадра; нужен второй источник.
3. **Linux/macOS не проверялись** на реальном запуске (скрипты есть).
4. **GPU только RTX 3050**; другие карты не тестировались.
5. **DPT** — не NDVI и не агродиагноз.
6. **GitHub remote/PR** — нет URL и доступа.
7. **Compaction-hook** не подключён.

## Следующий конкретный шаг

Собрать второй source-held-out набор (например, независимый PublicDataset/AoF
фрагмент без near-duplicates), добавить ночные и дымные негативы, переобучить
RetinaNet и откалибровать confidence детектора; сравнить AP50/FPR на двух
независимых источниках.

## Команды

```powershell
cd E:\Projects\siberia-net
git status
.venv\Scripts\python.exe -m pytest
.\start.ps1            # CPU
.\start.ps1 -Gpu       # GPU (.venv-gpu)
```

## Не делать без согласования

- push, remote, публикация;
- использование AGPL-модели в распространяемом продукте;
- управление БПЛА, роевая логика, трекинг людей/транспорта;
- изменение глобальной конфигурации OpenCode.
