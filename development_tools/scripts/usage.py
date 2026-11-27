"""Сохранить локальную сводку usage OpenCode (без внешних сервисов)."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "development_tools" / "local" / "usage"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    try:
        text = subprocess.check_output(
            ["opencode", "stats", "--project", ".", "--cost", "--days", "30"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.STDOUT,
            timeout=60,
        )
    except Exception as exc:
        print(f"OpenCode stats unavailable: {exc}")
        return 1
    path = OUT / f"{stamp}.txt"
    path.write_text(text, encoding="utf-8")
    print(path)
    print(text[-2000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
