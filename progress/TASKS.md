# Задачи

Активные и открытые задачи. Полный реестр (A-001…A-046, B-001…B-090) —
`archive/TASKS_2026-12-14.md`; закрытые задачи оттуда не переносятся.

Статусы: `PROPOSED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`, `BLOCKED`,
`DONE`, `REJECTED`.

## Агропрофиль

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| A-046 | Журнал обслуживания оборудования (API) | P1 | IMPLEMENTED | POST/GET, тест |
| A-047 | UI журнала ТО в карточке оборудования | P1 | VERIFIED | запись и история в браузере |
| A-055 | Сервисный отчёт PDF по оборудованию | P1 | VERIFIED | `/equipment/{id}/service.pdf`, текст проверен |
| A-056 | Календарь ТО: остаток дней и просрочки | P1 | VERIFIED | `service_days_left`, `service_due`, UI-метка |
| A-057 | Изоляция тестов от рабочей БД | P1 | VERIFIED | `KARDON_RESULTS_DB` в conftest |
| A-058 | Сводка хозяйства PDF и раздел «Отчётность» | P1 | VERIFIED | 52 КБ, текст проверен |
| A-059 | Подписи PlantDoc без `___` в истории | P1 | VERIFIED | Corn / rust leaf, тест |
| A-060 | Приватность путей в API наблюдений | P1 | VERIFIED | только имя файла |
| A-061 | Фактические затраты на ТО в экономике | P1 | VERIFIED | `/api/agro/economics`, 3 200 ₽ / 134,5 га |
| A-062 | Вкладки в `/agro` вместо длинной ленты | P1 | VERIFIED | 6 разделов, hash-навигация, 176 тестов |
| A-063 | Порядок в `ml/` и `research/deploy` | P2 | VERIFIED | `ml/fire_smoke/`, README |
| A-064 | Последний план при открытии без создания нового | P1 | VERIFIED | `GET /plans/{id}`, база стабильна |
| A-065 | CSS в `frontend/src/styles/` | P2 | VERIFIED | 14 файлов, порядок сохранён |
| A-066 | Плотность, мобильная адаптация и a11y вкладок | P1 | VERIFIED | tablist/клавиатура, 341 px без overflow |
| A-067 | `Cache-Control: no-cache` для HTML-оболочки | P0 | VERIFIED | тест в `test_web.py` |
| A-068 | Оценка модели на фото хозяйства | P1 | VERIFIED | `eval_farm_folder.py`, smoke 4 фото |
| A-069 | 1С: сопоставление номенклатуры и проверка полей | P1 | VERIFIED | `mapping`, `validate_payload`, 2 теста |
| A-070 | Запуск и сборка одной командой (1.4.2) | P1 | VERIFIED | `START.bat`, `BUILD.bat`, build.ps1 |
| A-071 | Релиз 1.4.2 | P1 | VERIFIED | 134 908 097 байт, `E8F08963…8DC7` |
| A-072 | Дизайн-система LIVING MATTER вместо слоёв CSS | P0 | VERIFIED | `styles/kardon/`, старые файлы удалены |
| A-073 | 3D-герой LivingField с уровнями качества | P1 | VERIFIED | 90 к/с на RTX 3050, 1920/2560/3840 |
| A-074 | Адаптивность 320…5120 на всех маршрутах | P0 | VERIFIED | `tools/audit.py`, переполнения нет |
| A-075 | Инструменты визуального аудита | P1 | VERIFIED | `audit.py`, `contact_sheet.py`, `class_inventory.py` |
| A-076 | Релиз 1.5.0 (новый фронт) | P1 | VERIFIED | 135 071 478 байт, `0257B97F…A317` |
| A-077 | Язык LIVING MATTER на рабочих страницах | P1 | VERIFIED | `ContourBand`, `FieldMap`, `stage.css`, 181 тест |
| A-078 | Релиз 1.5.1 | P1 | VERIFIED | 135 074 472 байт, `2454D306…3939` |
| A-079 | Вкладки агро, сетка снимков, карта покрытия | P1 | VERIFIED | `LeafSpecimen`, `.agro-fleet-strip`, `.photos-toolbar` grid |
| A-080 | Релиз 1.5.2 | P1 | VERIFIED | 135 070 707 байт, `6C4F2A57…894A` |
| A-048 | Реорганизация репозитория (`kardon/`, `research/`, `static/`) | P1 | VERIFIED | 172 теста, запуск API |
| A-049 | Пересборка установщика после реорганизации | P0 | VERIFIED | 128,66 МиБ, `3CAB6337…1E04` |
| A-050 | Пилот на реальных фото хозяйства | P1 | BLOCKED | нет снимков |
| A-051 | Реальная конфигурация 1С | P1 | BLOCKED | нет доступа |
| A-052 | Публикация release candidate | P1 | VERIFIED | prerelease `v1.4.1-agro.20261214`, digest совпал |
| A-053 | Проверка установщика на чистом профиле Windows | P2 | BLOCKED | нет профиля |

## Платформа

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-069 | Сборка под Linux | P1 | IMPLEMENTED | не проверено на Linux |
| B-063 | Сквозная проверка скачивания CSV/PDF/JSON | P2 | PROPOSED | — |
| B-064 | Бенчмарк Detection Lab на размеченном COCO | P2 | PROPOSED | — |
| B-060 | Независимая валидация 4-class fire/smoke | P1 | BLOCKED | нет чистого test-набора |
| B-061 | Улучшить fire-only recall (0,25) | P1 | PROPOSED | нужен датасет |
