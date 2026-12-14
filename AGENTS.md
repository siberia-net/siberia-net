# AGENTS.md — KARDON

Краткие обязательные правила. Подробные протоколы — в
`development_tools/instructions/PROJECT_RULES.md`; общий прогресс — `progress/`.

## Границы

Только гражданский офлайн-анализ отдельных изображений. Нет управления БПЛА,
роевой логики, телеметрии, трекинга людей/транспорта. Не расширять границы без
решения владельца проекта.

## Структура

`kardon/` — backend (`api/`, `agro/`, `core/`, `vision/`, `lab/`, `reports/`),
`frontend/` — интерфейс, `static/` — его собранная версия, `desktop/` — Tauri и
установщик, `ml/` — обучение и экспорт, `research/` — изолированные
исследования, `tools/` — установка и сборка, `development_tools/` —
память/MCP/инструкции, `progress/` — общий статус, `docs/` — документация.

## Начало сессии

1. `git fetch --all --tags`, `git status`, `git log --oneline -8`.
2. `progress/STATUS.md`, `progress/TASKS.md`, `progress/activity/`.
3. Последний checkpoint памяти (`tools/memory.py status`).
4. Поиск по RAG перед изменением кода.

## Работа

- Минимальное изменение, сохраняющее функциональность.
- Не переписывать чужие изменения, не делать force push/reset.
- Не коммитить веса, датасеты, БД, секреты и локальные данные.
- Проверять реальный сценарий; не заявлять непроверенное.
- После существенной задачи: тесты, progress, `docs/DEVELOPMENT_LOG.md`,
  checkpoint, индексация.

## UI

Перед изменением интерфейса читать `development_tools/design/DESIGN.md` и
использовать skill `development_tools/skills/ui-design/SKILL.md`. Не возвращать
декоративные KPI, badges, градиенты и вложенные карточки.

## Авторство

- Автор коммита — реальный человек.
- Maintainer: `Sultan Galeev <74178792+Leis4@users.noreply.github.com>`.
- Чужие коммиты и даты не переписывать; фиктивные коммиты не создавать.

## Релизы

Каждое пользовательское обновление — GitHub Release с `Kardon-Windows.zip`,
SHA-256, инструкцией и ограничениями. Предыдущие релизы сохраняются.
