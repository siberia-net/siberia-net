#!/usr/bin/env python3
"""KARDON cross-platform launcher.

Creates or reuses a local virtual environment, installs the web dependencies,
checks the built frontend and starts the FastAPI app. Works on Windows, Linux
and macOS; the release ZIP already contains web/static, so Node is optional.
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = [
    "requirements/requirements.txt",
    "requirements/requirements-analyzer.txt",
    "requirements/requirements-swarm.txt",
]
IMPORTS = "import fastapi, uvicorn, multipart, onnxruntime, numpy, PIL, fpdf"


def venv_python(base: Path) -> Path:
    if os.name == "nt":
        return base / "Scripts" / "python.exe"
    return base / "bin" / "python"


def find_venv() -> Path | None:
    for name in (".venv-gpu", ".venv"):
        candidate = ROOT / name
        if venv_python(candidate).exists():
            return candidate
    return None


def run(command: list[str], *, check: bool = True) -> int:
    print("+", " ".join(command))
    return subprocess.call(command, cwd=ROOT)


def ensure_venv(args: argparse.Namespace) -> Path:
    """Return the interpreter to use, creating a venv when needed."""
    if args.no_venv:
        return Path(sys.executable)
    current = Path(sys.executable).resolve()
    existing = find_venv()
    if existing:
        target = venv_python(existing).resolve()
        if target != current:
            # Re-run inside the project environment so imports and uvicorn match.
            raise SystemExit(run([str(target), str(Path(__file__).resolve()), *sys.argv[1:]]))
        return target

    base = ROOT / ".venv"
    print("First start: creating .venv ...")
    code = subprocess.call([sys.executable, "-m", "venv", str(base)])
    if code != 0:
        raise SystemExit("Could not create a virtual environment. Install Python 3.10+ and retry.")
    target = venv_python(base)
    if not target.exists():
        raise SystemExit("Virtual environment was created without a Python executable.")
    raise SystemExit(run([str(target), str(Path(__file__).resolve()), *sys.argv[1:]]))
    return target


def dependencies_ok(python: Path) -> bool:
    return subprocess.call([str(python), "-c", IMPORTS], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0


def install_dependencies(python: Path) -> None:
    print("Installing web dependencies ...")
    run([str(python), "-m", "pip", "install", "--upgrade", "pip"])
    files = [str(ROOT / item) for item in REQUIREMENTS if (ROOT / item).exists()]
    if not files:
        raise SystemExit("requirements files are missing.")
    run([str(python), "-m", "pip", "install", "-r", files[0]])
    for item in files[1:]:
        run([str(python), "-m", "pip", "install", "-r", item])


def ensure_frontend(args: argparse.Namespace) -> None:
    index = ROOT / "web" / "static" / "index.html"
    if index.exists() and not args.rebuild:
        return
    frontend = ROOT / "frontend"
    npm = shutil.which("npm")
    if not frontend.exists() or not npm:
        raise SystemExit(
            "Frontend build is missing. Use the release ZIP or install Node.js and run "
            "`npm install && npm run build` in frontend/."
        )
    print("Building frontend ...")
    run([npm, "--prefix", str(frontend), "ci", "--no-audit", "--no-fund"])
    run([npm, "--prefix", str(frontend), "run", "build"])
    dist = frontend / "dist"
    target = ROOT / "web" / "static"
    shutil.copytree(dist, target, dirs_exist_ok=True)


def pick_port(host: str, preferred: int) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((host, port))
                return port
            except OSError:
                continue
    raise SystemExit(f"No free port in range {preferred}-{preferred + 19}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Start KARDON locally.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-install", action="store_true")
    parser.add_argument("--no-venv", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if sys.version_info < (3, 10):
        raise SystemExit("KARDON needs Python 3.10 or newer.")

    python = ensure_venv(args)
    print(f"Python: {python}")
    ok = dependencies_ok(python)
    if not ok and not args.no_install:
        install_dependencies(python)
        ok = dependencies_ok(python)
    if not ok:
        raise SystemExit("Web dependencies are missing. Run `python start.py` without --no-install.")

    ensure_frontend(args)
    models = [ROOT / "models" / name for name in
              ("pyro_rexnet1_0x.onnx", "vit_fire_smoke.onnx", "fire_smoke_retinanet.onnx")]
    present = sum(path.exists() for path in models)
    print(f"Models: {present}/3 present")
    (ROOT / "data").mkdir(exist_ok=True)

    if args.check:
        print("Launch check: OK")
        return

    port = pick_port(args.host, args.port)
    url = f"http://{args.host}:{port}"
    print(f"Starting KARDON at {url}")
    if not args.no_browser:
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    command = [str(python), "-m", "uvicorn", "web.server:app", "--host", args.host, "--port", str(port)]
    try:
        raise SystemExit(subprocess.call(command, cwd=ROOT, env=env))
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
