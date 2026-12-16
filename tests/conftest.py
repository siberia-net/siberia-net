from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for extra in (ROOT / "development_tools",):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

# Тесты не должны писать в рабочую базу: отдельный файл внутри data/ (вне Git).
_TMP = ROOT / "data" / "_tests"
_TMP.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("KARDON_RESULTS_DB", str(ROOT / "data" / "results-tests.db"))
os.environ.setdefault("KARDON_DATA_DIR", str(_TMP / "data"))


def pytest_sessionfinish(session, exitstatus):
    # Успешный прогон не должен оставлять гигабайты тестовых бэкапов/загрузок.
    if exitstatus == 0:
        import shutil

        shutil.rmtree(_TMP, ignore_errors=True)
