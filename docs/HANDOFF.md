# HANDOFF — текущее состояние

Обновлено: 2026-11-26 (итерация 03). История — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: ветка `feat/bootstrap-memory-prototype`; актуальный HEAD — `git log -1`.
- Remote: **нет**, push не выполнялся.
- Версия: **0.3.0**.
- Память: `.memory/siberia.db`; актуальные счётчики — `python -m memory.cli status`.
- Журнал вклада: `README_SULTAN.md` (AGENTS §13).
- Результаты: `data/results.db`; архив содержит реальные анализы, старые записи
  без `uncertainty` читаются.
- ML: `models/registry.json`, 7 моделей PyroVision, default **RexNet1.0x**;
  веса вне Git, проверяются по SHA-256.
- Benchmark: OpenFire validation (73) и аэро (60); результаты в
  `benchmarks/results/`.
- UI: 4 раздела, выбор модели, неопределённость, компоненты; проверено 1920×1080.
- PDF: версия/fingerprint модели, неопределённость, компоненты.

## Что работает

- выбор модели из реестра, проверка SHA-256, кеш сессий;
- FrameAnalysis с `uncertainty` и `components`; quality/classification/
  vegetation считаются независимо;
- дедупликация по image sha256 + model_id + fingerprint весов + threshold;
- benchmark с accuracy/P/R/F1/CM/FPR/Brier/ECE/latency/RAM и двумя наборами;
- UI/PDF показывают модель, версию, fingerprint, неопределённость и ограничения;
- память и MCP без изменений (8 инструментов).

## Проверено

- `pytest` — **40 passed**;
- runtime всех 7 моделей, SHA-256 совпадает с реестром;
- реальный fire-кадр baseline: **0.9555**, uncertainty **0.209 (low)**;
- UI: модель/версия/неопределённость/компоненты; dedupe переиспользует результат;
- PDF 2 страницы с новыми полями;
- benchmark: OpenFire 73 изображения, аэро 60 изображений.

## Ключевой вывод

На OpenFire validation RexNet1.5x даёт F1 0.923 против 0.844 у baseline, но на
аэроснимках — 0.304. Baseline на аэро — 0.481; все модели близки к случайному
уровню. Это **domain shift**: менять baseline по чужому домену нельзя.
Ни одна модель не `VALIDATED` для аэро; классификация — слабый сигнал.

## Блокеры

1. **Нет независимой промышленной валидации** на аэроснимках; smoke-наборы
   недостаточны для операционных заявлений.
2. **Bbox fire/smoke — BLOCKED**; огонь и дым не разделяются.
3. **GitHub remote/PR** — нет URL и доступа.
4. **Автоматический checkpoint** по compaction-hook — не подключён (D-012).
5. **Скачивание CSV/PDF/JSON** не проверено кликом.

## Следующий конкретный шаг

Собрать независимый аэро-набор 150+ изображений (fire/smoke/clear) с легальным
происхождением, прогнать baseline и кандидатов, посчитать precision/recall/F1 и
калибровку (ECE) на test-сплите; только при подтверждённом приросте менять
default-модель. Параллельно — решение по лицензии и URL репозитория.

## Команды продолжения

```powershell
cd E:\Projects\siberia-net
git status
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe scripts\benchmark_models.py
.venv\Scripts\streamlit.exe run ui\app.py
```

## Не делать без согласования

- push, remote, публикация;
- использование AGPL-модели в распространяемом продукте;
- управление БПЛА, роевая логика, трекинг людей/транспорта;
- изменение глобальной конфигурации OpenCode.
