"""Compatibility alias for tools/seed_demo.py (KARDON 2.0.0).

Old rc.3 instructions used tools/seed_demo_rc3.py; the implementation lives in
tools/seed_demo.py and this shim keeps that command working.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from seed_demo import build_demo, main  # noqa: E402,F401

if __name__ == "__main__":
    raise SystemExit(main())
