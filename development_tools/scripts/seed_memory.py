"""Seed curated project memory from confirmed facts (idempotent by content hash).

Markdown stays the source of truth; this script only writes short, linked entries.
Run: python scripts/seed_memory.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "development_tools"))

from memory import api  # noqa: E402

FACTS = [
    dict(
        kind="concept",
        title="Сеть Сибирь: концепция и текущая граница",
        body=(
            "Исходный бриф описывает диспетчер роя дронов (swarm/security — партнёр, "
            "vision/ui — наша зона). Текущая разработка ограничена офлайн-анализом "
            "гражданских экологических и сельскохозяйственных кадров, просмотром "
            "результатов и отчётностью. Управление БПЛА, роевая логика и трекинг "
            "не реализуются."
        ),
        tags="concept,scope,brief",
        source_path="docs/CONCEPT.md",
        source_lines="1-40",
        status="APPROVED",
    ),
    dict(
        kind="requirement",
        title="Граница: только гражданский офлайн-анализ",
        body=(
            "Запрещено: управление БПЛА, полётные задания, роевое поведение, "
            "телеметрия, трекинг людей и транспорта. Классы person/vehicle/"
            "timber_truck/elephant отфильтровываются. Разрешено: анализ кадров, "
            "вероятность wildfire, индексы растительности, PDF-отчёт."
        ),
        tags="scope,ethics",
        source_path="docs/VISION.md",
        source_lines="18-45",
        status="APPROVED",
    ),
    dict(
        kind="decision",
        title="D-001: собственный MCP-сервер памяти",
        body=(
            "Готовые решения (opencode-memory, brain-mcp, codemogger, "
            "local-code-indexer, semantic-memory-mcp) MIT, но не покрывают набор "
            "целиком: память + код + статусы + checkpoint + Ollama. Реализован "
            "компактный сервер на mcp 2.3, SQLite FTS5 + sqlite-vec + RRF."
        ),
        tags="memory,mcp,architecture",
        source_path="docs/DECISIONS.md",
        source_lines="7-22",
        status="APPROVED",
    ),
    dict(
        kind="decision",
        title="D-004: в результатах только fire и smoke",
        body=(
            "ALLOWED_CLASSES = {fire, smoke}; person, vehicle, timber_truck, "
            "elephant не попадают в результат и отчёт. Это осознанное ограничение "
            "текущей границы проекта."
        ),
        tags="scope,detector",
        source_path="docs/DECISIONS.md",
        status="APPROVED",
    ),
    dict(
        kind="decision",
        title="D-013: модель из брифа считать AGPL-3.0",
        body=(
            "Карточка HF vanrakshak-forest-yolov8n заявляет Apache-2.0, но "
            "метаданные best.onnx содержат AGPL-3.0 (Ultralytics). До юридического "
            "уточнения модель нельзя использовать в распространяемом продукте."
        ),
        tags="license,risk,model",
        source_path="docs/DECISIONS.md",
        status="APPROVED",
    ),
    dict(
        kind="research",
        title="Модель из брифа отклонена: fire распознаётся как person",
        body=(
            "На реальном validation-кадре fire_image_100_2_0.jpg (3 GT fire) "
            "best.onnx и best.pt выдают person 0.838 на месте очага; максимум класса "
            "fire ~1.8e-7. На VisDrone совпал 1 бокс из 78, машины не найдены. "
            "Модель непригодна для fire/smoke."
        ),
        tags="research,model,rejected",
        source_path="docs/RESEARCH.md",
        source_lines="100-135",
        status="VERIFIED",
        verification=(
            "Прогон ONNX Runtime и ultralytics на fire_image_100_2_0.jpg и "
            "visdrone_0000002_00005_d_0000014.jpg; результаты в docs/RESEARCH.md §5"
        ),
    ),
    dict(
        kind="research",
        title="Выбрана PyroVision RexNet1.0x (Apache-2.0)",
        body=(
            "Бинарный классификатор wildfire, ONNX 13.45 МБ, вход 256×384, CPU "
            "~25 мс. Реальный fire 0.9555, здоровый лес 0.0000, поле 0.0220. "
            "Не локализует очаг, огонь и дым не разделяет; на VisDrone ложное "
            "срабатывание 0.6286."
        ),
        tags="research,model,wildfire",
        source_path="docs/RESEARCH.md",
        source_lines="136-170",
        status="VERIFIED",
        verification="Замеры на 6 fire-кадрах, здоровом лесу и VisDrone; UI 95.5%",
    ),
    dict(
        kind="task",
        title="FR-07: bbox-детекция fire/smoke заблокирована",
        body=(
            "Локализация очага отсутствует: подходящей модели с подтверждённой "
            "лицензией и корректной разметкой нет. Нужен размеченный набор и "
            "юридическое решение по AGPL/Ultralytics."
        ),
        tags="blocker,detector",
        source_path="docs/REQUIREMENTS.md",
        status="BLOCKED",
    ),
    dict(
        kind="decision",
        title="D-006: Python ast вместо Tree-sitter",
        body=(
            "Для Python используются точные диапазоны stdlib ast; Markdown — по "
            "заголовкам; остальное — окна с regex-символами. Это убирает нативную "
            "зависимость и проблемы wheel на Python 3.14."
        ),
        tags="indexing,architecture",
        source_path="docs/DECISIONS.md",
        status="APPROVED",
    ),
    dict(
        kind="decision",
        title="D-012: checkpoint вручную, compaction-hook отложен",
        body=(
            "OpenCode v2 документирует ctx.session.hook('compaction', ...), но "
            "локальный TS-плагин не проверен в реальном цикле сжатия. Пока "
            "checkpoint сохраняется явно через CLI/MCP; команда checkpoint-auto "
            "готова принять дайджест."
        ),
        tags="opencode,checkpoint",
        source_path="docs/DECISIONS.md",
        status="APPROVED",
    ),
    dict(
        kind="note",
        title="MCP-сервер siberia: инструменты и подключение",
        body=(
            "Проектный opencode.json, сервер siberia, stdio, cwd проекта. "
            "Инструменты: project_memory_search/read/save/status/checkpoint/"
            "reindex, project_code_search, project_memory_update_status. "
            "В Code Mode: tools.siberia.*. Проверка: opencode mcp list."
        ),
        tags="mcp,opencode",
        source_path="opencode.json",
        status="VERIFIED",
        verification="opencode mcp list → connected; вызовы tools.siberia.* успешны",
    ),
    dict(
        kind="changelog",
        title="Релиз 0.1.0: bootstrap памяти и прототипа",
        body=(
            "Память, гибридный RAG, MCP, индексация, checkpoints, Streamlit UI, "
            "PDF, PyroVision-классификатор, 19 тестов, e2e и MCP smoke. "
            "Модель брифа отклонена."
        ),
        tags="changelog,release",
        source_path="CHANGELOG.md",
        status="VERIFIED",
        verification="pytest 19 passed; e2e_memory PASS; mcp_smoke PASS; UI проверен",
    ),
    dict(
        kind="task",
        title="Следующий шаг: валидация на 30+ размеченных кадрах",
        body=(
            "Собрать fire/smoke/clear, прогнать PyroVision при порогах 0.3/0.5/0.7, "
            "посчитать precision/recall, выбрать порог и зафиксировать в "
            "REQUIREMENTS. Параллельно запросить решение по лицензии и URL repo."
        ),
        tags="next,validation",
        source_path="docs/HANDOFF.md",
        status="APPROVED",
    ),
]


def main() -> int:
    created = 0
    for fact in FACTS:
        res = api.save(author="agent", **fact)
        print(("=" if res["deduplicated"] else "+"), res["id"], fact["title"])
        created += 0 if res["deduplicated"] else 1
    print(f"created {created} new, {len(FACTS) - created} already present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
