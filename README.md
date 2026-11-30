<div align="center">

# KARDON · материя кадра

**Локальный анализ фотографий и пульт наблюдения: снимок, карта сектора, аппараты, инциденты и отчёт.**

[![Python](https://img.shields.io/badge/Python-3.12--3.14-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=111)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-local-009688?style=flat-square&logo=fastapi&logoColor=white)](web/server.py)
[![ONNX](https://img.shields.io/badge/ONNX-Runtime-005CED?style=flat-square&logo=onnx&logoColor=white)](app/vision)
[![Vite](https://img.shields.io/badge/Vite-built-646CFF?style=flat-square&logo=vite&logoColor=white)](frontend)
[![Offline](https://img.shields.io/badge/offline-first-9b9488?style=flat-square)](docs/ARCHITECTURE.md)
[![App](https://img.shields.io/badge/app-1.1.0-d08a3e?style=flat-square)](frontend/package.json)

[Запуск](#запуск) · [Лендинг](#лендинг) · [Пульт](#пульт) · [API](#api) · [Проверки](#проверки) · [Документация](#документация)

</div>

![KARDON](docs/assets/living-matter-final-hero.webp)

> Снимки и состояние сектора не уходят в облако. Платные API не используются.
> Пульт работает на локальном FastAPI, анализ фотографий остаётся в `/app`.

## Лендинг

Лендинг сохраняет композицию 28 ноября: графит, Prata, минерал, крупный
KARDON, разделы «Материя», «Метод» и «Кадр». Пульт добавлен отдельным
маршрутом `/console` и не перестраивает главную.

| Лендинг | Пульт |
|:---:|:---:|
| [![Лендинг](docs/assets/living-matter-final-hero.webp)](docs/assets/living-matter-final-hero.webp) | [![Пульт](docs/assets/living-matter-final-console.webp)](docs/assets/living-matter-final-console.webp) |
| Материя кадра, живой минерал, слои снимка и фотогалерея. | Тёмная карта на две трети экрана, пять аппаратов, лента инцидентов и действия оператора. |

На главной остаются анализ кадра и разделы о методе. Рядом с ними — спокойная
ссылка **«Пульт наблюдения»** и пункт `Пульт` в навигации. Анализатор
фотографий доступен по адресу `/app`.

## Слои кадра

После метода снимок раскрывается в три плоскости: оригинал, рамки детектора и
маска растительности. Плоскости можно переключать вручную; при прокрутке они
сходятся в тот же кадр, где начинается сравнение `Оригинал / Рамки`.

[![Слои](docs/assets/living-matter-final-layers.webp)](docs/assets/living-matter-final-layers.webp) ·
[стык](docs/assets/living-matter-final-seam.webp)

## Три кадра — три результата

После сравнения — галерея трёх реальных прогонов: явный дым, туман над водой и
пейзаж без детекции. У каждого кадра свои слои, вывод и источник; «Рассмотреть
рамку» приближает реальную область детекции.

[![Галерея](docs/assets/living-matter-final-gallery.webp)](docs/assets/living-matter-final-gallery.webp) ·
[390×844](docs/assets/living-matter-final-mobile-gallery.webp)

[30-секундная запись: первый экран → слои → стык → галерея → финал](docs/assets/living-matter-final.webm)

## Пульт

![Пульт 1280](docs/assets/console-dashboard.webp)

- **Слева** — пять аппаратов: статус, заряд и выбранный борт.
- **В центре** — офлайн-карта сектора: зона, маршруты, база, аппараты и очаги.
  Карта занимает около 67% ширины на 1280×800.
- **Справа** — инциденты с источником, уверенностью и тиком; выбранный очаг
  подсвечивается на карте.
- **Действия** — `Шаг +1`, `Пауза/Старт`, `Патруль`, `Отчёт`, а для выбранного
  борта — `Отказ`, `GPS` и `Геозона`.
- **Статусы** — зелёный «В работе», жёлтый «На зарядке», красный «Отказ» или
  «Сигнал потерян». Янтарный остаётся цветом детекции и активного управления.
- **Отчёт** — локальный JSON `KARDON-swarm-tick-{tick}.json`.

[900×900](docs/assets/console-900.webp) · [390×844](docs/assets/console-mobile.webp) ·
[9-секундная запись: лендинг → пульт → инцидент → пауза](docs/assets/console-demo.webm)

Пульт — гражданская демонстрация мониторинга на существующем `MissionRunner`
в режиме `mock`. Это не управление реальными БПЛА: телеметрии, трекинга людей
и транспорта нет, метки «Техника в лесу» отфильтрованы.

## Анализатор

Старый сценарий сохранён в `/app`: загрузка фотографии, демонстрационный кадр,
результат, рамки, маска растительности, архив, PDF и JSON. Пульт и анализатор
разделены: операторский экран не показывает рекламный текст, а анализатор не
теряет свои инструменты.

## API

| Маршрут | Назначение |
|---|---|
| `POST /api/analyze` | анализ загруженной фотографии |
| `GET /api/swarm/state` | состояние сектора, аппаратов и находок |
| `POST /api/swarm/step` | продвинуть миссию на 1–50 тиков |
| `POST /api/swarm/preset` | `patrol`, `failure` или `attack` |
| `POST /api/swarm/incidents/failure\|spoof\|geofence\|tamper` | сценарий инцидента |
| `GET /api/swarm/report` | JSON-отчёт текущего тика |

Существующие маршруты анализа, архива, изображений и PDF не изменены.

## Запуск

```powershell
START.bat
```

Один процесс FastAPI отдаёт готовый интерфейс и локальный API на
`http://127.0.0.1:8000`. `START.bat` проверяет зависимости и разрешённые веса,
при необходимости доустанавливает их и открывает браузер. Node.js, Git,
OpenCode, MCP и Ollama пользователю не нужны.

## Что внутри

| Возможность | Что делает |
|---|---|
| **Лендинг** | Материя кадра, метод, анализ и вход в пульт. |
| **Пульт** | Карта, аппараты, заряд, статусы, инциденты и отчёт. |
| **Слои** | Три плоскости кадра, ручной выбор и сведение в сравнение. |
| **Галерея** | Три реальных прогона, слои, вердикт и приближение рамки. |
| **Анализ фотографии** | Пожар, огонь, дым, «нужна проверка»; реальные рамки огня/дыма. |
| **Сравнение** | Оригинал и рамки, подписи сторон и клавиатура. |
| **Архив** | Локальный архив, поиск, CSV, PDF/JSON и аннотированный кадр. |
| **Прозрачность** | Вероятности моделей, качество кадра, неопределённость и ограничения. |
| **Режимы** | CPU по умолчанию; GPU-окружение используется, если оно подготовлено. |
| **Дистрибутив** | Готовый `web/static` не требует Node у пользователя. |

## Проверки

| Проверка | Результат |
|---|---|
| Impeccable / axe | 0 на `/` и `/console`; 0 нарушений на `/`, `/console`, `/app` |
| 1280×800 / 900×900 / 390×844 | overflow 0; на 1280 кадр и все три плоскости целиком, на 390 KARDON в одну строку |
| Слои и галерея | ручной выбор, стык в обе стороны, слайдер 0/50/100, три кадра и zoom проверены |
| Пульт | шаг, пауза/старт, патруль, отказ, отчёт и клавиатура проверены |
| Анализатор | демо-кадр, результат «Дым», архив, PDF/JSON |
| Тесты | `pytest tests/test_web.py tests/test_swarm_api.py` — 6 passed |
| Сборка | `tsc --noEmit && vite build`; стартовый JS ≈ 413 kB, 3D-чанк отдельно |

Реальный смартфон не проверялся — только 390×844 через Playwright.

## Архитектура

```text
frontend/   React + TypeScript + Vite + Three/R3F
web/        FastAPI: локальный API, swarm, PDF/JSON, собранный frontend
app/        Python ML-pipeline, схемы и SQLite
swarm/      MissionRunner, движок миссии и MAVLink-мост
ml/         обучение и экспорт
tools/      установка, веса, сборка ZIP
docs/       документация и реальные скриншоты
```

Поток анализа: `фото → ONNX-модели → FrameAnalysis → SQLite → UI/PDF`.
Пульт читает состояние `MissionRunner` через `/api/swarm/*`; карта рисуется
локальным SVG без внешних тайлов. Исходники интерфейса — в `frontend/`,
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

Дизайн — [DESIGN.md](development_tools/design/DESIGN.md). Проверки: `pytest`,
Playwright, Impeccable, axe.

</details>

## Документация

- [Презентация: лендинг и пульт](docs/PRESENTATION.md)
- [Веб-интерфейс: запуск и сценарии](docs/WEB_GUIDE.md)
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
- Пульт — демонстрация на `MissionRunner(mock)`, а не управление реальными
  БПЛА; телеметрии и трекинга людей/транспорта нет.
- Linux/macOS-скрипты не проверялись запуском; GPU проверен на RTX 3050.
- Результат моделей не является операционным заключением.
