# KARDON Living Matter

Независимый локальный анализ обычных фотографий: пожар, огонь, дым, рамки,
растительность, архив и PDF. Изображения не уходят в облако, платные API не
используются.

![KARDON Living Matter](docs/assets/living-matter-hero.webp)

## Запуск

```powershell
START.bat
```

Один процесс FastAPI отдаёт готовый React-интерфейс и локальный API на
`http://127.0.0.1:8000`. При первом запуске `START.bat` проверяет окружение,
разрешённые веса и при необходимости доустанавливает их. Node.js, Git, OpenCode,
MCP и Ollama не требуются.

Существующая станция с роевой симуляцией остаётся отдельной:

```powershell
START_STATION.bat
```

Она не подключена к Living Matter и не входит в пользовательский архив
анализатора.

## Возможности

- Заключение по фотографии: пожар, огонь, дым, «нужна проверка».
- Реальные рамки огня/дыма и аннотированный кадр.
- Сравнение оригинала и аннотации, маска растительности.
- Вероятности моделей, качество кадра, неопределённость и ограничения.
- Локальный архив, поиск, PDF/JSON.
- WebGL-главная: минеральный объект, шейдеры, scroll-сцены, переход в анализ.
- CPU по умолчанию; GPU-окружение используется, если оно подготовлено и
  проходит проверку runtime.
- Готовый `web/static` не требует Node у пользователя.

![Рабочая станция](docs/assets/living-matter-analyzer.webp)

[Короткая запись интерфейса](docs/assets/living-matter-demo.webm) ·
[мобильная версия](docs/assets/living-matter-mobile.webp)

## Архитектура

```text
frontend/  React + TypeScript + Vite + Three/R3F + GSAP/Lenis
web/       FastAPI: локальный API, PDF/JSON, собранный frontend
app/       Python ML-pipeline, схемы и SQLite
ml/        обучение и экспорт
tools/     установка, веса, сборка ZIP
docs/      документация и реальные скриншоты
```

Поток: `фото → ONNX-модели → FrameAnalysis → SQLite → UI/PDF`. API не
переписывает ML и не создаёт второй архив. Собранный интерфейс лежит в
`web/static`; исходники — в `frontend/`.

## Модели

| Модель | Назначение | Лицензия |
|---|---|---|
| PyroVision RexNet1.0x | оценка риска пожара | Apache-2.0 |
| ViT-B/16 4-class | огонь, дым, огонь и дым | Apache-2.0 |
| RetinaNet-R50-FPN | рамки fire/smoke | BSD-3-Clause + CC0 D-Fire |
| DPT-Large ADE20K | маска растительности | Apache-2.0 |

Веса не хранятся в Git; разрешённые публичные модели получает
`tools/fetch_model.py`, приватные веса входят в релиз.

## Разработка

```powershell
# backend
.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000

# frontend dev
cd frontend
npm install
npm run dev

# production build
npm run build
xcopy /e /i /q dist ..\web\static
```

Правила дизайна — [DESIGN.md](development_tools/design/DESIGN.md), движение —
[MOTION.md](development_tools/design/MOTION.md). Проверки: `pytest`, Playwright
E2E, Impeccable, axe, Lighthouse.

## Ограничения

- Детектор огня/дыма учебный: AP50 fire 0.676 на 39 боксах held-out; ночные
  блики дают ложные рамки.
- Семантическая сегментация не является NDVI и не определяет болезни растений.
- Нет управления реальными БПЛА, телеметрии и трекинга людей/транспорта.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- Результат моделей не является операционным заключением.
