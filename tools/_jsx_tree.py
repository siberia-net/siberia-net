"""Show the top-level JSX structure of AgroPage (analysis helper)."""

from __future__ import annotations

import re
from pathlib import Path

path = Path('frontend/src/components/AgroPage.tsx')
lines = path.read_text(encoding='utf-8').splitlines()
open_re = re.compile(r'^        <(section|div|header|footer)\b')
close_re = re.compile(r'^        </(section|div|header|footer)>')
depth = 0
for index, line in enumerate(lines, start=1):
    if index < 574 or index > 1572:
        continue
    if open_re.match(line):
        tag = open_re.match(line).group(1)
        label = re.search(r'className="([^"]*)"', line)
        ident = re.search(r'id="([^"]*)"', line)
        aria = re.search(r'aria-labelledby="([^"]*)"', line)
        print('  ' * depth + f'{index}: <{tag} {label.group(1) if label else ""} {ident.group(1) if ident else ""} {aria.group(1) if aria else ""}')
        depth += 1
    elif close_re.match(line):
        depth -= 1
        print('  ' * depth + f'{index}: </{close_re.match(line).group(1)}>')
