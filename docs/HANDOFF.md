# HANDOFF — текущее состояние

Обновлено: 2026-11-26 (итерация 05). История — в `SESSION_LOG.md`.

## Состояние

- Каталог: `E:\Projects\siberia-net`.
- Git: ветка `feat/bootstrap-memory-prototype`; актуальный HEAD — `git log -1`.
- Remote: **нет**, push не выполнялся.
- Версия: **0.5.0**.
- Память: `.memory/siberia.db`; счётчики — `python -m memory.cli status`.
- Журнал вклада: `README_SULTAN.md` (AGENTS §13).
- ML: PyroVision RexNet1.0x baseline + ViT 4-class fire/smoke с temperature
  scaling T=1.7; 8 моделей в registry.
- Категории: fire, smoke, fire_and_smoke, clear, uncertain, wildfire.
- Benchmark: OpenFire 73, аэро 60, D-Fire 4-class 80,
  multi-label test-00001 80, Grounding DINO 20.
- UI: 5 разделов, включая «Обнаружение объектов» (изолированный lab).
- PDF: fire/smoke вероятности, обе модели, fingerprint, неопределённость.

## Что работает

- 4-class fire/smoke с калиброванными вероятностями и `uncertain`;
- baseline и ViT независимы, без каскадного отбрасывания;
- analysis_key (image + baseline + fs + fingerprints + пороги) для dedupe;
- Detection Lab в меню и standalone: YOLOS-tiny/small, реальные COCO bbox;
- Lab не пишет в БД/DefectReport/карту, без трекинга/лиц/геолокации.

## Проверено

- `pytest` — **44 passed**;
- calibration test-00001: ECE 0.395→0.224, NLL 1.79→1.34, accuracy 0.475;
- multi-label test: fire F1 0.842, smoke F1 0.505, FPR 0.90 → отклонено;
- Grounding DINO: fire AP50 0.159, smoke 0.673, FP 5/5 → bbox BLOCKED;
- UI 5 разделов: 1920×1080 и 1366×768 (скриншоты 13–14);
- реальный fire-кадр: `uncertain`, ViT both 0.375 после калибровки;
- PDF/старые записи читаются.

## Блокеры

1. **Bbox fire/smoke — BLOCKED**: нет пригодного permissive-детектора.
2. **Fire-only recall** ViT 0.675; multi-label улучшил fire, но сломал smoke FPR.
3. **Независимая промышленная валидация/калибровка** отсутствует.
4. **GitHub remote/PR** — нет URL и доступа.
5. **Скачивание CSV/PDF/JSON** не проверено кликом.
6. **Compaction-hook** не подключён.

## Следующий конкретный шаг

Собрать независимый 4-class набор с легальным происхождением и равными
классами, на нём проверить ViT + multi-label fire specialist, а также обучить
permissive fire/smoke детектор на D-Fire (YOLOX/аналог) и измерить mAP@50:95.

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
