"""Инвентаризация классов: какие className используются в компонентах и где определены.

Запуск: python tools/class_inventory.py [component.tsx ...]
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend" / "src"
CSS_DIR = SRC / "styles"

CLASS_RE = re.compile(r'className=(?:"([^"]*)"|\{`([^`]*)`\})')
TOKEN_RE = re.compile(r"[A-Za-z][\w-]*")
DEF_RE = re.compile(r"\.([A-Za-z][\w-]*)")


def used_classes(path: Path) -> dict[str, int]:
    text = path.read_text(encoding="utf-8")
    counts: dict[str, int] = defaultdict(int)
    for match in CLASS_RE.finditer(text):
        raw = match.group(1) or match.group(2) or ""
        raw = re.sub(r"\$\{[^}]*\}", " ", raw)
        for token in TOKEN_RE.findall(raw):
            if "-" in token or token.islower():
                counts[token] += 1
    return dict(counts)


def css_definitions() -> dict[str, set[str]]:
    defined: dict[str, set[str]] = defaultdict(set)
    for path in sorted(CSS_DIR.rglob("*.css")):
        for name in DEF_RE.findall(path.read_text(encoding="utf-8")):
            defined[name].add(path.name)
    return defined


def main() -> int:
    targets = [Path(a) for a in sys.argv[1:]] or sorted(SRC.glob("components/*.tsx"))
    defined = css_definitions()
    for path in targets:
        counts = used_classes(path)
        missing = sorted(name for name in counts if name not in defined)
        files = sorted({f for name in counts for f in defined.get(name, ())})
        print(f"\n== {path.name}: {len(counts)} классов, без CSS: {len(missing)}")
        print("   css: " + ", ".join(files))
        print("   used: " + " ".join(sorted(counts)))
        if missing:
            print("   MISSING: " + " ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
