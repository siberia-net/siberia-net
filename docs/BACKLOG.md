# Backlog

Статусы: `PROPOSED`, `APPROVED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`,
`BLOCKED`, `REJECTED`, `SUPERSEDED`.
Приоритет: P0 — блокер, P1 — важно, P2 — позже.

## Сделано в bootstrap

| ID | Задача | Приоритет | Статус | Проверка |
|---|---|---|---|---|
| B-001 | Документация проекта (13 файлов + AGENTS/README/CHANGELOG) | P0 | VERIFIED | файлы созданы, git commit |
| B-002 | SQLite + FTS5 + sqlite-vec + Ollama память | P0 | VERIFIED | 19 тестов, e2e |
| B-003 | Гибридный поиск RRF (4 канала) | P0 | VERIFIED | `mode=hybrid`, `channels=4` |
| B-004 | Инкрементальная индексация + удаление файлов | P0 | VERIFIED | `tests/test_indexer.py` |
| B-005 | Фильтр секретов при индексации | P0 | VERIFIED | `secret_blocks=1`, ключ не в БД |
| B-006 | Дедупликация записей и checkpoint'ов | P0 | VERIFIED | тесты, e2e |
| B-007 | VERIFIED только с evidence | P0 | VERIFIED | тест |
| B-008 | MCP-сервер (8 инструментов) | P0 | VERIFIED | `scripts/mcp_smoke.py` |
| B-009 | Подключение MCP к OpenCode | P0 | VERIFIED | `opencode mcp list` → connected |
| B-010 | Прототип анализа + PDF | P0 | VERIFIED | UI, PDF 157 КБ |
| B-011 | Проверка модели из брифа | P0 | VERIFIED | RESEARCH §5, модель отклонена |
| B-012 | Замена модели на Apache-2.0 классификатор | P0 | VERIFIED | PyroVision, 0.9555 на fire |
| B-013 | UI-проверка в браузере | P0 | VERIFIED | скриншот, 95.5% wildfire |
| B-014 | Git-репозиторий и feature-ветка | P0 | VERIFIED | commit, branch |
| B-015 | Скрипты воспроизведения окружения | P1 | VERIFIED | `scripts/setup.ps1` |

## Следующие задачи

| ID | Задача | Приоритет | Статус | Примечание |
|---|---|---|---|---|
| B-016 | Подключить автоматический checkpoint через compaction-hook | P1 | PROPOSED | D-012; нужен TS-плагин и проверка |
| B-017 | Пакетная обработка папки из UI | P1 | PROPOSED | CLI уже умеет |
| B-018 | Валидация классификатора на 30+ кадрах, precision/recall | P1 | PROPOSED | нужен размеченный набор |
| B-019 | Юридическое заключение по AGPL/Ultralytics | P1 | BLOCKED | зависит от основателей |
| B-020 | Детектор с локализацией fire/smoke (bbox) | P1 | BLOCKED | нужна корректная модель |
| B-021 | Хранить порог и метку источника в записи анализа | P2 | PROPOSED | сейчас в PDF/UI, но не в БД |
| B-022 | CSV/JSON-экспорт истории | P2 | PROPOSED | |
| B-023 | Ручная привязка кадров к участку и карта | P2 | PROPOSED | без реального времени |
| B-024 | Косметика: обновление счётчиков после анализа | P2 | PROPOSED | Streamlit rerun |
| B-025 | Remote GitHub и PR-процесс | P0 | BLOCKED | нужен URL/доступ от владельца |
| B-026 | Демо-видео и презентация (бриф) | P1 | BLOCKED | после стабилизации и модели |
| B-027 | Интеграция `swarm/`, `security/` | P2 | BLOCKED | вне текущей границы |

## Идеи (не одобрены)

| ID | Идея | Приоритет | Статус |
|---|---|---|---|
| B-028 | Сравнение кадров во времени для одного участка | P2 | PROPOSED |
| B-029 | Подпись PDF хешем и журнал целостности | P2 | PROPOSED |
| B-030 | Локальный OCR подписей/метаданных кадра | P2 | PROPOSED |
