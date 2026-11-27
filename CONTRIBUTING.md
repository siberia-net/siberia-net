# Contributing

Проект частный (private). Работают два соучредителя; изменения в `main` — через
Pull Request. Без корпоративной бюрократии: маленькие проверяемые изменения.

## Установка

```powershell
# Windows, CPU
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.\start.ps1

# Windows, NVIDIA GPU (отдельное окружение)
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu
.\start.ps1 -Gpu

# Linux/macOS (скрипты есть, реальный запуск в этом репозитории не проверялся)
./setup.sh --objects
./start.sh
```

ML-разработка и обучение — отдельное окружение `.venv-ml`; подробности:
`docs/ML_EXPERIMENTS.md`.

## Ветки и PR

- `main` — проверенная версия, default branch.
- `feat/<feature>` — новая функциональность.
- `fix/<bug>` — исправления.
- Изменения в `main` — только через PR с обычным Merge Commit (историю не
  squash-ить).
- Перед PR: `pytest`, ручная проверка затронутого сценария.

## Коммиты

Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `perf:`.
Сообщение — по существу изменения, без «update files».

Авторство:

- Sultan Galeev `<74178792+Leis4@users.noreply.github.com>`;
- партнёр — под своей GitHub-идентичностью;
- не менять чужое авторство и даты; не создавать фиктивные коммиты.

## Проверка

```powershell
.venv\Scripts\python.exe -m pytest -q          # 50 тестов без весов
.venv\Scripts\streamlit.exe run ui\app.py      # ручная проверка UI
```

CI (`.github/workflows/ci.yml`) запускает только тесты на Linux; обучение
моделей в CI не выполняется.

## Веса и данные

- Веса и датасеты **не коммитятся** (`.gitignore`).
- Публичные модели восстанавливаются скриптами `scripts/fetch_model.py`,
  `export_fire_smoke.py`, `export_yolos_onnx.py`,
  `fetch_segmentation_model.py`.
- Уникальные обученные веса (RetinaNet и checkpoints) — в приватных Release
  Assets и локальной резервной копии; SHA-256 фиксируется в
  `docs/MODEL_INVENTORY.md`.
- Датасеты с неподтверждёнными правами не публикуются.
- Секреты, `.env`, токены и приватные фотографии не коммитятся.

## Деплой

Публичного хостинга нет: Streamlit требует постоянно работающий Python-backend,
GitHub Pages его не предоставляет. Для интернет-демо нужен внешний сервер
(VPS с Python 3.14 и 2–4 ГБ RAM); расходы и провайдер согласуются отдельно.
