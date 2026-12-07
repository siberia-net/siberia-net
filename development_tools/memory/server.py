"""Local MCP server: project memory + hybrid code search over stdio.

Run from the project root:  .venv\\Scripts\\python.exe -m memory.server
"""

from __future__ import annotations

import json
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from . import api, config
from .db import connect
from .indexer import reindex
from .search import search as hybrid_search

INSTRUCTIONS = """\
Локальная память проекта «Сеть Сибирь» (SQLite + FTS5 + sqlite-vec + Ollama).
Перед изменением кода ищи уже принятые решения через project_memory_search и
project_code_search. После существенной работы сохраняй факт через
project_memory_save, а компактный итог — через project_memory_checkpoint.
Статус VERIFIED допустим только при наличии фактической проверки.
Не превращай планы в реализованные функции. Markdown и Git — источник истины,
эта память — поисковый индекс и рабочая память.
"""

server = MCPServer(
    name="siberia-memory",
    version="0.1.0",
    instructions=INSTRUCTIONS,
)

from . import kardon_tools  # noqa: E402

kardon_tools.register(server)


def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


@server.tool(
    name="project_memory_search",
    description=(
        "Гибридный поиск по проектной памяти и коду (FTS5 BM25 + семантический "
        "поиск + пути/символы, RRF). Возвращает топ-N с путями и строками источника."
    ),
)
def project_memory_search(
    query: str,
    limit: int = config.DEFAULT_LIMIT,
    kind: str | None = None,
    status: str | None = None,
    include_code: bool = True,
) -> str:
    return _json(
        hybrid_search(
            query,
            limit=limit,
            kind=kind or None,
            status=status or None,
            include_code=include_code,
        )
    )


@server.tool(
    name="project_memory_read",
    description="Прочитать запись памяти целиком по id, включая источник и связанные записи.",
)
def project_memory_read(entry_id: str) -> str:
    return _json(api.read(entry_id.strip()))


@server.tool(
    name="project_memory_save",
    description=(
        "Сохранить факт/решение/требование/задачу. kind: idea, concept, requirement, "
        "decision, research, task, bug, changelog, checkpoint, session, note. "
        "status: PROPOSED, APPROVED, IN_PROGRESS, IMPLEMENTED, VERIFIED, BLOCKED, "
        "REJECTED, SUPERSEDED. VERIFIED требует verification."
    ),
)
def project_memory_save(
    kind: str,
    title: str,
    body: str,
    status: str = "PROPOSED",
    tags: str = "",
    source_path: str | None = None,
    source_lines: str | None = None,
    verification: str | None = None,
    author: str = "agent",
    entry_id: str | None = None,
) -> str:
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    return _json(
        api.save(
            kind=kind,
            title=title,
            body=body,
            status=status,
            tags=tag_list,
            source_path=source_path or None,
            source_lines=source_lines or None,
            verification=verification or None,
            author=author,
            entry_id=entry_id or None,
        )
    )


@server.tool(
    name="project_memory_status",
    description=(
        "Состояние памяти: путь к БД, размер, записи по статусам, индекс файлов, "
        "доступность Ollama и модели эмбеддингов, последний checkpoint, git HEAD."
    ),
)
def project_memory_status() -> str:
    return _json(api.status())


@server.tool(
    name="project_memory_checkpoint",
    description=(
        "Сохранить компактный checkpoint сессии: цель, сделанное, файлы, решения, "
        "проверка, проблемы, следующий шаг. Дубликаты не создаются."
    ),
)
def project_memory_checkpoint(
    goal: str,
    work_done: str,
    next_step: str,
    files: str = "",
    decisions: str = "",
    verification: str = "",
    issues: str = "",
    session: str = "",
) -> str:
    return _json(
        api.checkpoint(
            goal=goal,
            work_done=work_done,
            files=files,
            decisions=decisions,
            verification=verification,
            issues=issues,
            next_step=next_step,
            session=session,
        )
    )


@server.tool(
    name="project_memory_reindex",
    description=(
        "Инкрементально переиндексировать разрешённые файлы проекта. force=true "
        "переиндексирует всё; paths ограничивает набор файлов/каталогов."
    ),
)
def project_memory_reindex(force: bool = False, paths: list[str] | None = None) -> str:
    return _json(reindex(force=force, paths=paths or None))


@server.tool(
    name="project_code_search",
    description=(
        "Поиск по коду и документации: функции, классы, символы, пути и текст. "
        "Возвращает файл, диапазон строк и фрагмент."
    ),
)
def project_code_search(
    query: str,
    limit: int = config.DEFAULT_LIMIT,
    lang: str | None = None,
) -> str:
    result = hybrid_search(query, limit=limit, lang=lang or None, include_memory=False)
    return _json(result)


@server.tool(
    name="project_memory_update_status",
    description=(
        "Изменить статус записи. Для VERIFIED обязательна строка verification с "
        "описанием фактической проверки."
    ),
)
def project_memory_update_status(
    entry_id: str, status: str, verification: str | None = None
) -> str:
    return _json(
        api.update_status(entry_id.strip(), status, verification=verification or None)
    )


def main() -> None:
    db = connect()
    db.close()
    server.run("stdio")


if __name__ == "__main__":
    main()
