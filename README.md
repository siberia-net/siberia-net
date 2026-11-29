<div align="center">

# KARDON · Living Matter

**Локальный анализ обычных фотографий: огонь, дым, растительность, рамки, архив и PDF/JSON.**

[![Python](https://img.shields.io/badge/Python-3.12--3.14-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=111)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-local-009688?style=flat-square&logo=fastapi&logoColor=white)](web/server.py)
[![ONNX](https://img.shields.io/badge/ONNX-Runtime-005CED?style=flat-square&logo=onnx&logoColor=white)](app/vision)
[![Vite](https://img.shields.io/badge/Vite-built-646CFF?style=flat-square&logo=vite&logoColor=white)](frontend)
[![Offline](https://img.shields.io/badge/offline-first-9b9488?style=flat-square)](docs/ARCHITECTURE.md)
[![Release](https://img.shields.io/badge/release-v1.1.0-d08a3e?style=flat-square)](https://github.com/siberia-net/siberia-net/releases)

[Запуск](#запуск) · [Скриншоты](#четыре-акта) · [Фоторяд](#три-кадра--три-результата) · [Возможности](#что-внутри) · [Проверки](#проверки) · [Документация](#документация)

</div>

![KARDON Living Matter](docs/assets/living-matter-hero.webp)

> Снимок не уходит в облако. Платные API не используются. Результат, рамки,
> маска, PDF и JSON остаются на компьютере.

## Коротко

- **Локально.** FastAPI отдаёт готовый React-интерфейс и локальный API на
  `http://127.0.0.1:8000`; изображение не покидает машину.
- **Понятно.** Классификатор отвечает за сцену, детектор — за область. Это
  разные величины, и интерфейс не складывает их в одну.
- **Исследуемо.** Четыре акта главной: знакомство, раскрытие слоёв, фоторяд из
  трёх реальных прогонов и компактная развязка.

## Четыре акта

| 1. Знакомство | 2. Раскрытие |
|:---:|:---:|
| [![Главная](docs/assets/v12-hero.webp)](docs/assets/v12-hero.webp) | [![Раскрытие слоёв](docs/assets/v11-after-handoff.webp)](docs/assets/v11-after-handoff.webp) |
| Крупный KARDON, один CTA и реальный кадр с рамкой. Минерал с боковым светом уходит в фон при прокрутке. | Оригинал, рамки и маска расходятся в глубину, активная плоскость выходит вперёд, затем слои сходятся в слайдер. |
| 3. Фоторяд | 4. Развязка |
| [![Галерея](docs/assets/v12-gallery.webp)](docs/assets/v12-gallery.webp) | [![Как работает](docs/assets/v12-method.webp)](docs/assets/v12-method.webp) |
| Три публичных снимка, фактический вывод, слои и приближение найденной рамки. | Снимок → анализ → результат, технические детали и одно действие «Открыть анализатор». |

## Три кадра — три результата

[![Фоторяд KARDON](docs/assets/living-matter-gallery.webp)](docs/assets/living-matter-gallery.webp)

| Кадр | Фактический прогон | Слои |
|---|---|---|
| **Дым на склоне** | D-Fire `PublicDataset01206`: класс «дым» 57%, детектор 74%, растительность 22.8% | оригинал, рамки, маска |
| **Туман над водой** | `PublicDataset01281`: `uncertain` 77%, детектор 76% (две области), растительность 1.5% | оригинал, рамки, маска |
| **Фьорд без сигнала** | `PublicDataset01302`: `clear` 81%, детектор не выделил область, растительность 39.0% | оригинал, маска |

Модель может сомневаться — это показано прямо. Если рамка найдена, кнопка
«Рассмотреть рамку» приближает реальную область детекции и возвращает к кадру.
На мобильном она работает нажатием.

[13-секундная запись: первый экран → раскрытие → галерея → второй кадр](docs/assets/living-matter-gallery.webm) ·
[мобильная галерея](docs/assets/v12-mobile-gallery.webp) ·
[приближение рамки](docs/assets/v12-gallery-zoom.webp)

## Запуск

```powershell
START.bat
```

Один процесс FastAPI отдаёт готовый интерфейс и локальный API на
`http://127.0.0.1:8000`. `START.bat` проверяет зависимости и разрешённые веса,
при необходимости доустанавливает их и открывает браузер. Node.js, Git,
OpenCode, MCP и Ollama пользователю не нужны.

Существующая станция с миссиями и swarm-симуляцией остаётся отдельной и не
подключена к Living Matter:

```powershell
START_STATION.bat
```

## Что внутри

| Возможность | Что делает |
|---|---|
| **Анализ фотографии** | Пожар, огонь, дым, «нужна проверка»; реальные рамки огня/дыма. |
| **Слои** | Сравнение оригинала и рамок, маска растительности из того же прогона. |
| **Фоторяд** | Три публичных примера с фактическим выводом, источником и приближением детекции. |
| **Архив** | Локальный архив, поиск, CSV, PDF/JSON и аннотированный кадр. |
| **Прозрачность** | Вероятности моделей, качество кадра, неопределённость и ограничения. |
| **Режимы** | CPU по умолчанию; GPU-окружение используется, если оно подготовлено. |
| **Дистрибутив** | Готовый `web/static` не требует Node у пользователя. |

## Проверки

| Проверка | Результат |
|---|---|
| Impeccable / axe | 0 замечаний на `/` и `/app`; 0 critical/serious |
| 1280×800 / 900×900 / 390×844 | горизонтальный overflow 0; на 900 кадр целиком |
| Слайдер и клавиатура | 0/50/100, стрелки/Home/End, мобильный архив с фокусом |
| Reduced motion / no-WebGL | тот же снимок, слои и результаты без тяжёлой сцены |
| PDF/JSON и архив | доступны; `pytest tests/test_web.py` — 3 passed |
| Lighthouse | desktop 92 → 97, mobile 70 → 76; mobile TBT 450 → 80 мс |

Прямой замер 3G/4× CPU: LCP 4.6 → 4.0 с. Симулированный Lighthouse LCP на
мобильном остаётся шумным, поэтому первый экран дополнительно проверен прямым
Throttle-замером. Реальный смартфон не проверялся — только 390×844 через
Playwright.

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

<details>
<summary><b>Модели и лицензии</b></summary>

| Модель | Назначение | Лицензия |
|---|---|---|
| PyroVision RexNet1.0x | оценка риска пожара | Apache-2.0 |
| ViT-B/16 4-class | огонь, дым, огонь и дым | Apache-2.0 |
| RetinaNet-R50-FPN | рамки fire/smoke | BSD-3-Clause + CC0 D-Fire |
| DPT-Large ADE20K | маска растительности | Apache-2.0 |

Веса не хранятся в Git; разрешённые публичные модели получает
`tools/fetch_model.py`, остальные входят в релиз. Сторонние лицензии —
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

</details>

<details>
<summary><b>Разработка</b></summary>

```powershell
# backend
.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000

# frontend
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

</details>

## Документация

- [Презентация: четыре акта и проверки](docs/PRESENTATION.md)
- [Руководство пользователя](docs/USER_GUIDE.md)
- [Архитектура](docs/ARCHITECTURE.md)
- [ML и данные](docs/ML_GUIDE.md)
- [Журнал разработки](docs/DEVELOPMENT_LOG.md)
- [Участие в проекте](CONTRIBUTING.md)
- [Сторонние лицензии](THIRD_PARTY_LICENSES.md)

## Ограничения

- Детектор огня/дыма учебный: AP50 fire 0.676 на 39 боксах held-out; ночные
  блики дают ложные рамки.
- Семантическая сегментация не является NDVI и не определяет болезни растений.
- Нет управления реальными БПЛА, телеметрии и трекинга людей/транспорта.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- Результат моделей не является операционным заключением.
