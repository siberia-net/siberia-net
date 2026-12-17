from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for extra in (ROOT / "development_tools",):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

# Development temp/cache live on the work SSD, not on Windows C:.
_WORK = Path(os.environ.get("KARDON_WORK_DIR") or r"E:\KARDON_WORK")
try:
    _WORK.mkdir(parents=True, exist_ok=True)
    (Path(r"E:\CACHE\uv")).mkdir(parents=True, exist_ok=True)
except OSError:
    _WORK = ROOT
_PYTEST_TMP = _WORK / "pytest-tmp"
_PYTEST_TMP.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(_WORK / "temp")
os.environ["TMP"] = str(_WORK / "temp")
os.environ.setdefault("UV_CACHE_DIR", r"E:\CACHE\uv")
os.environ.setdefault("HF_HOME", r"E:\CACHE\huggingface")
os.environ.setdefault("TORCH_HOME", r"E:\CACHE\torch")
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", r"E:\CACHE\ms-playwright")
os.environ.setdefault("CARGO_BUILD_JOBS", "4")
(Path(os.environ["TEMP"])).mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(_PYTEST_TMP)

# Тесты не должны писать в рабочую базу: отдельный файл внутри data/ (вне Git).
_TMP = ROOT / "data" / "_tests"
_TMP.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("KARDON_RESULTS_DB", str(ROOT / "data" / "results-tests.db"))
os.environ.setdefault("KARDON_DATA_DIR", str(_TMP / "data"))


def models_ready() -> bool:
    """True when the local plant diagnosis model pack is installed (never in Git)."""
    try:
        from kardon.agro import models as agro_models

        return bool(agro_models.available_models())
    except Exception:  # noqa: BLE001 - tests must stay collectable without optional deps
        return False


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "requires_models: test needs local ONNX model pack (not present in clean CI checkout)"
    )


def pytest_collection_modifyitems(config, items):
    if models_ready():
        return
    skip = pytest.mark.skip(reason="local ONNX model pack is not installed")
    for item in items:
        if "requires_models" in item.keywords:
            item.add_marker(skip)


def pytest_sessionfinish(session, exitstatus):
    # Успешный прогон не должен оставлять гигабайты тестовых бэкапов/загрузок.
    if exitstatus == 0:
        import shutil

        shutil.rmtree(_TMP, ignore_errors=True)
        shutil.rmtree(_PYTEST_TMP, ignore_errors=True)
