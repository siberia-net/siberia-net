# Contributing

Приватный технический репозиторий. Изменения в `main` — через Pull Request.
Небольшие проверяемые изменения предпочтительнее крупных рефакторингов.

## Установка для разработки

```powershell
powershell -ExecutionPolicy Bypass -File tools\setup.ps1   # .venv + зависимости
```

Запуск: `START.bat` (или `pwsh -File start.ps1`). Сборка: `BUILD.bat` (или
`pwsh -File build.ps1`); скрипт сам соберёт интерфейс, sidecar и установщик и
напечатает SHA-256.

Backend отдельно:

```powershell
.\.venv\Scripts\python.exe -m kardon.api --port 8765
# http://127.0.0.1:8765/agro
```

ML-эксперименты используют отдельное окружение `.venv-ml`; см.
`docs/ml/ML_GUIDE.md`.

## Ветки и PR

- `main` — проверенная версия, default branch.
- `feat/<feature>` — новая функциональность.
- `fix/<bug>` — исправления.
- Изменения в `main` — через PR с обычным Merge Commit (без squash).
- Перед PR: `pytest`, ручная проверка затронутого сценария.

## Коммиты

Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `perf:`.
Сообщение — по существу изменения.

Авторство: каждый участник коммитит под своей GitHub-идентичностью; авторство
и даты чужих коммитов не изменяются; фиктивные коммиты не создаются.

## Проверка

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m kardon.api   # затем открыть /agro
```

CI (`.github/workflows/ci.yml`) запускает только тесты; обучение моделей в CI
не выполняется.

## Веса и данные

- Веса и датасеты не коммитятся (`.gitignore`).
- Публичные модели восстанавливаются скриптами `tools/fetch_model.py`,
  `ml/fire_smoke/export_fire_smoke.py`, `ml/fire_smoke/export_yolos_onnx.py`,
  `ml/fire_smoke/fetch_segmentation_model.py`.
- Уникальные обученные веса (RetinaNet и checkpoints) — в приватных Release
  Assets и локальной резервной копии; SHA-256 фиксируется в
  `docs/ml/MODEL_INVENTORY.md`.
- Датасеты с неподтверждёнными правами не публикуются.
- Секреты, `.env`, токены и приватные фотографии не коммитятся.

## Деплой

Публичного хостинга нет: приложению нужен постоянно работающий Python-backend.
Для интернет-демо нужен внешний сервер (VPS с Python 3.12+ и 2–4 ГБ RAM);
провайдер и расходы согласуются отдельно.
