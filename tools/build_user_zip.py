"""Собрать пользовательский Windows-дистрибутив независимого анализатора KARDON."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
ZIP = DIST / "Kardon-Windows.zip"

INCLUDE_DIRS = ["app", "web", "swarm", "security"]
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
    "start.py",
    "start.sh",
    "RUN.md",
    "requirements/requirements.txt",
    "requirements/requirements-swarm.txt",
    "README.txt",
    "THIRD_PARTY_LICENSES.md",
    "requirements/requirements-analyzer.txt",
    "requirements/requirements-gpu.txt",
    "tools/setup.ps1",
    "tools/fetch_model.py",
    "models/README.md",
    "docs/WEB_GUIDE.md",
    "docs/FRONTEND_NOTICES.md",
    "docs/MODEL_INSTALL.md",
    "app/lab/__init__.py",
    "app/lab/detector.py",
    "app/lab/objects.py",
]
MODEL_FILES = [
    "models/registry.json",
    "models/pyro_rexnet1_0x.onnx",
    "models/vit_fire_smoke.onnx",
    "models/fire_smoke_retinanet.onnx",
    "models/fire_smoke_retinanet.json",
]

README_TXT = """KARDON - Windows / macOS / Linux

Windows:
1. Unpack the archive, for example to C:\\Kardon.
2. Run START.bat.
3. The browser opens at http://127.0.0.1:8000.

macOS / Linux:
1. Unpack the archive.
2. Run: chmod +x start.sh && ./start.sh
3. The browser opens at http://127.0.0.1:8000.

The first run creates .venv and installs the web dependencies. If Python 3.10+
is missing on Windows, START.bat tries the bundled uv bootstrap. Node.js is
not needed for the ready build in web/static.

The included object demo replays recorded detector output. New images
require local model weights. See docs/MODEL_INSTALL.md for setup details.
Fire/smoke weights can be installed from the project environment:
python tools/fetch_model.py --all
OpenStreetMap loads its public tiles online. Image analysis runs locally. The detector and
vegetation model are educational; the absence of a signal does not prove the
absence of fire.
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
