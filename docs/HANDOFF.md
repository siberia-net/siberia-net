# HANDOFF — текущее состояние

Обновлено: 2026-11-26 (итерация 04). История — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: ветка `feat/bootstrap-memory-prototype`; актуальный HEAD — `git log -1`.
- Remote: **нет**, push не выполнялся.
- Версия: **0.4.0**.
- Память: `.memory/siberia.db`; счётчики — `python -m memory.cli status`.
- Журнал вклада: `README_SULTAN.md` (AGENTS §13).
- ML: PyroVision RexNet1.0x baseline + ViT 4-class fire/smoke (ONNX, Apache-2.0).
- Категории: fire, smoke, fire_and_smoke, clear, uncertain, wildfire.
- Benchmark: OpenFire 73, аэро 60, D-Fire 4-class 80.
- UI: 4 раздела, выбор baseline, 4-class огонь/дым, вероятности, компоненты.
- PDF: fire/smoke вероятности, модели, fingerprint, неопределённость.
- Lab: `streamlit run lab/app.py` — отдельный COCO-модуль (YOLOS).

## Что работает

- 4-class fire/smoke с явным `uncertain` при низкой уверенности/расхождении;
- baseline и ViT считаются независимо, нет каскадного отбрасывания;
- dedupe по image + baseline + fs model + fingerprint + пороги (`analysis_key`);
- D-Fire/OpenFire/аэро smoke benchmarks;
- UI/PDF показывают вероятности, обе модели, версии и ограничения;
- Detection Lab с реальными bbox (person/car/truck/bus/motorcycle/bicycle).

## Проверено

- `pytest` — **44 passed**;
- ViT ONNX parity 2.4e-7; SHA-256 совпадает;
- D-Fire 4-class: accuracy 0.700, macro F1 0.673; binary F1 0.931;
- реальный fire-кадр: `uncertain`, ViT both 0.46, baseline 0.9555;
- PDF 2 страницы с fire/smoke;
- Lab: 67 детекций, топ-20, 260 мс, RAM Δ 45 МБ;
- старые записи без новых полей читаются.

## Ключевые ограничения

1. **Bbox fire/smoke — BLOCKED**: нет permissive-детектора; D-Fire разметка
   есть для будущего обучения.
2. **4-class качество smoke**: fire-only recall 0.25, возможна утечка train/test.
3. **Нет независимой промышленной валидации и калибровки.**
4. **GitHub remote/PR** — нет URL и доступа.
5. **Скачивание CSV/PDF/JSON** не проверено кликом.
6. **Compaction-hook** не подключён.

## Следующий конкретный шаг

Собрать независимый 4-class набор (fire-only/smoke-only/both/none) с легальным
происхождением, прогнать ViT и baseline, посчитать macro F1 и ECE на test;
отдельно улучшить fire-only recall. Bbox — только после появления/обучения
permissive-детектора на D-Fire.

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
