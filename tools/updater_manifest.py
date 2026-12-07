"""Собрать latest.json для Tauri Updater.

Пример:
  python tools/updater_manifest.py \
    --version 1.3.0 \
    --artifact windows-x86_64=KARDON_1.3.0_x64-setup.exe \
    --base-url https://github.com/siberia-net/siberia-net/releases/download/v1.3.0

Подпись читается из файла <artifact>.sig. Секретный ключ не нужен.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--artifact", action="append", required=True, help="platform=path")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--notes", default="")
    parser.add_argument("--output", default="latest.json")
    args = parser.parse_args()
    platforms = {}
    for value in args.artifact:
        platform, _, raw = value.partition("=")
        path = Path(raw)
        signature = Path(str(path) + ".sig")
        if not path.exists() or not signature.exists():
            raise SystemExit(f"Нет артефакта или подписи: {path}")
        url = args.base_url.rstrip("/") + "/" + path.name if args.base_url else path.name
        platforms[platform] = {
            "signature": signature.read_text(encoding="utf-8").strip(),
            "url": url,
        }
    manifest = {
        "version": args.version,
        "notes": args.notes,
        "pub_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platforms": platforms,
    }
    Path(args.output).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
