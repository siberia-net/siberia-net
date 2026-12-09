"""Загрузка компактной кириллической модели распознавания текста.

RapidOCR поставляется с китайско-английской моделью, которая плохо читает
русский текст. Здесь скачивается только распознаватель PP-OCRv5 mobile для
кириллицы (Apache-2.0) и словарь символов из его конфигурации.

Файлы кладутся в `models/ocr/` и не коммитятся: их получает сборка установщика.
Запуск: `python tools/fetch_ocr_models.py`.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "models" / "ocr"
REPO = "itextresearch/itext-cyrillic_PP-OCRv5_mobile_rec_infer"
FILES = {
    "cyrillic_rec.onnx": "inference.onnx",
    "cyrillic_rec.yml": "inference.yml",
}
KEYS = "cyrillic_keys.txt"
MANIFEST = "manifest.json"


def _download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "kardon-setup"})
    with urllib.request.urlopen(request, timeout=300) as response, target.open("wb") as handle:
        while chunk := response.read(1024 * 1024):
            handle.write(chunk)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _revision() -> str:
    url = f"https://huggingface.co/api/models/{REPO}"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "kardon-setup"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return str(json.loads(response.read().decode()).get("sha") or "main")
    except Exception:
        return "main"


def _write_keys(config_path: Path, target: Path) -> int:
    import yaml

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    characters = config["PostProcess"]["character_dict"]
    target.write_text("\n".join(str(char) for char in characters), encoding="utf-8")
    return len(characters)


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    revision = _revision()
    for name, remote in FILES.items():
        path = TARGET / name
        if path.exists() and path.stat().st_size > 1024:
            continue
        url = f"https://huggingface.co/{REPO}/resolve/{revision}/{remote}"
        print(f"download {name}")
        _download(url, path)

    keys = TARGET / KEYS
    count = _write_keys(TARGET / "cyrillic_rec.yml", keys)
    manifest = {
        "source": f"https://huggingface.co/{REPO}",
        "revision": revision,
        "license": "Apache-2.0",
        "model": "PP-OCRv5 mobile recognition, Cyrillic",
        "characters": count,
        "files": {
            name: {"sha256": _sha256(TARGET / name), "bytes": (TARGET / name).stat().st_size}
            for name in [*FILES, KEYS]
        },
    }
    (TARGET / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ocr models ready: {TARGET} ({count} characters)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"OCR model download failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
