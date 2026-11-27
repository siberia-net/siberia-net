"""CLI for the project memory. All commands print JSON (safe for agents)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import api, config
from .db import connect
from .indexer import reindex
from .search import search


def _print(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def cmd_init(args: argparse.Namespace) -> None:
    db = connect(args.db)
    try:
        dim = db.execute("SELECT value FROM meta WHERE key='embed_dim'").fetchone()[0]
        stats = {
            "ok": True,
            "db": str(Path(args.db or config.DB_PATH)),
            "embed_dim": int(dim),
            "schema_version": db.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()[0],
        }
    finally:
        db.close()
    _print(stats)


def cmd_status(args: argparse.Namespace) -> None:
    _print(api.status(db_path=args.db))


def cmd_index(args: argparse.Namespace) -> None:
    _print(reindex(force=args.force, paths=args.paths or None, db_path=args.db))


def cmd_search(args: argparse.Namespace) -> None:
    _print(
        search(
            args.query,
            limit=args.limit,
            kind=args.kind,
            status=args.status,
            lang=args.lang,
            db_path=args.db,
            include_code=not args.memory_only,
            include_memory=not args.code_only,
        )
    )


def cmd_save(args: argparse.Namespace) -> None:
    body = args.body
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")
    _print(
        api.save(
            kind=args.kind,
            title=args.title,
            body=body or "",
            status=args.status,
            tags=[t for t in (args.tags or "").split(",") if t.strip()],
            source_path=args.source,
            source_lines=args.lines,
            verification=args.verification,
            author=args.author,
            entry_id=args.id,
            db_path=args.db,
        )
    )


def cmd_read(args: argparse.Namespace) -> None:
    _print(api.read(args.id, db_path=args.db))


def cmd_list(args: argparse.Namespace) -> None:
    _print(
        api.list_entries(
            kind=args.kind, status=args.status, limit=args.limit, db_path=args.db
        )
    )


def cmd_checkpoint(args: argparse.Namespace) -> None:
    _print(
        api.checkpoint(
            goal=args.goal,
            work_done=args.work_done,
            files=args.files,
            decisions=args.decisions,
            verification=args.verification,
            issues=args.issues,
            next_step=args.next,
            session=args.session,
            status=args.status,
            db_path=args.db,
        )
    )


def cmd_checkpoint_auto(args: argparse.Namespace) -> None:
    """Used by the OpenCode compaction hook: reads a transcript digest from stdin."""
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {"text": raw}
    digest = str(payload.get("digest") or payload.get("text") or "").strip()
    if len(digest) > 4000:
        digest = digest[-4000:]
    _print(
        api.checkpoint(
            goal="Автоматический checkpoint перед сжатием контекста",
            work_done=digest or "Сжатие контекста без текстового дайджеста",
            next_step="Прочитать docs/HANDOFF.md, проверить git status и продолжить активную задачу",
            session=str(payload.get("session") or ""),
            status="IN_PROGRESS",
            db_path=args.db,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="memory", description="Сеть Сибирь — project memory")
    p.add_argument("--db", help="path to sqlite db (default .memory/siberia.db)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create schema")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("status", help="memory and index status")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("index", help="incremental reindex")
    s.add_argument("--force", action="store_true")
    s.add_argument("--paths", nargs="*")
    s.set_defaults(func=cmd_index)

    s = sub.add_parser("search", help="hybrid search")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=config.DEFAULT_LIMIT)
    s.add_argument("--kind")
    s.add_argument("--status")
    s.add_argument("--lang")
    s.add_argument("--memory-only", action="store_true")
    s.add_argument("--code-only", action="store_true")
    s.set_defaults(func=cmd_search)

    s = sub.add_parser("save", help="save a memory entry")
    s.add_argument("--kind", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--body", default="")
    s.add_argument("--body-file")
    s.add_argument("--status", default="PROPOSED")
    s.add_argument("--tags", default="")
    s.add_argument("--source")
    s.add_argument("--lines")
    s.add_argument("--verification")
    s.add_argument("--author", default="agent")
    s.add_argument("--id")
    s.set_defaults(func=cmd_save)

    s = sub.add_parser("read", help="read entry by id")
    s.add_argument("id")
    s.set_defaults(func=cmd_read)

    s = sub.add_parser("list", help="list entries")
    s.add_argument("--kind")
    s.add_argument("--status")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("checkpoint", help="save a session checkpoint")
    s.add_argument("--goal", required=True)
    s.add_argument("--work-done", required=True)
    s.add_argument("--files", default="")
    s.add_argument("--decisions", default="")
    s.add_argument("--verification", default="")
    s.add_argument("--issues", default="")
    s.add_argument("--next", required=True)
    s.add_argument("--session", default="")
    s.add_argument("--status", default="IN_PROGRESS")
    s.set_defaults(func=cmd_checkpoint)

    s = sub.add_parser("checkpoint-auto", help="checkpoint from stdin JSON digest")
    s.set_defaults(func=cmd_checkpoint_auto)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
