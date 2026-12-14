"""Синхронизировать версию во всех упаковочных файлах.

Версия хранится в kardon/version.py. Скрипт обновляет package.json,
package-lock.json, tauri.conf.json, Cargo.toml/Cargo.lock и pyproject.toml.
Запуск: python tools/sync_version.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.version import __version__  # noqa: E402


def _json_version(path: Path, *, lock: bool = False) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["version"] = __version__
    if lock:
        data.setdefault("packages", {}).setdefault("", {})["version"] = __version__
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _regex(path: Path, pattern: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Не найден шаблон версии в {path}")
    path.write_text(updated, encoding="utf-8")


def main() -> None:
    _json_version(ROOT / "frontend" / "package.json")
    _json_version(ROOT / "frontend" / "package-lock.json", lock=True)
    _json_version(ROOT / "desktop" / "package.json")
    _json_version(ROOT / "desktop" / "package-lock.json", lock=True)
    _json_version(ROOT / "desktop" / "src-tauri" / "tauri.conf.json")
    _regex(ROOT / "desktop" / "src-tauri" / "Cargo.toml", r'^version = "[^"]+"', f'version = "{__version__}"')
    _regex(
        ROOT / "desktop" / "src-tauri" / "Cargo.lock",
        r'(name = "kardon-desktop"\nversion = ")[^"]+(")',
        rf"\g<1>{__version__}\g<2>",
    )
    _regex(ROOT / "pyproject.toml", r'^version = "[^"]+"', f'version = "{__version__}"')
    print(f"KARDON {__version__} synced")


if __name__ == "__main__":
    main()
