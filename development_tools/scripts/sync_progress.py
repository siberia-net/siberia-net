"""Синхронизация Git-истории с progress/ (идемпотентно, без LLM)."""

from __future__ import annotations

import os
import sqlite3
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "progress"
ACTIVITY = PROGRESS / "activity"
CONTRIB = PROGRESS / "contributors"
DB = Path(
    os.environ.get("KARDON_MEMORY_DB")
    or os.environ.get("SIBERIA_MEMORY_DB")
    or ROOT / "development_tools" / "local" / "siberia.db"
)

IDENTITY = {
    "sultgaleev@gmail.com": "Leis4",
    "74178792+leis4@users.noreply.github.com": "Leis4",
    "korovin242@yandex.ru": "superbelka228",
    "149388176+superbelka228@users.noreply.github.com": "superbelka228",
}
START = "<!-- git-sync:start -->"
END = "<!-- git-sync:end -->"


def git_log() -> list[dict]:
    fmt = "%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%ad%x1f%s%x1e"
    out = subprocess.check_output(
        ["git", "log", "--all", f"--pretty=format:{fmt}", "--date=short"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    commits = []
    for record in out.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) != 7:
            continue
        sha, an, ae, cn, ce, date, subject = parts
        user = IDENTITY.get(ae.lower())
        commits.append(
            {
                "sha": sha,
                "author": an,
                "email": ae.lower(),
                "committer": cn,
                "committer_email": ce.lower(),
                "date": date,
                "subject": subject,
                "user": user,
            }
        )
    return commits


def replace_block(path: Path, block: str, header: str) -> None:
    old = path.read_text(encoding="utf-8") if path.exists() else header
    if START in old and END in old:
        before, rest = old.split(START, 1)
        _, after = rest.split(END, 1)
        new = before + START + "\n" + block + END + after
    else:
        new = old.rstrip() + "\n\n" + START + "\n" + block + END + "\n"
    path.write_text(new, encoding="utf-8")


def entry(c: dict) -> str:
    user = c["user"] or "unconfirmed"
    line = f"- {c['date']} | {user} | `{c['sha'][:7]}` | {c['subject']}"
    if c["committer_email"] != c["email"]:
        line += f" | committer: {c['committer']}"
    return line


def main() -> int:
    ACTIVITY.mkdir(parents=True, exist_ok=True)
    CONTRIB.mkdir(parents=True, exist_ok=True)
    commits = git_log()
    by_month: dict[str, list[dict]] = defaultdict(list)
    by_user: dict[str, list[dict]] = defaultdict(list)
    for c in commits:
        by_month[c["date"][:7]].append(c)
        by_user[c["user"] or "unconfirmed"].append(c)

    for month, items in sorted(by_month.items()):
        block = "\n".join(entry(c) for c in sorted(items, key=lambda x: x["date"])) + "\n"
        path = ACTIVITY / f"{month}.md"
        header = f"# Activity {month}\n\nАвтоматическая проекция Git-истории; комментарии — в отдельных разделах.\n"
        replace_block(path, block, header)

    for user, items in sorted(by_user.items()):
        block = "\n".join(entry(c) for c in sorted(items, key=lambda x: x["date"])) + "\n"
        path = CONTRIB / f"{user}.md"
        header = (
            f"# {user}\n\n"
            "Авторство определено по подтверждённым email из Git; "
            "push/merge не приписываются автоматически.\n"
        )
        replace_block(path, block, header)

    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS progress_sync (key TEXT PRIMARY KEY, value TEXT)")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        db.execute(
            "INSERT OR REPLACE INTO progress_sync(key, value) VALUES(?, ?)",
            ("last_head", head),
        )
        db.execute(
            "INSERT OR REPLACE INTO progress_sync(key, value) VALUES(?, ?)",
            ("last_run", datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        db.commit()
    print(f"synced {len(commits)} commits, {len(by_user)} authors, head {head[:7]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
