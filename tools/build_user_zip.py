"""Собрать пользовательский Windows-дистрибутив без Git, тестов и dev-инструментов."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
ZIP = DIST / "Siberia-Net-Windows.zip"

INCLUDE_DIRS = ["app"]
INCLUDE_FILES = [
    "START.bat",
    "README.txt",
    "THIRD_PARTY_LICENSES.md",
    "requirements/requirements.txt",
    "tools/setup.ps1",
    "tools/fetch_model.py",
    "tools/make_samples.py",
    "docs/USER_GUIDE.md",
    "docs/ARCHITECTURE.md",
]
MODEL_FILES = [
    "models/registry.json",
    "models/vit_fire_smoke.onnx",
    "models/yolos_tiny.onnx",
    "models/fire_smoke_retinanet.onnx",
    "models/fire_smoke_retinanet.json",
    "models/yolos_tiny.json",
]

README_TXT = """SIBERIA / NET - Windows

1. Распакуйте архив в папку, например C:\\SiberiaNet.
2. Запустите START.bat.
3. При первом запуске нужен интернет: установятся зависимости и публичные веса.
4. Браузер откроется автоматически; повторный запуск быстрее.

Интерфейс: Обзор, Анализ, Объекты, Архив.
Анализ изображений работает локально и бесплатно.

Ограничения: детектор огня/дыма учебный, возможны ложные срабатывания;
карта использует интернет-подложку; нет видео и управления БПЛА.
"""


def add_file(zf: zipfile.ZipFile, path: Path, arc: str | None = None) -> None:
    if not path.exists():
        print("missing", path)
        return
    zf.write(path, arc or path.relative_to(ROOT).as_posix())


def main() -> int:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "README.txt").write_text(README_TXT, encoding="utf-8")
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README.txt", README_TXT)
        for rel in INCLUDE_FILES:
            if rel == "README.txt":
                continue
            add_file(zf, ROOT / rel)
        for rel in MODEL_FILES:
            add_file(zf, ROOT / rel)
        for folder in INCLUDE_DIRS:
            for path in sorted((ROOT / folder).rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    add_file(zf, path)
    digest = hashlib.sha256()
    with ZIP.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    (DIST / "SHA256SUMS").write_text(f"{digest.hexdigest()}  {ZIP.name}\n", encoding="ascii")
    print("built", ZIP, f"{ZIP.stat().st_size / 1048576:.1f} MB", digest.hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
