"""Состояние первого запуска: пройден или отложен ли мастер настройки моделей."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _data_dir(data_dir: str | Path | None = None) -> Path:
    return Path(data_dir) if data_dir is not None else Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def _state_path(data_dir: str | Path | None = None) -> Path:
    return _data_dir(data_dir) / "setup.json"


def read_state(data_dir: str | Path | None = None) -> dict:
    try:
        payload = json.loads(_state_path(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return {
        "completed": bool(payload.get("completed")),
        "skipped": bool(payload.get("skipped")),
        "completed_at": str(payload.get("completed_at") or ""),
    }


def write_state(data_dir: str | Path | None = None, *, skipped: bool = False) -> dict:
    state = {
        "completed": True,
        "skipped": skipped,
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    path = _state_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)
    return state


def reset_state(data_dir: str | Path | None = None) -> None:
    _state_path(data_dir).unlink(missing_ok=True)
