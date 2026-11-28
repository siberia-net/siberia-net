"""Собрать пользовательский Windows-дистрибутив независимого анализатора KARDON."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
ZIP = DIST / "Kardon-Windows.zip"

INCLUDE_DIRS = ["app", "web"]
EXCLUDE_DIRS = (
    "app/ui",
    "app/missions",
    "app/lab",
)
EXCLUDE_FILES = (
    "app/reports/mission_pdf.py",
    "app/vision/evaluation.py",
)
INCLUDE_FILES = [
    "START.bat",
    "README.txt",
    "THIRD_PARTY_LICENSES.md",
    "requirements/requirements-analyzer.txt",
    "requirements/requirements-gpu.txt",
    "tools/setup.ps1",
    "tools/fetch_model.py",
    "models/README.md",
    "docs/WEB_GUIDE.md",
]
MODEL_FILES = [
    "models/registry.json",
    "models/pyro_rexnet1_0x.onnx",
    "models/vit_fire_smoke.onnx",
    "models/fire_smoke_retinanet.onnx",
    "models/fire_smoke_retinanet.json",
]

README_TXT = """KARDON - Windows

1. Распакуйте архив в папку, например C:\\Kardon.
2. Запустите START.bat.
3. При первом запуске нужен интернет: установятся зависимости и разрешённые веса.
4. Откроется KARDON Living Matter: http://127.0.0.1:8000.

Архив содержит готовый React-интерфейс и Python-анализатор.
Node.js, Git, OpenCode, MCP и Ollama не требуются.
Фото обрабатываются локально и не отправляются в облако.

Ограничения: детектор огня/дыма учебный, возможны ложные срабатывания;
результат не является операционным заключением. Это гражданский анализ
отдельных изображений, без управления БПЛА и трекинга.
"""


def add_file(zf: zipfile.ZipFile, path: Path, arc: str | None = None) -> None:
    if not path.exists():
        print("missing", path)
        return
    zf.write(path, arc or path.relative_to(ROOT).as_posix())


def included(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    if "__pycache__" in path.parts or path.suffix == ".pyc":
        return False
    if rel in EXCLUDE_FILES:
        return False
    return not any(rel == item or rel.startswith(item + "/") for item in EXCLUDE_DIRS)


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
                if path.is_file() and included(path):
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
