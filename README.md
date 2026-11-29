# KARDON Living Matter

Независимый локальный анализ обычных фотографий: огонь, дым, растительность,
реальные рамки, архив и PDF/JSON. Изображения не уходят в облако, платные API не
используются.

## Запуск

```powershell
START.bat
```

Один процесс FastAPI отдаёт готовый React-интерфейс и локальный API на
`http://127.0.0.1:8000`. `START.bat` проверяет зависимости и разрешённые веса,
при необходимости доустанавливает их и открывает браузер. Node.js, Git,
OpenCode, MCP и Ollama пользователю не нужны.

Существующая станция с миссиями и swarm-симуляцией остаётся отдельной и не
подключена к Living Matter:

```powershell
START_STATION.bat
```

![KARDON Living Matter](docs/assets/living-matter-hero.webp)

## Слои снимка

На главной реальный демонстрационный кадр раскрывается на три слоя: оригинал,
рамки детектора и растительность. Переключатель «Оригинал / Рамки /
Растительность» работает мышью, пальцем и клавиатурой; при короткой прокрутке
3D-сцена наклоняет кадр и разводит слои. На мобильном, при reduced motion и без
WebGL остаётся тот же снимок и рабочий переключатель, без тяжёлой сцены.

Снимок, рамки и маска взяты из одного реального прогона D-Fire
PublicDataset01276. В примере показаны две разные величины: уверенность
классификатора по всему кадру и уверенность детектора для конкретной рамки.

![Пример анализа](docs/assets/living-matter-example.webp)

[Демонстрация, 32 секунды](docs/assets/living-matter-demo.webm) ·
[переход слоёв, 10 секунд](docs/assets/living-matter-handoff.webm) ·
[мобильная версия](docs/assets/living-matter-mobile.webp)

## Три кадра — три результата

После раскрытия слоёв идёт отдельный фоторяд: три разных публичных снимка,
прогнанных через тот же локальный пайплайн. Слева — крупные превью, справа —
активный кадр с фактическим выводом, источником и слоями. Если модель
сомневается, это показано прямо: у туманного кадра классификатор оставляет
зону проверки, а детектор всё равно находит дым. Кнопка «Рассмотреть рамку»
приближает реальную область детекции и возвращает к полному кадру.

![Галерея](docs/assets/living-matter-gallery.webp)

[Галерея, 13 секунд](docs/assets/living-matter-gallery.webm) ·
[мобильная галерея](docs/assets/living-matter-gallery-mobile.webp)

## Возможности

- Заключение по фотографии: пожар, огонь, дым, «нужна проверка».
- Реальные рамки огня/дыма и аннотированный кадр.
- Сравнение оригинала и рамок, слой растительности.
- Вероятности моделей, качество кадра, неопределённость и ограничения.
- Локальный архив, поиск, PDF/JSON.
- WebGL-главная: минеральный объект, шейдеры, слоистая фотография, переход в
  анализ.
- Интерактивный фоторяд из трёх реальных прогонов: слои, фактический вывод,
  приближение найденной рамки.
- CPU по умолчанию; GPU-окружение используется, если оно подготовлено.
- Готовый `web/static` не требует Node у пользователя.

![Рабочая станция](docs/assets/living-matter-analyzer.webp)

## После V1.2

Итерация поверх `756cb62`: четыре акта главной, интерактивный фоторяд и
приближение рамки.

- [Главная](docs/assets/v12-hero.webp) ·
  [900 px](docs/assets/v12-900.webp)
- [Галерея](docs/assets/v12-gallery.webp) ·
  [приближение рамки](docs/assets/v12-gallery-zoom.webp)
- [Мобильная галерея](docs/assets/v12-mobile-gallery.webp) ·
  [мобильное приближение](docs/assets/v12-mobile-gallery-zoom.webp)
- [Запись от первого экрана до второго кадра](docs/assets/living-matter-gallery.webm)

## До и после V1.1

Аудит проводился на ветке `feat/kardon-living-matter`, коммит `81cd808`.

- [Главная до](docs/assets/v11-before-hero.webp) ·
  [главная после](docs/assets/v11-after-hero.webp)
- [900 px до](docs/assets/v11-before-900.webp) ·
  [900 px после](docs/assets/v11-after-900.webp)
- [Стык 3D и слайдера до](docs/assets/v11-before-handoff.webp) ·
  [после](docs/assets/v11-after-handoff.webp)
- [Пустой анализатор до](docs/assets/v11-before-analyzer.webp) ·
  [после](docs/assets/v11-after-app-empty.webp)
- [Результат](docs/assets/v11-after-app-result.webp) ·
  [мобильный архив](docs/assets/v11-after-mobile-archive.webp)
- [Мобильная до](docs/assets/v11-before-mobile.webp) ·
  [мобильная после](docs/assets/v11-after-mobile.webp)
- [Запись до](docs/assets/v11-before-demo.webm) ·
  [запись после](docs/assets/living-matter-demo.webm)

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
переписывает ML и не создаёт второй архив. Исходники интерфейса — в `frontend/`,
собранная версия — в `web/static`.

## Модели

| Модель | Назначение | Лицензия |
|---|---|---|
| PyroVision RexNet1.0x | оценка риска пожара | Apache-2.0 |
| ViT-B/16 4-class | огонь, дым, огонь и дым | Apache-2.0 |
| RetinaNet-R50-FPN | рамки fire/smoke | BSD-3-Clause + CC0 D-Fire |
| DPT-Large ADE20K | маска растительности | Apache-2.0 |

Веса не хранятся в Git; разрешённые публичные модели получает
`tools/fetch_model.py`, остальные входят в релиз.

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

Дизайн — [DESIGN.md](development_tools/design/DESIGN.md), движение —
[MOTION.md](development_tools/design/MOTION.md). Проверки: `pytest`, Playwright
E2E, Impeccable, axe, Lighthouse.

## Ограничения

- Детектор огня/дыма учебный: AP50 fire 0.676 на 39 боксах held-out; ночные
  блики дают ложные рамки.
- Семантическая сегментация не является NDVI и не определяет болезни растений.
- Нет управления реальными БПЛА, телеметрии и трекинга людей/транспорта.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- Результат моделей не является операционным заключением.
