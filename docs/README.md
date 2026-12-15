# Документация KARDON

Индекс. Всё, что не перечислено здесь, лежит в `archive/` — это история, а не
актуальная инструкция.

## Для защиты и демонстрации

| Документ | О чём |
|---|---|
| `DEMO_SCRIPT.md` | сквозной сценарий показа: хозяйство → поле → фото → модель → проверка → отчёт |
| `ARCHITECTURE.md` | структура KARDON 2.0, поток данных от импорта до отчёта, хранение, границы |
| `ALGORITHMS.md` | алгоритмы, входы/выходы, ограничения, измеренное качество, своё и стороннее |
| `DEVELOPMENT.md` | запуск, где лежит логика, как добавить функцию, проверки, сборка установщика |
| `UX_RESEARCH.md` | конкуренты, анти-slop принципы, проверка 7 сценариев и что осталось людям |
| `COMMERCIAL_HYPOTHESES.md` | проверяемые гипотезы монетизации без выдуманных продаж |
| `agro/CONCEPT_AND_PLAN.md` | концепция агропрофиля и границы продукта |
| `agro/WIN_PLAN.md` | что даёт конкурсное преимущество и чем оно подтверждено |
| `agro/TZ_COVERAGE.md` | сверка с ТЗ: что работает, что частично, что вне границ |
| `agro/MODEL_CARD.md` | карточка модели: данные, метрики, ограничения |
| `ml/DETECTION_QUALITY.md` | как измерялось качество CV и что означают цифры |

## Для работы с продуктом

| Документ | О чём |
|---|---|
| `USER_GUIDE.md` | пользовательские сценарии |
| `USER_GUIDE_EN.md` | краткая английская версия |
| `agro/ENGINEERING_GUIDE.md` | как устроен агропрофиль и его API |
| `agro/PILOT_KIT.md` | как собрать пилотный набор фото хозяйства |
| `agro/EXCHANGE_1C.md` | файловый обмен и OData |
| `agro/PILOT_PLANTDOC.md` | результаты полевого пилота |

## ML и модели

| Документ | О чём |
|---|---|
| `ml/ML_GUIDE.md` | обучение, оценка, экспорт ONNX |
| `ml/MODEL_INVENTORY.md` | какие модели есть и где лежат |
| `ml/MODEL_EXPERIMENT.md` | эксперимент с LRASPP и сегментацией |
| `ml/MODEL_EXPERIMENT_LRASPP.md` | детали эксперимента |

## Эксплуатация

| Документ | О чём |
|---|---|
| `ops/COMPANY_DEPLOYMENT.md` | развёртывание в хозяйстве |
| `ops/MODEL_INSTALL.md` | установка весов |
| `ops/PORTABLE.md` | переносимая сборка |
| `ops/FRONTEND_NOTICES.md` | уведомления и офлайн-режим интерфейса |
| `ops/OSS_DECISIONS.md` | выбранные open-source компоненты и лицензии |

## Исследования

| Документ | О чём |
|---|---|
| `research/DRONE_INTEGRATION.md` | историческая интеграция с внешними системами (не используется в аналитике) |

## Архив

`archive/` — полный журнал разработки, старые релизы и устаревшие заметки.
Они сохранены для истории и не описывают текущее поведение.


## Добавлено в 2.0.0-rc.2

- `docs/agro/ML_EVALUATION.md` — протокол, метрики, калибровка, ошибки и
  ограничения полевой модели; `ml/datasets/` и `ml/experiments.json`.
- `docs/PERFORMANCE.md` — измеренные запуск, память, латентность и bundle.
- `docs/COMPETITOR_MATRIX.md` — компактная матрица ориентиров и принципов.
- `docs/agro/PILOT_PROJECT_TEMPLATE.md` — шаблон пилотного проекта.
- `docs/DEMO_SCRIPT.md` — обновлённый сценарий демонстрации 2.0.

## Добавлено в 2.0.0-rc.3

- `docs/agro/ML_EVALUATION.md` — очищенный PlantDoc-протокол (dHash-группы, конфликтные
  метки, групповой split), новые метрики, risk–coverage и ограничения.
- `docs/research/PLANT_VISION_RC3.md` — обзор современных растительных моделей/OSS,
  проверка лицензий и выбор ограниченных экспериментов.
- `docs/releases/KARDON-Agro-2.0.0-rc.3.md` — артефакт, SHA-256, проверки и ограничения.
- Обновлены ARCHITECTURE, ALGORITHMS, DEVELOPMENT, PERFORMANCE, DEMO_SCRIPT,
  THIRD_PARTY, OSS_DECISIONS, README и CHANGELOG.


## Документация 2.0.0

- `docs/releases/KARDON-Agro-2.0.0.md` — финальный артефакт, SHA-256, комплект
  моделей, проверки и ограничения.
- `docs/agro/ML_EVALUATION.md` — PlantDoc Clean (EfficientNet-B0) и PlantVillage Clean:
  протоколы, метрики, калибровка, selective/risk–coverage, ограничения.
- `docs/ARCHITECTURE.md`, `docs/ALGORITHMS.md`, `docs/DEVELOPMENT.md` — карта кода,
  KARDON Charts, 3D, model pack, первый запуск и сборка Full Installer.
- `docs/PERFORMANCE.md` — измерения backend/моделей/графиков/sidecar/установщика.
- `docs/TEAM_CONTRIBUTION.md` — собственный вклад и границы заявлений.
- `docs/DEMO_SCRIPT.md` — пятиминутный сквозной демонстрационный сценарий.
