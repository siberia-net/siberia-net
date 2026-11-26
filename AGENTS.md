# AGENTS.md — правила работы над «Сеть Сибирь»

Этот файл обязателен для любого AI-агента и разработчика в репозитории.
Markdown и Git — источник подтверждённой информации. SQLite-память — поисковый
индекс и рабочая память, а не замена документации.

## 1. Что это за проект

Гражданский офлайн-прототип анализа экологических и сельскохозяйственных
изображений + локальная инфраструктура памяти проекта.

**Текущая граница (не расширять без решения основателей):**

- только офлайн-анализ отдельных кадров;
- только гражданские задачи: экология, сельское хозяйство, отчётность;
- НЕТ управления БПЛА, полётных заданий, роевой логики, телеметрии;
- НЕТ трекинга людей и транспорта; классы `person`, `vehicle`, `timber_truck`,
  `elephant` отфильтровываются на уровне детектора.

Исходная концепция проекта шире (диспетчер роя дронов) и зафиксирована в
`docs/CONCEPT.md` как **[BRIEF]**. Не выдавай её за реализованную функциональность.

## 2. Начало новой сессии (обязательно)

1. Прочитай `docs/HANDOFF.md` — там текущее состояние и следующий шаг.
2. Проверь `git status` и `git log --oneline -5`.
3. Определи активную задачу в `docs/BACKLOG.md` (статус `IN_PROGRESS`).
4. Найди релевантные решения: `project_memory_search` / `project_code_search`
   (MCP-сервер `siberia`), либо CLI:
   `.venv\Scripts\python.exe -m memory.cli search "<запрос>"`.
5. Продолжи с последнего checkpoint. Не начинай работу заново.

## 3. Перед изменением кода

- Изучи существующую реализацию и связанные решения (`docs/DECISIONS.md`).
- Не дублируй функциональность: сначала поиск по памяти и коду.
- Учитывай разделение ответственности (`docs/TEAM.md`): `vision/` и `ui/` —
  наша зона; `swarm/` и `security/` в этом репозитории не реализуются.
- Минимальное изменение, которое полностью решает задачу.

## 4. После существенной задачи

1. Обнови профильный документ (не дублируй текст в пяти местах).
2. Обнови статус задачи в `docs/BACKLOG.md`.
3. Сохрани компактный checkpoint:
   `project_memory_checkpoint` или
   `.venv\Scripts\python.exe -m memory.cli checkpoint --goal ... --work-done ... --next ...`
4. Переиндексируй изменённые файлы:
   `project_memory_reindex` или `python -m memory.cli index`.
5. Добавь запись в `docs/SESSION_LOG.md`.
6. Перепиши `docs/HANDOFF.md` (он всегда описывает «сейчас», не историю).

## 5. Память: инструменты и правила

| Инструмент | Когда использовать |
|---|---|
| `project_memory_search` | перед решением: «это уже обсуждали?» |
| `project_code_search` | найти функцию/класс/участок кода |
| `project_memory_read` | прочитать запись целиком по id |
| `project_memory_save` | сохранить факт, решение, требование, задачу |
| `project_memory_checkpoint` | компактный итог этапа |
| `project_memory_status` | здоровье памяти, Ollama, индекс |
| `project_memory_reindex` | после изменений файлов |
| `project_memory_update_status` | перевести задачу в VERIFIED/BLOCKED и т.п. |

Правила:

- `VERIFIED` ставится только при наличии фактической проверки (`verification`).
  Без неё запись сохраняется как `IMPLEMENTED`.
- Не сохраняй секреты, токены, пароли, содержимое `.env`, чужие приватные данные.
- Не записывай повторно неизменившиеся сведения (есть дедупликация по хешу).
- Если Ollama недоступен, поиск деградирует до FTS5 — это допустимо, но
  сообщай о деградации в отчёте.

## 6. Статусы и провенанс

Статусы: `PROPOSED`, `APPROVED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`,
`BLOCKED`, `REJECTED`, `SUPERSEDED`.

Метки происхождения в документации:

- `[BRIEF]` — прямо из брифа, не наша интерпретация;
- `[FOUNDER]` — подтверждено основателями;
- `[ASSUMPTION]` — наше предположение, требует проверки;
- `[PROPOSAL]` — предложенное улучшение;
- `[IMPLEMENTED]` — есть в коде и проверено запуском;
- `[PLAN]` — будущая работа.

## 7. Checkpoint перед сжатием контекста

OpenCode v2 документирует hook `session.hook("compaction", ...)`
(`https://opencode.ai/docs/build/plugins/server/`). Автоматический плагин в этой
итерации не подключён (см. `docs/DECISIONS.md`, D-012), поэтому checkpoint
сохраняется **явно** перед риском потери контекста:

```powershell
.venv\Scripts\python.exe -m memory.cli checkpoint `
  --goal "..." --work-done "..." --files "..." --decisions "..." `
  --verification "..." --issues "..." --next "..."
```

Checkpoint содержит: цель, сделанное, изменённые файлы, решения, результат
проверки, текущие проблемы, следующий конкретный шаг.

## 8. Git

- Работаем в feature-ветке; `main` — только проверенная версия.
- Никаких `force push`, никакого автоматического merge в `main`.
- Чужие изменения не перезаписывать.
- `git push`, создание remote, деплой, миграции — только с явного разрешения владельца.
- Перед публикацией: проверить отсутствие секретов (`git grep -nE "sk-|ghp_|AKIA|PRIVATE KEY"`).
- Тяжёлое (`.pt`, `.onnx`, `.mp4`, `datasets/`) не коммитится.

## 9. Команды

```powershell
# окружение
uv venv --python 3.14 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# память
.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli status
.venv\Scripts\python.exe -m memory.cli index
.venv\Scripts\python.exe -m memory.cli search "гибридный поиск"
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py

# прототип
.venv\Scripts\python.exe scripts\fetch_model.py
.venv\Scripts\python.exe scripts\make_samples.py
.venv\Scripts\streamlit.exe run ui\app.py

# проверки
.venv\Scripts\python.exe -m pytest -q
```

## 10. Экономия контекста

- Не перечитывай весь репозиторий: используй RAG, `rg`, `git diff`.
- Не создавай огромные промежуточные отчёты.
- Не вызывай дополнительных LLM для механических операций.
- После изменения — минимально достаточная проверка, без бесконечных аудитов.

## 11. Честность

- Не заявляй, что функция работает, если не запускал её.
- Не выдавай план за реализацию.
- Блокеры и деградации фиксируй в `docs/HANDOFF.md` и `docs/SESSION_LOG.md`.
